import numpy as np, pandas as pd, itertools, warnings; warnings.filterwarnings('ignore')
from sklearn.linear_model import LogisticRegression
D=pd.read_parquet('kalshi_10am.parquet')
lg_=lambda p: np.log(np.clip(p,1e-3,1-1e-3)/(1-np.clip(p,1e-3,1-1e-3))); br=lambda p,y: float(((p-y)**2).mean())
for L,g in D.groupby('lg'):
    h=g[g.p_close.notna()]
    print(f'\n== {L}: {len(g)} games | Brier: Kalshi 10am {br(g.p_k,g.y):.4f}, model {br(g.p_model,g.y):.4f}' + (f', closing line {br(h.p_close,h.y):.4f} (n={len(h)})' if len(h) else ''))
    X=np.c_[lg_(g.p_k),lg_(g.p_model)]; m=LogisticRegression(C=1e6).fit(X,g.y)
    rng=np.random.default_rng(0); b=[LogisticRegression(C=1e6).fit(X[k],g.y.values[k]).coef_[0][1] for k in (rng.integers(0,len(g),len(g)) for _ in range(500))]
    print('   weight on Kalshi %.2f, on model %.2f (95%% CI %.2f to %.2f)'%(*m.coef_[0],*np.percentile(b,[2.5,97.5])))
    if len(h): print('   does the model predict the move from 10am to close? corr(model - 10am, close - 10am) = %.3f'%np.corrcoef(h.p_model-h.p_k,h.p_close-h.p_k)[0,1])
def bets(g,w,me,floor=0.2,gap=0.15):
    pe=w*g.p_model+(1-w)*g.p_k; out=[]
    for side in ('home','away'):
        p=pe if side=='home' else 1-pe; q=g.ha if side=='home' else g.aa; y=g.y if side=='home' else 1-g.y
        pc=g.p_close if side=='home' else 1-g.p_close
        fee=0.07*q*(1-q); e=p-q-fee
        ok=(e>=me)&(q>=floor)&((g.p_model-g.p_k).abs()<=gap)
        out.append(pd.DataFrame(dict(game_id=g.game_id,date=g.date,edge=e,q=q,fee=fee,y=y,pnl=np.where(y==1,1-q,-q)-fee,clv=pc-q-fee,ok=ok)))
    b=pd.concat(out); return b[b.ok].sort_values('edge',ascending=False).drop_duplicates('game_id')
def s(b):
    if not len(b): return dict(bets=0)
    st=(b.q+b.fee).sum(); return dict(bets=len(b),win=round(b.y.mean(),3),avg_price=round(b.q.mean(),3),roi=round(b.pnl.sum()/st,3),cv_c=round(100*b.clv.mean(),2) if b.clv.notna().any() else None)
for L,g in D.groupby('lg'):
    g=g.sort_values('date'); cut=g.date.iloc[len(g)//2]; ch,ck=g[g.date<cut],g[g.date>=cut]
    rows=[dict(w=w,min_edge=me,**s(bets(ch,w,me))) for w,me in itertools.product((0.25,0.5,0.75,1.0),(0.0,0.01,0.02,0.03,0.05))]
    r=pd.DataFrame(rows); print(f'\n== {L} rules, choose half (before {cut.date()}), Kalshi ask + taker fee:'); print(r.to_string(index=False))
    rr=r[r.bets>=25]; best=rr.sort_values('roi',ascending=False).iloc[0] if len(rr) else None
    if best is not None:
        print(f'   chosen w={best.w}, min edge={best.min_edge} -> CHECK half:', s(bets(ck,best.w,best.min_edge)))
    print('   all games, model alone (w=1), edge>=0.03:', s(bets(g,1.0,0.03)))
