import pandas as pd, numpy as np
c = pd.read_parquet('c26.parquet'); ev = pd.read_parquet('ev26.parquet').set_index('event_ticker')
c['mid'] = (c.yes_bid_close + c.yes_ask_close) / 2
c['ok'] = (c.yes_bid_close > 0.02) & (c.yes_ask_close < 0.98) & ((c.yes_ask_close - c.yes_bid_close) <= 0.15)
def center(g):
    g = g[g.ok].sort_values('floor_strike')
    if len(g) < 2: return np.nan
    x, p = g.floor_strike.to_numpy(), g.mid.to_numpy()
    for i in range(len(x) - 1):
        if p[i] >= 0.5 >= p[i + 1] and p[i] != p[i + 1]:
            return x[i] + (p[i] - 0.5) / (p[i] - p[i + 1]) * (x[i + 1] - x[i])
    return np.nan
P = c.groupby(['event_ticker', 'ts']).apply(center, include_groups=False).rename('center').reset_index()
P = P.merge(c.groupby(['event_ticker', 'ts']).agg(h_tip=('h_tip', 'first'), vol=('volume', 'sum')).reset_index(), on=['event_ticker', 'ts'])
P = P.join(ev[['total_open', 'total_close', 'model_t', 'tip']], on='event_ticker'); P['month'] = P.tip.dt.strftime('%Y-%m')
b = pd.cut(P.h_tip, [0, 3, 6, 12, 18, 24, 36], labels=['0-3h', '3-6h', '6-12h', '12-18h', '18-24h', '24-36h'])
t = P.assign(b=b).groupby('b', observed=True).apply(lambda x: pd.Series(dict(events=x.event_ticker.nunique(), valid=x.center.notna().mean(),
    off_open=(x.center - x.total_open).abs().mean(), off_close=(x.center - x.total_close).abs().mean(),
    move_done=((x.center - x.total_open) / (x.total_close - x.total_open))[(x.total_close - x.total_open).abs() >= 2].median(),
    contracts=x.vol.sum() / x.event_ticker.nunique())), include_groups=False)
print("2025-26 Kalshi totals lifecycle vs DK open/close:"); print(t.round(2).to_string())
taker = lambda p: np.ceil(0.07 * p * (1 - p) * 100) / 100
maker = lambda p: np.ceil(0.0175 * p * (1 - p) * 100) / 100
last = c.sort_values('ts').groupby('ticker').last().mid
cg = {k: g for k, g in c.groupby('event_ticker')}
def run(window, th):
    W = P[P.center.notna() & P.h_tip.between(*window)].sort_values('ts').groupby('event_ticker').first().reset_index()
    W['d'] = W.model_t - W.center; W = W[W.d.abs() >= th]
    rows = []
    for w in W.itertuples():
        g = cg[w.event_ticker]; h = g[(g.ts == w.ts) & g.ok]
        if not len(h): continue
        r = h.iloc[(h.floor_strike - w.center).abs().argmin()]; over = w.d > 0
        price = r.yes_ask_close if over else 1 - r.yes_bid_close
        mprice = r.yes_bid_close + 0.01 if over else 1 - r.yes_ask_close + 0.01
        later = g[(g.ticker == r.ticker) & (g.ts > w.ts)]
        filled = bool((later.price_low <= mprice).any() if over else (later.price_high >= 1 - mprice).any()) if len(later) else False
        win = (r.result == 'yes') if over else (r.result == 'no')
        ml = last.get(r.ticker, np.nan)
        rows.append(dict(month=w.month, price=price, win=win, clv=(ml - price) if over else ((1 - ml) - price), mprice=mprice, filled=filled,
                         dk=(w.total_close - w.total_open) * np.sign(w.d)))
    X = pd.DataFrame(rows)
    X['pnl'] = np.where(X.win, 1 - X.price - X.price.map(taker), -X.price - X.price.map(taker))
    X['mpnl'] = np.where(X.win, 1 - X.mprice - X.mprice.map(maker), -X.mprice - X.mprice.map(maker))
    return X
for window in [(18, 36), (12, 18)]:
    for th in (3, 5):
        X = run(window, th)
        for name, s in [('Nov', X[X.month == '2025-11']), ('Dec-Apr', X[X.month != '2025-11'])]:
            if not len(s): continue
            se = s.pnl.std() / np.sqrt(len(s)); m = s[s.filled]
            print(f"first quote {window[0]}-{window[1]}h, |model-Kalshi| >= {th}, {name:7s}: bets {len(s):4d}  TAKER win {s.win.mean():.1%} "
                  f"P&L/contract {s.pnl.mean():+.3f} (95% CI {s.pnl.mean()-1.96*se:+.3f} to {s.pnl.mean()+1.96*se:+.3f})  "
                  f"Kalshi later {s.clv.mean():+.3f}  DK open->close {s.dk.mean():+.2f} pts our way | MAKER filled {s.filled.mean():.0%} P&L/contract {m.mpnl.mean():+.3f}")
