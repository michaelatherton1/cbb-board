import sys, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
from scipy.stats import norm
sys.argv=['x','none']; exec(open('/home/claude/work/nba_margin.py').read().split("if PHASE=='choose'")[0])
out=[]
for s in [2026,2027]:
    tr=d[(d.season>2015)&(d.season<s)&d.margin.notna()]; te=d[d.season==s].copy()
    m,sig=fit(tr,FC); te['m_C']=pred(m,te,FC); te['p_C']=norm.cdf(te.m_C/sig); out.append(te[['game_id','m_C','p_C']])
pd.concat(out).to_parquet('/home/claude/work/pricing/nba_model_c.parquet')
