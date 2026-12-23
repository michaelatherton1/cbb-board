import sys, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
from scipy.stats import norm
sys.argv=['x','none']; exec(open('/home/claude/work/nba_margin.py').read().split("if PHASE=='choose'")[0])
out=[]
for s in [2018,2019,2020,2021,2022,2023,2024,2025,2026,2027]:
    tr=d[(d.season>2015)&(d.season<s)&d.margin.notna()]; te=d[d.season==s].copy()
    m,sig=fit(tr,FD); te['m_model']=pred(m,te,FD); te['sigma']=sig; te['p_model']=norm.cdf(te.m_model/sig)
    out.append(te[['game_id','season','game_date','home','away','margin','m_model','p_model','sigma','playoff','neutral_site']])
o=pd.concat(out); o.to_parquet('/home/claude/work/pricing/nba_model_preds.parquet'); print(o.groupby('season').size().to_dict(), o.margin.notna().sum())
