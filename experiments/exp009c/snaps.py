import subprocess, io, pandas as pd, numpy as np
from zoneinfo import ZoneInfo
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
        b = b[b.venue.str.contains('DraftKings') & b.market.isin(['spread', 'total'])]
        for r in b.itertuples():
            rows.append(dict(t=t, game_id=int(r.game_id), tipoff=r.tipoff, market=r.market, side=r.side, line=r.line, price=r.ask_american))
S = pd.DataFrame(rows).drop_duplicates(['t', 'game_id', 'market', 'side'])
S.to_parquet('snaps.parquet'); print(S.shape, S.t.min(), S.t.max(), S.game_id.nunique(), 'games')
