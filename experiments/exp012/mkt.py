import pandas as pd, numpy as np
b = pd.read_parquet('/home/claude/wt/exp-006-totals/data/backtest_exp006_lam_style12.parquet')
b = b[(b.season >= 2013) & (b.season <= 2020) & b.d1].copy()
b['date'] = pd.to_datetime(b.date)
neu = 'neutral' if 'neutral' in b else [c for c in b.columns if 'neutral' in c][0]
print("sign check corr(margin, spread_close):", round(b.margin.corr(b.spread_close), 3))
b['mkt_close'] = -b.spread_close            # market expected home margin
# (1) blend model vs the SAME game's close, by day bucket
c = b[b.mkt_close.notna()]
print("\n(1) best weight on the model vs the game's own closing line (2013-2020):")
for lo, hi in [(0, 14), (15, 30), (31, 60), (61, 200)]:
    s = c[c.day.between(lo, hi)]
    ws = np.arange(0, 0.41, 0.05); m = [np.abs(s.margin - (w * s.pred_margin + (1 - w) * s.mkt_close)).mean() for w in ws]
    print(f"   days {lo:3d}-{hi:3d} n={len(s):6d} close MAE {m[0]:.3f} model {np.abs(s.margin - s.pred_margin).mean():.3f}  best w {ws[int(np.argmin(m))]:.2f} -> {min(m):.3f}")
# (2) market ratings from PAST games' closing lines (same season, strictly before the date), ridge
def market_ratings(season_df, lam=3.0):
    teams = pd.unique(season_df[['home_id', 'away_id']].values.ravel()); idx = {t: i for i, t in enumerate(teams)}
    out = np.full(len(season_df), np.nan)
    sd = season_df.sort_values('date'); dates = sd.date.unique()
    tr = sd[sd.mkt_close.notna()]
    for d in dates:
        past = tr[tr.date < d]
        if len(past) < 50: continue
        n = len(teams); X = np.zeros((len(past), n + 1))
        X[np.arange(len(past)), past.home_id.map(idx)] = 1; X[np.arange(len(past)), past.away_id.map(idx)] = -1
        X[:, n] = (~past[neu].astype(bool)).astype(float)
        A = X.T @ X + lam * np.eye(n + 1); A[n, n] -= lam - 1e-6
        beta = np.linalg.solve(A, X.T @ past.mkt_close.to_numpy())
        today = sd.date == d
        g = sd[today]
        out_vals = beta[g.home_id.map(idx).to_numpy()] - beta[g.away_id.map(idx).to_numpy()] + beta[n] * (~g[neu].astype(bool)).astype(float).to_numpy()
        out[np.where(sd.index.isin(g.index))[0]] = out_vals
    return pd.Series(out, index=sd.index)
parts = [market_ratings(b[b.season == s]) for s in range(2013, 2021)]
b['mkt_rating'] = pd.concat(parts)
e = b[b.mkt_rating.notna()]
print("\n(2) market ratings from past closing lines (no info about the game itself):")
for lo, hi in [(0, 30), (31, 60), (61, 200)]:
    for yrs, name in [((2013, 2016), 'fit'), ((2017, 2020), 'eval')]:
        s = e[e.day.between(lo, hi) & e.season.between(*yrs)]
        ws = np.arange(0, 1.01, 0.1); m = [np.abs(s.margin - (w * s.pred_margin + (1 - w) * s.mkt_rating)).mean() for w in ws]
        print(f"   {name} {yrs} days {lo:3d}-{hi:3d} n={len(s):6d} model {m[-1]:.3f} mkt-rating {m[0]:.3f} best w_model {ws[int(np.argmin(m))]:.1f} -> {min(m):.3f}"
              + (f"   | game's close {np.abs(s.margin - s.mkt_close).mean():.3f} (n {s.mkt_close.notna().sum()})" if name == 'eval' else ''))
