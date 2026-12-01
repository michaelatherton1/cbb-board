"""Baseline walk-forward on seasons <= 2020 only (production code from main-merge)."""
import sys, time
sys.path.insert(0, '/home/claude/wt/main-merge/cbb')
import pandas as pd
from model import walk_forward
from backtest import load_params
games = pd.read_parquet('/home/claude/wt/main-merge/data/games.parquet')
games = games[games.season <= 2020].copy()          # slice BEFORE any prediction
p = load_params('/home/claude/wt/main-merge/data/best_params.json')
print(p)
t0 = time.time()
pred, _ = walk_forward(games, list(range(2012, 2021)), p)
pred['day'] = (pred.date - pred.groupby('season').date.transform('min')).dt.days
pred.to_parquet('/home/claude/scratch/exp011/out/raw_base.parquet')
print(len(pred), pred.season.min(), pred.season.max(), round(time.time() - t0), 's')
