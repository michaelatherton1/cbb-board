import subprocess, io, pandas as pd
R = '/home/claude/cbb-board'
log = subprocess.check_output(['git', '-C', R, 'log', '--format=%h %cI', 'origin/main', '--', 'data/out/board_*.csv']).decode().split('\n')
rows = []
for line in filter(None, log):
    h, t = line.split(); t = pd.Timestamp(t).tz_convert('UTC'); d = t.tz_convert('America/New_York').date()
    for dd in {d, (t - pd.Timedelta(hours=1)).tz_convert('America/New_York').date()}:
        try:
            b = pd.read_csv(io.BytesIO(subprocess.check_output(['git', '-C', R, 'show', f'{h}:data/out/board_{dd}.csv'], stderr=subprocess.DEVNULL)))
        except subprocess.CalledProcessError:
            continue
        b = b[b.venue.str.contains('Kalshi', case=False)]
        for r in b.itertuples():
            rows.append(dict(t=t, game_id=int(r.game_id), date=r.date, tipoff=r.tipoff, market=r.market, side=r.side, line=r.line,
                             ask=r.ask, bid=getattr(r, 'bid', None), size=getattr(r, 'ask_size', None), fee=r.fee))
K = pd.DataFrame(rows).drop_duplicates(['t', 'game_id', 'market', 'side', 'line'])
K.to_parquet('ksnaps.parquet')
K['tip'] = pd.to_datetime(K.tipoff, utc=True); K = K[K.t < K.tip]; K['hrs'] = (K.tip - K.t).dt.total_seconds() / 3600
print("Kalshi rows on the dashboard:", K.shape, "games", K.game_id.nunique(), "markets", K.market.value_counts().to_dict())
f = K.groupby(['game_id', 'market']).hrs.max().unstack()
print("first time the dashboard saw each game's Kalshi market, hours before tip (median / 10th-90th pct):")
for m in f.columns:
    print(f"  {m:7s} games {f[m].notna().sum():4d}  median {f[m].median():.1f} h  ({f[m].quantile(.1):.1f}-{f[m].quantile(.9):.1f})")
