import pandas as pd, numpy as np
exec(open('luck.py').read().split('res = []')[0])   # reuse T (per team-game luck) and B
T = T.sort_values('date')
# luck to date (strictly before each game), per team-season: running means
g = T.groupby(['season', 'team'])
for c in ['l3', 'lft', 'o_l3', 'o_lft']:
    T[c + '_td'] = g[c].transform(lambda x: x.shift(1).expanding().mean())
T['n_td'] = g.cumcount()
feat = T[['game_id', 'team', 'n_td', 'l3_td', 'lft_td', 'o_l3_td', 'o_lft_td']]
b = B[['game_id', 'season', 'day', 'home_id', 'away_id', 'margin', 'pred_margin']].copy()
b['home_id'] = b.home_id.astype(float); b['away_id'] = b.away_id.astype(float)
b = b.merge(feat.add_prefix('h_'), left_on=['game_id', 'home_id'], right_on=['h_game_id', 'h_team']).merge(
    feat.add_prefix('a_'), left_on=['game_id', 'away_id'], right_on=['a_game_id', 'a_team'])
b = b[(b.h_n_td >= 5) & (b.a_n_td >= 5)].dropna()
F = ['l3_td', 'lft_td', 'o_l3_td', 'o_lft_td']
X = np.column_stack([b['h_' + f] - b['a_' + f] for f in F]); y = (b.margin - b.pred_margin).to_numpy()
tr = (b.season <= 2016).to_numpy(); te = ~tr
coef, *_ = np.linalg.lstsq(X[tr], y[tr], rcond=None)
print("coefs (home-away diff of luck-to-date; fit 2013-16):", dict(zip(F, coef.round(3))))
adj = b.pred_margin + X @ coef
for name, mask in [('2017-20 all', te), ('2017-20 day 31+', te & (b.day > 30).to_numpy())]:
    m0 = np.abs(b.margin - b.pred_margin)[mask].mean(); m1 = np.abs(b.margin - adj)[mask].mean()
    print(f"{name:16s} n={mask.sum():6d}  MAE {m0:.4f} -> {m1:.4f}  ({m1-m0:+.4f})")
for s in range(2017, 2021):
    mk = (b.season == s).to_numpy()
    print(f"   {s}: {np.abs(b.margin - b.pred_margin)[mk].mean() - 0:.3f} -> {np.abs(b.margin - adj)[mk].mean():.3f}")
