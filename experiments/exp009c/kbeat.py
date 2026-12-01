import pandas as pd, numpy as np, json
from scipy.stats import norm
K = pd.read_parquet('ksnaps.parquet'); K['tip'] = pd.to_datetime(K.tipoff, utc=True); K = K[K.t < K.tip].copy()
K['hrs'] = (K.tip - K.t).dt.total_seconds() / 3600; K['size'] = pd.to_numeric(K['size'], errors='coerce')
S = pd.read_parquet('snaps.parquet'); S['tip'] = pd.to_datetime(S.tipoff, utc=True)
R = pd.read_csv('/home/claude/wt/main-merge/data/out/results_games.csv'); R = R[R.d1 & R.margin.notna()].drop_duplicates('game_id').set_index('game_id')
cal = json.load(open('/home/claude/wt/main-merge/data/calibration_projection_luck.json'))
SD_M, SD_T = cal.get('resid_sd', 10.5), cal.get('total_sd', 17.0)
R['bias_t'] = (R.total_close - R.pred_total).expanding().mean().shift(1).fillna(0)   # rough to-date bias (sorted by row order)
fee = lambda p: np.ceil(0.07 * p * (1 - p) * 100) / 100                               # taker fee per contract, rounded up to 1c
def dk_at(gid, market, t):
    s = S[(S.game_id == gid) & (S.market == market) & (S.t <= t)].sort_values('t')
    if not len(s): return np.nan
    s = s[s.t == s.t.max()]
    if market == 'spread':
        h = s[s.side == 'home']; a = s[s.side == 'away']
        return -h.line.iloc[0] if len(h) else (a.line.iloc[0] if len(a) else np.nan)   # home margin
    o = s[s.side == 'over']; return o.line.iloc[0] if len(o) else np.nan
rows = []
for (gid, mk), g in K[K.market.isin(['spread', 'total']) & K.hrs.between(2, 8)].groupby(['game_id', 'market']):
    if gid not in R.index: continue
    t = g.t.iloc[(g.hrs - 4).abs().argmin()]; snap = g[g.t == t]
    r = R.loc[gid]; dk = dk_at(gid, mk, t)
    if mk == 'spread':
        mu_model, sd, act = r.pred_margin, SD_M, r.margin
    else:
        mu_model, sd, act = r.pred_total + r.bias_t, SD_T, r.total
    blend = dk + 0.25 * (mu_model - dk) if not np.isnan(dk) else np.nan
    for q in snap.itertuples():
        if not (0.15 <= q.ask <= 0.85) or not (q.size >= 50): continue
        # rung: spread side home with line L means "home wins by more than -L"; away: "away wins by more than -L"
        if mk == 'spread':
            k = -q.line; sgn = 1 if q.side == 'home' else -1          # event: sgn*margin > k
            p = lambda mu: 1 - norm.cdf((k - sgn * mu) / sd); win = sgn * act > k
        else:
            k = q.line; sgn = 1 if q.side == 'over' else -1
            p = lambda mu: (1 - norm.cdf((k - mu) / sd)) if sgn == 1 else norm.cdf((k - mu) / sd); win = (act > k) if sgn == 1 else (act < k)
        last = K[(K.game_id == gid) & (K.market == mk) & (K.side == q.side) & (K.line == q.line)].sort_values('t').iloc[-1]
        rows.append(dict(gid=gid, market=mk, hrs=round(snap.hrs.iloc[0], 1), side=q.side, line=q.line, ask=q.ask, fee=fee(q.ask), size=q.size,
                         p_model=p(mu_model), p_blend=p(blend) if not np.isnan(blend) else np.nan, p_dk=p(dk) if not np.isnan(dk) else np.nan,
                         last_ask=last.ask, win=bool(win)))
X = pd.DataFrame(rows); X['cost'] = X.ask + X.fee
print(f"Kalshi rungs (15-85c, >=50 contracts at the ask) at the snapshot nearest 4h before tip: {len(X)} rungs in {X.gid.nunique()} game-markets")
print(f"How Kalshi's ask compares with DK-implied fair (same moment): mean ask+fee - p_dk = {(X.cost - X.p_dk).mean():+.3f} per contract")
for src in ['p_model', 'p_blend']:
    for th in (0.03, 0.06):
        X['edge'] = X[src] - X.cost
        best = X[X.edge >= th].sort_values('edge').groupby(['gid', 'market']).tail(1)   # one bet per game-market
        if not len(best): continue
        pnl = np.where(best.win, 1 - best.cost, -best.cost); clv = best.last_ask - best.ask
        for mk in ['spread', 'total']:
            b = best.market == mk
            if b.sum() == 0: continue
            print(f"{src:7s} edge>={th:.2f} {mk:6s}: bets {b.sum():3d}  claimed edge {best.edge[b].mean():+.3f}  win {best.win[b].mean():.0%} "
                  f"(avg price {best.ask[b].mean():.2f})  P&L {pnl[b].sum():+.1f} on {best.cost[b].sum():.1f} staked = ROI {pnl[b].sum()/best.cost[b].sum():+.1%}  "
                  f"Kalshi price later moved {clv[b].mean():+.3f} toward us")
