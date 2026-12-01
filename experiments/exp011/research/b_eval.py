import sys
import numpy as np, pandas as pd
from ev import calibrate, report, FIT, EVAL
base, _ = calibrate(pd.read_parquet('out/raw_base.parquet'))
for lab in sys.argv[1:]:
    P, cal = calibrate(pd.read_parquet(f'out/raw_{lab}.parquet'))
    m = base[['game_id', 'season', 'date', 'day', 'margin', 'total', 'pred_margin', 'pred_total']].merge(
        P[['game_id', 'pred_margin', 'pred_total']].rename(columns={'pred_margin': 'pm1', 'pred_total': 'pt1'}), on='game_id')
    f = m[m.season.isin(FIT)]
    print(f'\n{lab}: cal bm={np.round(cal["bm"],3)} bt={np.round(cal["bt"],3)} | FIT 2012-16 margin MAE {np.abs(f.margin-f.pred_margin).mean():.4f} -> {np.abs(f.margin-f.pm1).mean():.4f}, total {np.abs(f.total-f.pred_total).mean():.4f} -> {np.abs(f.total-f.pt1).mean():.4f}')
    d = m[m.season.isin(EVAL)]
    report(d, d.pm1, d.pt1, f'(b) in-model {lab}')
