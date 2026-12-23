import numpy as np, pandas as pd, glob, warnings; warnings.filterwarnings('ignore')
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression
P=pd.read_parquet('nba_model_preds.parquet')
L=pd.concat([pd.read_parquet(f) for f in glob.glob('lines_nba_*.parquet')])
d=P.merge(L,on='game_id',how='inner'); d=d[d.margin.notna()&(d.margin!=0)]
for c in ('ml_home_close','ml_away_close','ml_home_open','ml_away_open','spread_home','spread_open'):
    d[c]=pd.to_numeric(d.get(c),errors='coerce')
imp=lambda x: np.where(x>0,100/(x+100),-x/(-x+100))
def devig(h,a):
    ih,ia=imp(h),imp(a); return ih/(ih+ia), ih+ia-1
ok=d.ml_home_close.notna()&d.ml_away_close.notna()&(d.ml_home_close.abs()>=100)&(d.ml_away_close.abs()>=100)
d['p_mkt']=np.nan; d['vig']=np.nan
d.loc[ok,'p_mkt'],d.loc[ok,'vig']=devig(d.loc[ok,'ml_home_close'].values,d.loc[ok,'ml_away_close'].values)
oko=d.ml_home_open.notna()&d.ml_away_open.notna()&(d.ml_home_open.abs()>=100)&(d.ml_away_open.abs()>=100) if 'ml_home_open' in d else ok&False
d['p_open']=np.nan; d.loc[oko,'p_open']=devig(d.loc[oko,'ml_home_open'].values,d.loc[oko,'ml_away_open'].values)[0]
d['m_mkt']=-d.spread_home
d=d[d.p_mkt.notna()&d.m_mkt.notna()]
d['y']=(d.margin>0).astype(float)
lg=lambda p: np.log(np.clip(p,1e-4,1-1e-4)/(1-np.clip(p,1e-4,1-1e-4)))
br=lambda p,y: float(((p-y)**2).mean()); ll=lambda p,y: float(-(y*np.log(np.clip(p,1e-4,1-1e-4))+(1-y)*np.log(1-np.clip(p,1e-4,1-1e-4))).mean())
print('games with closing ML and spread:', len(d)); print('median vig %.3f'%d.vig.median())
rows=[]
for s,g in d.groupby('season'):
    rows.append(dict(season=s,n=len(g),mkt_margin_miss=round((g.margin-g.m_mkt).abs().mean(),2),model_margin_miss=round((g.margin-g.m_model).abs().mean(),2),
        mkt_brier=round(br(g.p_mkt,g.y),4),model_brier=round(br(g.p_model,g.y),4),corr_model_mkt=round(np.corrcoef(g.m_model,g.m_mkt)[0,1],3)))
print(pd.DataFrame(rows).to_string(index=False))
# walk-forward blend: logit(p) = c0 + c1 logit(mkt) + c2 logit(model)
seas=sorted(d.season.unique()); res=[]; coefs=[]
for s in seas[1:]:
    tr=d[d.season<s]; te=d[d.season==s]
    X=lambda g: np.c_[lg(g.p_mkt),lg(g.p_model)]
    m=LogisticRegression(C=1e6).fit(X(tr),tr.y); m0=LogisticRegression(C=1e6).fit(lg(tr.p_mkt).to_numpy()[:,None],tr.y)
    pb=m.predict_proba(X(te))[:,1]; p0=m0.predict_proba(lg(te.p_mkt).to_numpy()[:,None])[:,1]
    coefs.append((s,*np.round(m.coef_[0],3)))
    res.append(dict(season=s,n=len(te),brier_market=round(br(te.p_mkt,te.y),5),brier_market_recal=round(br(p0,te.y),5),brier_blend=round(br(pb,te.y),5),
                    ll_market=round(ll(te.p_mkt,te.y),5),ll_blend=round(ll(pb,te.y),5)))
r=pd.DataFrame(res); print('\nWalk-forward blend (fit on earlier seasons):'); print(r.to_string(index=False)); print('coefs (season, market, model):',coefs)
n=r.n.sum(); print('pooled out-of-sample: brier market %.5f | recal market %.5f | blend %.5f'%(np.average(r.brier_market,weights=r.n),np.average(r.brier_market_recal,weights=r.n),np.average(r.brier_blend,weights=r.n)))
# pooled coefficient with bootstrap by date
X=np.c_[lg(d.p_mkt),lg(d.p_model)]; m=LogisticRegression(C=1e6).fit(X,d.y); print('pooled coefs market %.3f model %.3f'%tuple(m.coef_[0]))
rng=np.random.default_rng(0); dates=d.game_date.astype(str).values; ud=np.unique(dates); idx={u:np.where(dates==u)[0] for u in ud}; b=[]
for _ in range(300):
    pick=np.concatenate([idx[u] for u in rng.choice(ud,len(ud))]); b.append(LogisticRegression(C=1e6).fit(X[pick],d.y.values[pick]).coef_[0][1])
print('model coef 95%% CI %s'%np.round(np.percentile(b,[2.5,97.5]),3))
# margin regression
import numpy.linalg as la
A=np.c_[np.ones(len(d)),d.m_mkt,d.m_model]; beta=la.lstsq(A,d.margin,rcond=None)[0]; print('margin = %.2f + %.3f*market + %.3f*model'%tuple(beta))
# opening -> closing: does model disagreement with the opener predict the move?
o=d[d.p_open.notna()]
if len(o):
    gap=o.p_model-o.p_open; move=o.p_mkt-o.p_open
    print('\nOpening lines (DraftKings, %d games, seasons %s): corr(model minus open, close minus open) = %.3f'%(len(o),sorted(o.season.unique()),np.corrcoef(gap,move)[0,1]))
    for lo,hi in ((0.02,0.04),(0.04,0.07),(0.07,1)):
        sel=gap.abs().between(lo,hi); 
        if sel.sum(): print('  |model-open| %.2f-%.2f: n=%d, close moved toward model in %.0f%% (avg move toward model %.2f pts)'%(lo,hi,sel.sum(),100*(np.sign(move[sel])==np.sign(gap[sel])).mean(),100*float((np.sign(gap[sel])*move[sel]).mean())))
    print('  brier open %.4f close %.4f model %.4f'%(br(o.p_open,o.y),br(o.p_mkt,o.y),br(o.p_model,o.y)))
d.to_parquet('nba_priced.parquet')
