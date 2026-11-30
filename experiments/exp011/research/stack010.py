"""EXP-010a proxy (research ProjPrior, sub-models fit 2014-2017, lam_eff 8) with / without in-model luck adjustment. <= 2020 only."""
import sys, time
sys.path.insert(0, '/home/claude/wt/main-merge/cbb')
import model, backtest                      # production code cached first
from dataclasses import replace
import numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/scratch/exp010')
import s5_mae                               # research ProjPrior (reads games <= 2020 and team_eval.parquet)
sys.path.remove('/home/claude/cbb-board/cbb')
import b_inmodel
assert model.walk_forward is s5_mae.walk_forward and model.make_prior is s5_mae.make_prior
label, w = sys.argv[1], float(sys.argv[2])
b_inmodel.KW['w'] = w
model.SeasonModel = b_inmodel.LuckSM
games = b_inmodel.games_with_box()
assert games.season.max() <= 2020
p = replace(backtest.load_params('/home/claude/wt/main-merge/data/best_params.json'), lam_eff=8)
t0 = time.time()
pred, _ = model.walk_forward(games, list(range(2012, 2021)), p, roster=s5_mae.ProjPrior(1.0, p))
pred['day'] = (pred.date - pred.groupby('season').date.transform('min')).dt.days
pred.drop(columns=[c for c in pred if c.startswith(('home_t', 'home_f', 'away_t', 'away_f'))]).to_parquet(f'out/raw_{label}.parquet')
print(label, w, len(pred), round(time.time() - t0), 's')
