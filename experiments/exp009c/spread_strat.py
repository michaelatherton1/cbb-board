import pandas as pd, numpy as np
c = pd.read_parquet('candles.parquet'); E = pd.read_parquet('events.parquet').drop_duplicates('event_ticker').set_index('event_ticker')
c['mid'] = (c.yes_bid_close + c.yes_ask_close) / 2
c['ok'] = (c.yes_bid_close > 0.02) & (c.yes_ask_close < 0.98) & ((c.yes_ask_close - c.yes_bid_close) <= 0.15)
c['p_over'] = np.where(c.is_home, c.mid, 1 - c.mid)          # P(Kalshi-home margin > x)
def center(g):
    g = g[g.ok].sort_values('x')
    if len(g) < 2: return np.nan
    x, p = g.x.to_numpy(), g.p_over.to_numpy()
    for i in range(len(x) - 1):
        if p[i] >= 0.5 >= p[i + 1] and p[i] != p[i + 1]:
            return x[i] + (p[i] - 0.5) / (p[i] - p[i + 1]) * (x[i + 1] - x[i])
    return np.nan
P = c.groupby(['event_ticker', 'ts']).apply(center, include_groups=False).rename('center').reset_index()
P = P.merge(c.groupby(['event_ticker', 'ts']).agg(h_tip=('h_tip', 'first'), vol=('volume', 'sum')).reset_index(), on=['event_ticker', 'ts'])
sg = np.where(E.flip.astype(bool), -1.0, 1.0)
E['model_k'] = E.pred_margin * sg; E['open_k'] = -E.spread_open * sg; E['close_k'] = -E.spread_close * sg
E['month'] = E.tip.dt.strftime('%Y-%m')
P = P.join(E[['model_k', 'open_k', 'close_k', 'season', 'month']], on='event_ticker'); P.to_parquet('panel.parquet')
sane = (P.close_k - P.open_k).abs() <= 8
b = pd.cut(P.h_tip, [0, 3, 6, 12, 18, 24, 36], labels=['0-3h', '3-6h', '6-12h', '12-18h', '18-24h', '24-36h'])
t = P[sane].assign(b=b[sane]).groupby(['season', 'b'], observed=True).apply(lambda x: pd.Series(dict(events=x.event_ticker.nunique(), valid=x.center.notna().mean(),
    off_open=(x.center - x.open_k).abs().mean(), off_close=(x.center - x.close_k).abs().mean(),
    move_done=((x.center - x.open_k) / (x.close_k - x.open_k))[(x.close_k - x.open_k).abs() >= 1.5].median(),
    contracts=x.vol.sum() / x.event_ticker.nunique())), include_groups=False)
print("Kalshi SPREAD lifecycle vs DK open/close (home-margin points):"); print(t.round(2).to_string())
taker = lambda p: np.ceil(0.07 * p * (1 - p) * 100) / 100
maker = lambda p: np.ceil(0.0175 * p * (1 - p) * 100) / 100
last = c.sort_values('ts').groupby('ticker').last().mid
cg = {k: g for k, g in c.groupby('event_ticker')}
def run(window, th):
    W = P[P.center.notna() & P.h_tip.between(*window)].sort_values('ts').groupby('event_ticker').first().reset_index()
    W['d'] = W.model_k - W.center; W = W[W.d.abs() >= th]
    rows = []
    for w in W.itertuples():
        g = cg[w.event_ticker]; h = g[(g.ts == w.ts) & g.ok]
        if not len(h): continue
        r = h.iloc[(h.x - w.center).abs().argmin()]
        want_over = w.d > 0                                     # want Kalshi-home margin > x
        buy_yes = (r.is_home and want_over) or ((not r.is_home) and (not want_over))
        price = r.yes_ask_close if buy_yes else 1 - r.yes_bid_close
        mprice = r.yes_bid_close + 0.01 if buy_yes else 1 - r.yes_ask_close + 0.01
        later = g[(g.ticker == r.ticker) & (g.ts > w.ts)]
        filled = bool((later.price_low <= mprice).any() if buy_yes else (later.price_high >= 1 - mprice).any()) if len(later) else False
        win = (r.result == 'yes') if buy_yes else (r.result == 'no')
        ml = last.get(r.ticker, np.nan)
        dk_ok = abs(w.close_k - w.open_k) <= 8
        rows.append(dict(season=w.season, month=w.month, price=price, win=win, clv=(ml - price) if buy_yes else ((1 - ml) - price),
                         mprice=mprice, filled=filled, dk=((w.close_k - w.open_k) * np.sign(w.d)) if dk_ok else np.nan))
    X = pd.DataFrame(rows)
    X['pnl'] = np.where(X.win, 1 - X.price - X.price.map(taker), -X.price - X.price.map(taker))
    X['mpnl'] = np.where(X.win, 1 - X.mprice - X.mprice.map(maker), -X.mprice - X.mprice.map(maker))
    return X
def rep(s, name):
    if not len(s): return
    se = s.pnl.std() / np.sqrt(len(s)); m = s[s.filled]; mse = m.mpnl.std() / np.sqrt(max(len(m), 1))
    print(f"   {name:22s} bets {len(s):4d}  TAKER win {s.win.mean():.1%} @ {s.price.mean():.2f}  P&L/contract {s.pnl.mean():+.3f} (95% CI {s.pnl.mean()-1.96*se:+.3f} to {s.pnl.mean()+1.96*se:+.3f})  "
          f"Kalshi later {s.clv.mean():+.3f}  DK open->close {s.dk.mean():+.2f} pts our way | MAKER filled {s.filled.mean():.0%} P&L {m.mpnl.mean():+.3f} (CI {m.mpnl.mean()-1.96*mse:+.3f} to {m.mpnl.mean()+1.96*mse:+.3f})")
for window in [(18, 36), (12, 18)]:
    for th in (3, 5):
        X = run(window, th)
        print(f"\nfirst Kalshi quote {window[0]}-{window[1]}h before tip, |model - Kalshi center| >= {th}:")
        rep(X[(X.season == 2026) & (X.month == '2025-11')], '2025-26 Nov')
        rep(X[(X.season == 2026) & (X.month != '2025-11')], '2025-26 Dec-Apr')
        rep(X[X.season == 2027], '2026-27 Nov')
        rep(X[~((X.season == 2026) & (X.month == '2025-11')) & (X.season == 2026)].pipe(lambda d: d), '')  if False else None
