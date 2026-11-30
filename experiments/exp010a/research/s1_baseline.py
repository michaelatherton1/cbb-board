import sys, time, pickle
sys.path.insert(0, '/home/claude/cbb-board/cbb')
import numpy as np, pandas as pd
from dataclasses import replace
from model import walk_forward, make_prior, season_conf, season_teams, SeasonModel, Params
from backtest import load_params, fit_calibration, apply_calibration
OUT = '/home/claude/scratch/exp010/out/'
games = pd.read_parquet('/home/claude/cbb-board/data/games.parquet')
games = games[games.season <= 2020].copy()          # slice BEFORE any prediction
p = load_params()
t = time.time()
pred, finals = walk_forward(games, list(range(2012, 2021)), p, keep_final=True)
print('walk_forward', round(time.time() - t, 1), 's', len(pred))
cal = fit_calibration(pred)
pred = apply_calibration(pred, cal)
pred.to_parquet(OUT + 'base_pred.parquet')
rows = []
for s in range(2011, 2021):
    last = finals.get(s - 1, (None,))[0] if s - 1 in finals else None
    fin, sm = finals[s]
    gs = games[(games.season == s) & games.d1]
    teams = sm.teams
    fr = fin.frame().set_index('team_id')
    # pure in-season rating: weak prior centered on average
    zero = dict(mu=fin.mu, hca=fin.hca, hca_nc=fin.hca_nc, O=np.zeros(len(teams)), D=np.zeros(len(teams)), mu_t=fin.mu_t, T=np.zeros(len(teams)))
    smz = SeasonModel(gs, teams, zero, replace(p, lam_eff=1.0))
    rz = smz.solve(gs.date.max() + pd.Timedelta(days=1))
    pr = make_prior(last, teams, p, conf=season_conf(gs)) if last is not None else None
    d = pd.DataFrame({'season': s, 'team_id': teams,
                      'fin_O': fin.O - fin.O.mean(), 'fin_D': fin.D - fin.D.mean(),
                      'pure_O': rz.O - rz.O.mean(), 'pure_D': rz.D - rz.D.mean(),
                      'pure_T': rz.T - rz.T.mean(), 'fin_T': fin.T - fin.T.mean(), 'games': rz.n_games,
                      'adj_em': fr.adj_em.reindex(teams).to_numpy(), 'adj_t': fr.adj_t.reindex(teams).to_numpy()})
    if pr is not None:
        d['pri_O'], d['pri_D'] = pr['O'], pr['D']
    rows.append(d)
tr = pd.concat(rows, ignore_index=True)
tr['fin_net'] = tr.fin_O - tr.fin_D; tr['pure_net'] = tr.pure_O - tr.pure_D; tr['pri_net'] = tr.pri_O - tr.pri_D
tr.to_parquet(OUT + 'team_ratings.parquet')
print(tr.groupby('season')[['pure_net', 'pri_net']].std().round(2))
print(cal)
