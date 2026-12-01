import sys, glob, pandas as pd, numpy as np
sys.path.insert(0, '/home/claude/wt/main-merge/cbb')
from venues import split_matchup
from names import match_games, team_aliases
K = '/home/claude/wt/kdata/kalshi_totals/'
ev = pd.read_parquet(K + 'meta/events.parquet'); ev = ev[ev.season.astype(str).str.contains('2026-27|2027')] if ev.season.dtype == object else ev[ev.season == 2027]
if not len(ev):
    ev = pd.read_parquet(K + 'meta/events.parquet'); ev = ev[pd.to_datetime(ev.start_utc_venues, utc=True, errors='coerce') >= '2026-10-01']
ev['start'] = pd.to_datetime(ev.start_utc_venues, utc=True, errors='coerce')
tt = ev.title.apply(split_matchup); ev['team1'] = tt.str[0]; ev['team2'] = tt.str[1]
ev['date'] = ev.start.dt.tz_convert('America/New_York').dt.date
R = pd.read_csv('/home/claude/wt/main-merge/data/out/results_games.csv'); R = R[R.d1 & R.margin.notna()].copy()
R['date'] = pd.to_datetime(R.date_s)
sched = pd.read_parquet('/home/claude/cbb-board/data/sched_2027.parquet')
m = match_games(ev.rename(columns={'event_ticker': 'event_key'})[['event_key', 'date', 'team1', 'team2']], R[['game_id', 'home_id', 'away_id', 'date']], team_aliases(sched))
ev['game_id'] = ev.event_ticker.map(lambda k: m.get(k, (None,))[0])
print(f"Kalshi total events {len(ev)}, matched to completed D-I games {ev.game_id.notna().sum()}")
ev = ev.dropna(subset=['game_id']); ev['game_id'] = ev.game_id.astype(int)
# leak-free to-date totals bias (by date) for the model
R = R.sort_values('date'); daily = R.groupby('date').apply(lambda x: (x.total_close - x.pred_total).sum(), include_groups=False)
cnt = R.groupby('date').apply(lambda x: x.total_close.notna().sum(), include_groups=False)
bias = (daily.cumsum().shift(1) / cnt.cumsum().shift(1)).fillna(0)
R['model_t'] = R.pred_total + R.date.map(bias)
ev = ev.merge(R[['game_id', 'model_t', 'pred_total', 'total_open', 'total_close', 'total']], on='game_id')
mk = pd.read_parquet(K + 'meta/markets.parquet')[['ticker', 'event_ticker', 'floor_strike', 'open_time', 'result']]
c = pd.concat([pd.read_parquet(f) for f in glob.glob(K + '2026-27/shard_*/candles_1h_*.parquet')], ignore_index=True)
c = c.merge(mk, on=['ticker', 'event_ticker']).merge(ev[['event_ticker', 'start', 'game_id']], on='event_ticker')
c['ts'] = pd.to_datetime(c.end_period_ts, unit='s', utc=True); c = c[c.ts <= c.start]
c['h_tip'] = (c.start - c.ts).dt.total_seconds() / 3600
c.to_parquet('candles_matched.parquet'); ev.to_parquet('events_matched.parquet')
print("candles matched:", len(c), "events with candles:", c.event_ticker.nunique())
