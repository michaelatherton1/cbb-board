import sys, glob, pandas as pd, numpy as np
sys.path.insert(0, '/home/claude/wt/main-merge/cbb')
from venues import split_matchup
from names import match_games, team_aliases
K = '/home/claude/wt/kdata/kalshi_totals/'
ev = pd.read_parquet(K + 'meta/events.parquet')
_mk = pd.read_parquet(K + 'meta/markets.parquet'); ev = ev[ev.event_ticker.isin(_mk[pd.to_datetime(_mk.open_time, utc=True) < pd.Timestamp('2026-06-01', tz='UTC')].event_ticker)]
tt = ev.title.apply(split_matchup); ev['team1'] = tt.str[0]; ev['team2'] = tt.str[1]
d0 = pd.to_datetime(ev.strike_date, utc=True, errors='coerce').fillna(pd.to_datetime(ev.event_date, errors='coerce', utc=True))
ev['date'] = d0.dt.tz_convert('America/New_York').dt.date
B = pd.read_parquet('/home/claude/wt/exp-011/data/backtest_exp011.parquet'); B = B[(B.season == 2026) & B.d1].copy()
B['date'] = pd.to_datetime(B.date)
sched = pd.read_parquet('/home/claude/cbb-board/data/sched_2026.parquet')
m = match_games(ev.rename(columns={'event_ticker': 'event_key'})[['event_key', 'date', 'team1', 'team2']], B[['game_id', 'home_id', 'away_id', 'date']], team_aliases(sched))
ev['game_id'] = ev.event_ticker.map(lambda k: m.get(k, (None,))[0])
print(f"2025-26 Kalshi total events {len(ev)}, matched {ev.game_id.notna().sum()}")
ev = ev.dropna(subset=['game_id']); ev['game_id'] = ev.game_id.astype(int)
B = B.sort_values('date'); daily = B.groupby('date').apply(lambda x: (x.total_close - x.pred_total).sum(min_count=1), include_groups=False).fillna(0)
cnt = B.groupby('date').apply(lambda x: x.total_close.notna().sum(), include_groups=False)
bias = (daily.cumsum().shift(1) / cnt.cumsum().shift(1).replace(0, np.nan)).fillna(0)
B['model_t'] = B.pred_total + B.date.map(bias)
s = sched.copy(); s['tip'] = pd.to_datetime(s['date'], utc=True, errors='coerce')
ev = ev.merge(B[['game_id', 'model_t', 'total_open', 'total_close', 'total']], on='game_id').merge(s[['game_id', 'tip']].drop_duplicates('game_id'), on='game_id')
mk = pd.read_parquet(K + 'meta/markets.parquet')[['ticker', 'event_ticker', 'floor_strike', 'result']]
c = pd.concat([pd.read_parquet(f) for f in glob.glob(K + '2025-26/shard_*/candles_1h_*.parquet')], ignore_index=True)
c = c.merge(mk, on=['ticker', 'event_ticker']).merge(ev[['event_ticker', 'tip', 'game_id']], on='event_ticker')
c['ts'] = pd.to_datetime(c.end_period_ts, unit='s', utc=True); c['h_tip'] = (c.tip - c.ts).dt.total_seconds() / 3600
c = c[c.h_tip > 0]
c.to_parquet('c26.parquet'); ev.to_parquet('ev26.parquet')
print("pre-tip hourly candles:", len(c), "events:", c.event_ticker.nunique(), "months:", sorted(c.tip.dt.strftime('%Y-%m').unique()))
