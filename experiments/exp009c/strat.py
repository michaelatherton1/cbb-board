import pandas as pd, numpy as np
P = pd.read_parquet('panel_pre.parquet')
c = pd.read_parquet('candles_matched.parquet').merge(pd.read_parquet('espn_tip.parquet'), on='event_ticker')
c['h_tip'] = (c.tip - c.ts).dt.total_seconds() / 3600; c = c[c.h_tip > 0]
c['mid'] = (c.yes_bid_close + c.yes_ask_close) / 2
taker = lambda p: np.ceil(0.07 * p * (1 - p) * 100) / 100
maker = lambda p: np.ceil(0.0175 * p * (1 - p) * 100) / 100
last = c.sort_values('ts').groupby('ticker').last()[['mid']].rename(columns={'mid': 'mid_last'})
def run(window, th, label):
    W = P[P.center.notna() & P.h_tip.between(*window)].sort_values('ts').groupby('event_ticker').first().reset_index()
    W['d'] = W.model_t - W.center
    W = W[W.d.abs() >= th]
    rows = []
    for w in W.itertuples():
        g = c[(c.event_ticker == w.event_ticker) & (c.ts == w.ts)].copy()
        g = g[(g.yes_bid_close > 0.02) & (g.yes_ask_close < 0.98)]
        if not len(g): continue
        r = g.iloc[(g.floor_strike - w.center).abs().argmin()]            # rung nearest Kalshi's own center
        over = w.d > 0
        price = r.yes_ask_close if over else 1 - r.yes_bid_close            # taker: buy YES at ask / NO at 1-bid
        mprice = r.yes_bid_close + 0.01 if over else 1 - r.yes_ask_close + 0.01  # maker: improve the bid by 1c
        win = (r.result == 'yes') if over else (r.result == 'no')
        ml = last.mid_last.get(r.ticker, np.nan); clv = (ml - price) if over else ((1 - ml) - price)
        # maker fill proxy: a later pre-tip candle traded at or through our resting price
        later = c[(c.ticker == r.ticker) & (c.ts > w.ts)]
        filled = ((later.price_low <= mprice).any() if over else (later.price_high >= 1 - mprice).any()) if len(later) else False
        rows.append(dict(ev=w.event_ticker, h=w.h_tip, d=w.d, price=price, fee=taker(price), win=win, clv=clv, vol=r.volume,
                         mprice=mprice, mfee=maker(mprice), mfilled=filled, dk_move=(w.total_close - w.total_open) * np.sign(w.d)))
    X = pd.DataFrame(rows)
    if not len(X): print(label, 'no bets'); return
    pnl = np.where(X.win, 1 - X.price - X.fee, -X.price - X.fee); cost = (X.price + X.fee)
    m = X[X.mfilled]; mpnl = np.where(m.win, 1 - m.mprice - m.mfee, -m.mprice - m.mfee)
    se = pnl.std() / np.sqrt(len(pnl))
    print(f"{label}: bets {len(X)} (median {X.h.median():.0f}h before tip, contracts traded in that rung-hour median {X.vol.median():.0f})")
    print(f"   TAKER  win {X.win.mean():.1%} at avg price {X.price.mean():.2f}+fee {X.fee.mean():.2f}  P&L/contract {pnl.mean():+.3f} (95% CI {pnl.mean()-1.96*se:+.3f} to {pnl.mean()+1.96*se:+.3f}), ROI {pnl.sum()/cost.sum():+.1%}")
    print(f"          Kalshi price later moved {X.clv.mean():+.3f} toward us (toward {(X.clv > 0).mean():.0%}); DK open->close moved {X.dk_move.mean():+.2f} pts our way")
    if len(m): print(f"   MAKER (bid+1c, filled {X.mfilled.mean():.0%})  win {m.win.mean():.1%} at {m.mprice.mean():.2f}+fee  P&L/contract {mpnl.mean():+.3f}  ROI {mpnl.sum()/(m.mprice + m.mfee).sum():+.1%}")
for win_ in [(18, 30), (12, 18), (6, 12)]:
    for th in (3, 5):
        run(win_, th, f"first quote {win_[0]}-{win_[1]}h before tip, |model - Kalshi center| >= {th}")
