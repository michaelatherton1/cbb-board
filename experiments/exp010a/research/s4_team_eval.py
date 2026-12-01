import numpy as np, pandas as pd, sys
OUT = '/home/claude/scratch/exp010/out/'
proj = pd.read_parquet(OUT + (sys.argv[1] if len(sys.argv) > 1 else 'team_proj_M250.parquet'))
tr = pd.read_parquet(OUT + 'team_ratings.parquet')
b = pd.read_parquet(OUT + 'base_pred.parquet')
b = b[b.day <= 30]
res = b.margin - b.pred_margin
tm = pd.concat([pd.DataFrame(dict(season=b.season, team_id=b.home_id, res=res, poss=b.raw_poss)),
                pd.DataFrame(dict(season=b.season, team_id=b.away_id, res=-res, poss=b.raw_poss))])
tm = tm.groupby(['season', 'team_id']).agg(res=('res', 'mean'), n=('res', 'size'), poss=('poss', 'mean')).reset_index()
# early-season actual net (pts/100) relative to prior: residual/poss*100 (approx: margin residual per 100 poss)
tm['res100'] = 100 * tm.res / tm.poss
d = tr[tr.season >= 2014].merge(proj, on=['season', 'team_id'], how='left').merge(tm, on=['season', 'team_id'], how='left')
d = d.dropna(subset=['pri_net'])
print('teams', len(d), 'with proj', d.proj.notna().sum())
d = d.dropna(subset=['proj'])
d['gap'] = d.proj - d.pri_net
def r2(y, yh): return 1 - ((y - yh) ** 2).sum() / ((y - y.mean()) ** 2).sum()
print('\nTarget = pure in-season net (pts/100), per-season stats')
rows = []
for s, g in d.groupby('season'):
    rows.append(dict(season=s, corr_pri=np.corrcoef(g.pri_net, g.pure_net)[0, 1], corr_proj=np.corrcoef(g.proj, g.pure_net)[0, 1],
                     corr_gap_resid=np.corrcoef(g.gap, g.pure_net - g.pri_net)[0, 1]))
print(pd.DataFrame(rows).round(3).to_string(index=False))
# season-out regression: pure_net ~ a + b*pri + c*proj
print('\nSeason-out OLS: pure_net ~ pri_net + proj  (and pri only)')
out = []
for s in sorted(d.season.unique()):
    trn, te = d[d.season != s], d[d.season == s]
    A = np.c_[np.ones(len(trn)), trn.pri_net, trn.proj]; beta = np.linalg.lstsq(A, trn.pure_net, rcond=None)[0]
    A0 = np.c_[np.ones(len(trn)), trn.pri_net]; b0 = np.linalg.lstsq(A0, trn.pure_net, rcond=None)[0]
    yh = np.c_[np.ones(len(te)), te.pri_net, te.proj] @ beta; yh0 = np.c_[np.ones(len(te)), te.pri_net] @ b0
    out.append(dict(season=s, rmse_pri_raw=np.sqrt(((te.pure_net - te.pri_net) ** 2).mean()), rmse_pri_ols=np.sqrt(((te.pure_net - yh0) ** 2).mean()),
                    rmse_both=np.sqrt(((te.pure_net - yh) ** 2).mean()), b_pri=beta[1], b_proj=beta[2]))
o = pd.DataFrame(out); print(o.round(3).to_string(index=False)); print(o.mean().round(3).to_dict())
f = d[d.season <= 2017]
A = np.c_[np.ones(len(f)), f.pri_net, f.proj]; beta = np.linalg.lstsq(A, f.pure_net, rcond=None)[0]
print('fit 2014-2017: pure_net = %.3f + %.3f*pri_net + %.3f*proj' % tuple(beta))
# early residual (days 0-30) on gap
e = d.dropna(subset=['res'])
for nm, g in [('2014-17', e[e.season <= 2017]), ('2018-20', e[e.season >= 2018])]:
    sl = np.polyfit(g.gap, g.res100, 1, w=np.sqrt(g.n))
    print(f'{nm}: early resid (per100) on gap: slope {sl[0]:.3f}, corr {np.corrcoef(g.gap, g.res100)[0,1]:.3f}; team-season sd(res100) {g.res100.std():.2f}')
d.to_parquet(OUT + (sys.argv[2] if len(sys.argv) > 2 else 'team_eval.parquet'))
