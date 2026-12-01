import sys, glob, re, pandas as pd, numpy as np
sys.path.insert(0, '/home/claude/wt/main-merge/cbb')
from venues import split_matchup
from names import match_games, team_aliases
K = '/home/claude/wt/kdata/kalshi_spread/'
ev = pd.read_parquet(K + 'meta/events.parquet'); mk = pd.read_parquet(K + 'meta/markets.parquet')
tt = ev.title.str.replace(': Spread', '', regex=False).apply(split_matchup); ev['team1'] = tt.str[0]; ev['team2'] = tt.str[1]
codes = ev.sub_title.str.extract(r'^(\S+) (?:at|vs) (\S+)'); ev['away_code'] = codes[0]; ev['home_code'] = codes[1]
ev['date'] = pd.to_datetime(ev.event_ticker.str.extract(r'-(\d{2}[A-Z]{3}\d{2})')[0], format='%y%b%d').dt.date
mk['code'] = mk.ticker.str.split('-').str[-1].str.replace(r'\d+$', '', regex=True)
mk = mk.merge(ev[['event_ticker', 'away_code', 'home_code']], on='event_ticker')
mk['is_home'] = mk.code == mk.home_code; mk = mk[mk.is_home | (mk.code == mk.away_code)]
mk['x'] = np.where(mk.is_home, mk.floor_strike, -mk.floor_strike)          # rung expresses P(home margin > x) (home) or its complement (away)
out = []
for season, src in [(2026, 'b'), (2027, 'r')]:
    if src == 'b':
        G = pd.read_parquet('/home/claude/wt/exp-011/data/backtest_exp011.parquet'); G = G[(G.season == 2026) & G.d1].copy(); G['date'] = pd.to_datetime(G.date)
    else:
        G = pd.read_csv('/home/claude/wt/main-merge/data/out/results_games.csv'); G = G[G.d1 & G.margin.notna()].copy(); G['date'] = pd.to_datetime(G.date_s)
    sched = pd.read_parquet(f'/home/claude/cbb-board/data/sched_{season}.parquet')
    e = ev[(pd.to_datetime(ev.date) >= G.date.min() - pd.Timedelta(days=2)) & (pd.to_datetime(ev.date) <= G.date.max() + pd.Timedelta(days=2))]
    m = match_games(e.rename(columns={'event_ticker': 'event_key'})[['event_key', 'date', 'team1', 'team2']], G[['game_id', 'home_id', 'away_id', 'date']], team_aliases(sched))
    e = e.assign(game_id=e.event_ticker.map(lambda k: m.get(k, (None,))[0]), flip=e.event_ticker.map(lambda k: m.get(k, (None, None))[1] if k in m else None)).dropna(subset=['game_id'])
    s = sched.copy(); s['tip'] = pd.to_datetime(s['date'], utc=True, errors='coerce')
    e = e.assign(game_id=e.game_id.astype(int)).merge(G[['game_id', 'pred_margin', 'margin', 'spread_open', 'spread_close']], on='game_id').merge(s[['game_id', 'tip']].drop_duplicates('game_id'), on='game_id')
    e['season'] = season; out.append(e)
    print(season, "events", len(e), "matched of", (pd.to_datetime(ev.date).dt.year.isin([season - 1, season])).sum())
E = pd.concat(out); E.to_parquet('events.parquet')
print("flip values:", E.flip.value_counts(dropna=False).to_dict())
c = pd.concat([pd.read_parquet(f) for f in glob.glob(K + '*/shard_*/candles_1h_*.parquet')], ignore_index=True)
c = c.merge(mk[['ticker', 'event_ticker', 'x', 'is_home', 'result']], on=['ticker', 'event_ticker']).merge(E[['event_ticker', 'tip', 'season', 'flip']], on='event_ticker')
c['ts'] = pd.to_datetime(c.end_period_ts, unit='s', utc=True); c['h_tip'] = (c.tip - c.ts).dt.total_seconds() / 3600
c = c[c.h_tip > 0]; c.to_parquet('candles.parquet')
print("pre-tip hourly spread candles:", len(c), "events:", c.event_ticker.nunique())
