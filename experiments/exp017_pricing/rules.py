"""Betting-rule test at OPENING prices with Kalshi-style costs. Assumptions (labelled): entry = de-vigged opening
probability + 1c (half of a 2c spread) ; taker fee 0.07*q*(1-q) per $1 contract ; flat 1-contract stakes ;
one side per game ; outcome settles at $1/$0. Closing value = de-vigged closing probability - entry - fee."""
import numpy as np, pandas as pd
HALF_SPREAD, FEE = 0.01, 0.07
def sim(g, w, min_edge, floor=0.20, max_gap=0.15, est='p_model'):
    pe = w * g[est] + (1 - w) * g.p_open
    out = []
    for side in ('home', 'away'):
        p = pe if side == 'home' else 1 - pe
        po = g.p_open if side == 'home' else 1 - g.p_open
        pc = g.p_mkt if side == 'home' else 1 - g.p_mkt
        y = g.y if side == 'home' else 1 - g.y
        q = (po + HALF_SPREAD).clip(0.01, 0.99); fee = FEE * q * (1 - q)
        edge = p - q - fee
        ok = (edge >= min_edge) & (q >= floor) & ((g[est] - g.p_open).abs() <= max_gap)
        out.append(pd.DataFrame(dict(game_id=g.game_id, date=g.game_date, side=side, q=q, fee=fee, edge=edge, y=y,
                                     clv=pc - q - fee, pnl=np.where(y == 1, 1 - q, -q) - fee, ok=ok)))
    b = pd.concat(out); b = b[b.ok].sort_values('edge', ascending=False).drop_duplicates('game_id')
    return b
def summ(b):
    if not len(b): return dict(bets=0)
    st = (b.q + b.fee).sum()
    g = b.groupby(pd.to_datetime(b.date).dt.date)[['pnl','clv']].sum(); rng = np.random.default_rng(0); r = []; c = []
    days = g.index.to_numpy(); cnt = b.groupby(pd.to_datetime(b.date).dt.date).size(); stake = b.assign(s=b.q+b.fee).groupby(pd.to_datetime(b.date).dt.date).s.sum()
    for _ in range(2000):
        k = rng.integers(0, len(days), len(days)); r.append(g.pnl.values[k].sum() / stake.values[k].sum()); c.append(g.clv.values[k].sum() / cnt.values[k].sum())
    return dict(bets=len(b), win_rate=round(b.y.mean(), 3), avg_price=round(b.q.mean(), 3), roi=round(b.pnl.sum() / st, 4),
                roi_ci=tuple(np.round(np.percentile(r, [2.5, 97.5]), 3)), closing_value_c=round(100 * b.clv.mean(), 2),
                cv_ci_c=tuple(np.round(100 * np.percentile(c, [2.5, 97.5]), 2)))
