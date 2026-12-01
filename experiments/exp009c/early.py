import pandas as pd, numpy as np
c = pd.read_parquet('candles_matched.parquet'); ev = pd.read_parquet('events_matched.parquet').set_index('event_ticker')
c['mid'] = (c.yes_bid_close + c.yes_ask_close) / 2
ok = (c.yes_bid_close > 0.02) & (c.yes_ask_close < 0.98) & ((c.yes_ask_close - c.yes_bid_close) <= 0.15)
def center(g):
    g = g[ok.loc[g.index]].sort_values('floor_strike')
    if len(g) < 2: return np.nan
    x, p = g.floor_strike.to_numpy(), g.mid.to_numpy()
    for i in range(len(x) - 1):
        if p[i] >= 0.5 >= p[i + 1] and p[i] != p[i + 1]:
            return x[i] + (p[i] - 0.5) / (p[i] - p[i + 1]) * (x[i + 1] - x[i])
    return np.nan
P = c.groupby(['event_ticker', 'ts']).apply(center, include_groups=False).rename('center').reset_index()
P = P.merge(c.groupby(['event_ticker', 'ts']).agg(h_tip=('h_tip', 'first'), vol=('volume', 'sum')).reset_index(), on=['event_ticker', 'ts'])
P = P.join(ev[['total_open', 'total_close', 'model_t', 'total', 'first_open_time']], on='event_ticker')
P['h_open'] = (P.ts - pd.to_datetime(P.first_open_time, utc=True)).dt.total_seconds() / 3600
P.to_parquet('panel.parquet')
b = pd.cut(P.h_tip, [0, 1, 3, 6, 12, 18, 24, 36, 200], labels=['0-1h', '1-3h', '3-6h', '6-12h', '12-18h', '18-24h', '24-36h', '36h+'])
print("1) Kalshi's implied total over the market's life (events with a valid two-sided center):")
mv = P.total_close - P.total_open
t = P.assign(b=b).groupby('b', observed=True).apply(lambda x: pd.Series(dict(
    events=x.event_ticker.nunique(), valid_center=x.center.notna().mean(),
    contracts_traded=x.vol.sum() / x.event_ticker.nunique(),
    off_open=(x.center - x.total_open).abs().mean(), off_close=(x.center - x.total_close).abs().mean(),
    share_of_move_done=((x.center - x.total_open) / (x.total_close - x.total_open))[(x.total_close - x.total_open).abs() >= 2].median())), include_groups=False)
print(t.round(2).to_string())
