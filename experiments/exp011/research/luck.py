import pandas as pd, numpy as np
B = pd.read_parquet('/home/claude/wt/exp-006-totals/data/backtest_exp006_lam_style12.parquet')
B = B[(B.season >= 2013) & (B.season <= 2020) & B.d1]
rows = []
for s in range(2013, 2021):
    t = pd.read_parquet(f'/home/claude/cbb-board/data/team_box_{s}.parquet')
    t = t[t.game_id.isin(B.game_id)]
    num = lambda c: pd.to_numeric(t[c], errors='coerce')
    x = pd.DataFrame(dict(season=s, game_id=t.game_id, date=pd.to_datetime(t.game_date), team=pd.to_numeric(t.team_id), opp=pd.to_numeric(t.opponent_team_id),
        tpm=num('three_point_field_goals_made'), tpa=num('three_point_field_goals_attempted'),
        ftm=num('free_throws_made'), fta=num('free_throws_attempted')))
    rows.append(x)
T = pd.concat(rows).dropna()
lg = T.groupby('season')[['tpm', 'tpa', 'ftm', 'fta']].sum(); lg3 = lg.tpm / lg.tpa; lgft = lg.ftm / lg.fta
T['l3'] = (T.tpm - T.tpa * T.season.map(lg3)) * 3      # points from 3P% above league average
T['lft'] = T.ftm - T.fta * T.season.map(lgft)
opp = T[['game_id', 'team', 'l3', 'lft']].rename(columns={'team': 'opp', 'l3': 'o_l3', 'lft': 'o_lft'})
T = T.merge(opp, on=['game_id', 'opp'])
res = []
for cut_md in ['01-01', '01-15', '02-01']:
    for s in range(2013, 2021):
        cut = pd.Timestamp(f'{s}-{cut_md}')
        pre = T[(T.season == s) & (T.date < cut)].groupby('team')[['l3', 'lft', 'o_l3', 'o_lft']].agg(['mean', 'size'])
        pre.columns = ['off3', 'n', 'offft', 'n2', 'def3', 'n3', 'defft', 'n4']; pre = pre[pre.n >= 8]
        b = B[(B.season == s) & (pd.to_datetime(B.date) >= cut)]
        r = b.margin - b.pred_margin
        post = pd.concat([pd.DataFrame(dict(team=b.home_id.astype(float), r=r)), pd.DataFrame(dict(team=b.away_id.astype(float), r=-r))]).groupby('team').r.agg(['mean', 'size'])
        m = pre.join(post, how='inner'); m = m[m['size'] >= 5]; m['season'] = s; m['cut'] = cut_md
        res.append(m)
R = pd.concat(res)
print("team-season-cuts:", len(R))
X = R[['off3', 'offft', 'def3', 'defft']].to_numpy(); X = np.column_stack([np.ones(len(X)), X]); y = R['mean'].to_numpy(); w = R['size'].to_numpy()
W = np.sqrt(w)[:, None]; b, *_ = np.linalg.lstsq(X * W, y * W[:, 0], rcond=None)
e = y - X @ b; se = np.sqrt(np.diag(np.linalg.inv((X * W).T @ (X * W))) * np.sum(w * e**2) / (w.sum() - 5))
for name, bi, si in zip(['const', 'own 3P luck', 'own FT luck', 'opp 3P luck', 'opp FT luck'], b, se):
    print(f"  {name:12s} {bi:+.3f}  (se {si:.3f})   pts of later residual per pt/game of luck so far")
print("sd of luck (pts/game):", R[['off3', 'offft', 'def3', 'defft']].std().round(2).to_dict())
