"""Walk-forward with the player-projection prior center (override), seasons <= 2020 only."""
import sys, json
sys.path.insert(0, '/home/claude/cbb-board/cbb')
import numpy as np, pandas as pd
from dataclasses import replace
from model import walk_forward, make_prior, season_conf
import os
from backtest import load_params, fit_calibration, apply_calibration
OUT = '/home/claude/scratch/exp010/out/'
games = pd.read_parquet('/home/claude/cbb-board/data/games.parquet')
games = games[games.season <= 2020].copy()          # slice BEFORE any prediction
d = pd.read_parquet(OUT + os.environ.get('TEAM_EVAL', 'team_eval.parquet'))

def coefs(fit_seasons, w_shrink=1.0):
    f = d[d.season.isin(fit_seasons)]
    out = {}
    for k in 'OD':
        A = np.c_[np.ones(len(f)), f['pri_' + k], f.proj * (1 if k == 'O' else -1)]
        out[k] = np.linalg.lstsq(A, f['pure_' + k], rcond=None)[0]
    return out

class ProjPrior:
    """Duck-typed roster object: replaces the O/D prior center with a + b*pri + c*proj (fixed per season)."""
    def __init__(self, w=1.0, p=None):
        self.w = w; self.cache = {}; self.p = p
        self.co = {s: coefs([t for t in range(2014, 2018) if t != s]) for s in range(2014, 2018)}
        self.co.update({s: coefs(range(2014, 2018)) for s in range(2018, 2021)})
        self.cur = {}
    def fit_for(self, s): pass
    def add_training_season(self, s, last, final): pass
    def prior_at(self, s, dt, last, teams):
        if s not in self.co or last is None:
            return None
        if s not in self.cache:
            lo = pd.Series(last.O - last.O.mean(), index=last.teams); ld = pd.Series(last.D - last.D.mean(), index=last.teams)
            g = d[d.season == s].set_index('team_id')
            gs = games[(games.season == s) & games.d1]
            mp = make_prior(last, teams, self.p, conf=season_conf(gs))      # production center from the ACTUAL last
            out = {}
            for k, base in (('O', lo), ('D', ld)):
                pri = pd.Series(mp[k], index=teams).reindex(g.index)
                a, b, c = self.co[s][k]
                new = a + b * pri + c * g.proj * (1 if k == 'O' else -1)
                out[k] = (1 - self.w) * pri + self.w * new
            self.cache[s] = out
        return self.cache[s]

def run(label, w=1.0, lam=None):
    p = load_params()
    if lam is not None:
        p = replace(p, lam_eff=lam)
    pred, _ = walk_forward(games, list(range(2012, 2021)), p, roster=ProjPrior(w, p) if w > 0 else None)
    pred = apply_calibration(pred, fit_calibration(pred))
    pred.to_parquet(OUT + f'pred_{label}.parquet')
    return pred

if __name__ == '__main__':
    label, w, lam = sys.argv[1], float(sys.argv[2]), (float(sys.argv[3]) if len(sys.argv) > 3 else None)
    print(label, {k: np.round(v, 3).tolist() for k, v in coefs(range(2014, 2018)).items()})
    run(label, w, lam)
