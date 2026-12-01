import pandas as pd, numpy as np
D = '/home/claude/wt/cbbd-data/cbbd/'
teams = pd.read_parquet(D + 'teams.parquet')[['id', 'sourceId', 'school']]
cb2espn = dict(zip(teams.id, pd.to_numeric(teams.sourceId, errors='coerce')))
r = pd.read_parquet(D + 'recruiting_players.parquet')
r['team'] = r.committedTo_id.map(cb2espn)
b = pd.read_parquet('/home/claude/wt/exp-006-totals/data/backtest_exp006_lam_style12.parquet')
b = b[(b.season <= 2020) & (b.season >= 2013) & b.d1 & (b.day <= 30)]
res = b.margin - b.pred_margin
tm = pd.concat([pd.DataFrame(dict(season=b.season, team=b.home_id.astype(float), res=res)),
                pd.DataFrame(dict(season=b.season, team=b.away_id.astype(float), res=-res))])
tm = tm.groupby(['season', 'team']).res.agg(['mean', 'size']).reset_index().rename(columns={'mean': 'res', 'size': 'n'})
print("team-seasons", len(tm), "sd of early residual", round(tm.res.std(), 2))
for off in (0, 1):
    rr = r.assign(season=r.year + off)
    f = rr.groupby(['season', 'team']).agg(n_rec=('id', 'size'), n4=('stars', lambda s: (s >= 4).sum()), n5=('stars', lambda s: (s >= 5).sum()),
                                         top100=('ranking', lambda s: (s <= 100).sum()), excess=('rating', lambda s: np.clip(s - 0.85, 0, None).sum())).reset_index()
    m = tm.merge(f, on=['season', 'team'], how='left').fillna(0)
    print(f"\nclass year + {off} = season:")
    for c in ['n_rec', 'n4', 'n5', 'top100', 'excess']:
        w = m.n; x = m[c]; y = m.res
        beta = np.cov(x, y, aweights=w)[0, 1] / np.cov(x, y, aweights=w)[0, 0]
        print(f"   {c:7s} corr {np.corrcoef(x, y)[0,1]:+.3f}  slope {beta:+.2f} pts per unit  (teams with any: {(x>0).sum()})")
    top = m.sort_values('excess', ascending=False).head(8)
    print(top.assign(name=top.team.map(teams.assign(k=pd.to_numeric(teams.sourceId, errors="coerce")).dropna(subset=["k"]).drop_duplicates("k").set_index("k").school))[['season', 'name', 'n5', 'top100', 'excess', 'res', 'n']].round(2).to_string(index=False))
