import numpy as np, pandas as pd, glob, warnings; warnings.filterwarnings('ignore')
from sklearn.linear_model import LogisticRegression
c=pd.read_parquet('/home/claude/work/cbb/data/backtest_imp_control.parquet').drop_duplicates('game_id')
c=c[c.season.between(2021,2026)][['game_id','season','date','home_id','away_id','neutral','margin','pred_margin','p_home']]
s=pd.read_parquet('/tmp/shadow_frame.parquet'); s=s[(s.season==2027)&~s.upcoming&s.margin.notna()][['game_id','season','date','home_id','away_id','neutral','margin','pred_margin','p_home']]
P=pd.concat([c,s]).rename(columns={'pred_margin':'m_model','p_home':'p_model','date':'game_date'})
L=pd.concat([pd.read_parquet(f) for f in glob.glob('lines_mbb_*.parquet')])
for col in ('ml_home_close','ml_away_close','ml_home_open','ml_away_open','spread_home','spread_open','spread_close'):
    L[col]=pd.to_numeric(L.get(col),errors='coerce')
d=P.merge(L,on='game_id'); d=d[d.margin.notna()&(d.margin!=0)]
flip=d.box_home_id.notna()&(d.box_home_id.astype(str)!=d.home_id.astype(int).astype(str))
print('games matched',len(d),'| home/away orientation differs (dropped):',int(flip.sum())); d=d[~flip]
imp=lambda x: np.where(x>0,100/(x+100),-x/(-x+100))
def dv(h,a): ih,ia=imp(h),imp(a); return ih/(ih+ia)
okc=d.ml_home_close.abs().ge(100)&d.ml_away_close.abs().ge(100); oko=d.ml_home_open.abs().ge(100)&d.ml_away_open.abs().ge(100)
d['p_mkt']=np.where(okc,dv(d.ml_home_close.fillna(-110),d.ml_away_close.fillna(-110)),np.nan)
d['p_open']=np.where(oko,dv(d.ml_home_open.fillna(-110),d.ml_away_open.fillna(-110)),np.nan)
d['m_mkt']=-d.spread_home
# opening spread is stored as a magnitude in the home column for some feeds; orient it like the close
d['m_open']=np.where(np.sign(-d.spread_open)==np.sign(d.m_mkt), -d.spread_open, np.where(d.spread_open.notna(), np.sign(d.m_mkt)*d.spread_open.abs(), np.nan))
d['y']=(d.margin>0).astype(float)
br=lambda p,y: float(((p-y)**2).mean()); lg=lambda p: np.log(np.clip(p,1e-4,1-1e-4)/(1-np.clip(p,1e-4,1-1e-4)))
rows=[]
for se,g in d[d.m_mkt.notna()].groupby('season'):
    h=g[g.p_mkt.notna()]
    rows.append(dict(season=se,n_spread=len(g),mkt_margin_miss=round((g.margin-g.m_mkt).abs().mean(),2),model_margin_miss=round((g.margin-g.m_model).abs().mean(),2),
                     n_ml=len(h),mkt_brier=round(br(h.p_mkt,h.y),4) if len(h) else None,model_brier=round(br(h.p_model,h.y),4) if len(h) else None))
print(pd.DataFrame(rows).to_string(index=False))
e=d[d.p_mkt.notna()]; seas=sorted(e.season.unique()); res=[]; co=[]
for se in seas[1:]:
    tr,te=e[e.season<se],e[e.season==se]; X=lambda g: np.c_[lg(g.p_mkt),lg(g.p_model)]
    m=LogisticRegression(C=1e6).fit(X(tr),tr.y); pb=m.predict_proba(X(te))[:,1]; co.append((se,*np.round(m.coef_[0],3)))
    res.append(dict(season=se,n=len(te),brier_market=round(br(te.p_mkt,te.y),5),brier_blend=round(br(pb,te.y),5)))
print(pd.DataFrame(res).to_string(index=False)); print('coefs (season, market, model):',co)
X=np.c_[lg(e.p_mkt),lg(e.p_model)]; m=LogisticRegression(C=1e6).fit(X,e.y); print('pooled coefs market %.3f model %.3f'%tuple(m.coef_[0]))
rng=np.random.default_rng(0); dates=e.game_date.astype(str).values; ud=np.unique(dates); idx={u:np.where(dates==u)[0] for u in ud}; b=[]
for _ in range(200):
    pick=np.concatenate([idx[u] for u in rng.choice(ud,len(ud))]); b.append(LogisticRegression(C=1e6).fit(X[pick],e.y.values[pick]).coef_[0][1])
print('model coef 95%% CI %s'%np.round(np.percentile(b,[2.5,97.5]),3))
f=d[d.m_mkt.notna()]; A=np.c_[np.ones(len(f)),f.m_mkt,f.m_model]; print('margin = %.2f + %.3f*market + %.3f*model'%tuple(np.linalg.lstsq(A,f.margin,rcond=None)[0]))
o=d[d.m_open.notna()&d.m_mkt.notna()]
gap=o.m_model-o.m_open; mv=o.m_mkt-o.m_open
print('\nOpening spreads: %d games, seasons %s; corr(model - open, close - open) = %.3f'%(len(o),sorted(o.season.unique()),np.corrcoef(gap,mv)[0,1]))
for lo,hi in ((1,2),(2,4),(4,99)):
    sel=gap.abs().between(lo,hi,inclusive='left'); print('  |model-open| %g-%g pts: n=%d, close moved toward model %.0f%%, moved away %.0f%%, avg %.2f pts toward'%(lo,hi,sel.sum(),100*(np.sign(mv[sel])==np.sign(gap[sel])).mean(),100*((np.sign(mv[sel])==-np.sign(gap[sel]))&(mv[sel]!=0)).mean(),float((np.sign(gap[sel])*mv[sel]).mean())))
d.to_parquet('cbb_priced.parquet')
