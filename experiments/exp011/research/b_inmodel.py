"""Design (b): in-model. The ridge fits targets with shooting luck removed (relative to an expected 3P% / FT% built from
shrunk to-date percentages of the offense, plus a smaller defense term for 3P%). Seasons <= 2020 only."""
import sys, time
sys.path.insert(0, '/home/claude/wt/main-merge/cbb')
import numpy as np, pandas as pd
import model
from model import SeasonModel, walk_forward
from backtest import load_params

KW = dict(w=1.0, k3=539.0, k3d=1089.0, kft=244.0, w_ft=1.0, w3=1.0)


class LuckSM(SeasonModel):
    def __init__(self, games, teams, prior, p):
        super().__init__(games, teams, prior, p)
        g = self.g
        self.off = np.r_[self.hi, self.ai]
        self.dfn = np.r_[self.ai, self.hi]
        sh = {k: np.r_[g[f'home_{k}'].to_numpy(float), g[f'away_{k}'].to_numpy(float)] for k in ('tpm', 'tpa', 'ftm', 'fta')}
        ok = np.isfinite(sh['tpm']) & np.isfinite(sh['tpa']) & np.isfinite(sh['ftm']) & np.isfinite(sh['fta'])
        self.sh = {k: np.where(ok, v, 0.0) for k, v in sh.items()}
        self.ok = ok
        self.poss_row = np.r_[g.poss.to_numpy(), g.poss.to_numpy()]
        self.y0 = self.y.copy()

    def luck(self, cut):
        kw, n, sh = KW, self.n, self.sh
        sel = (self.row_day < cut) & self.ok
        if not sel.any():
            return np.zeros_like(self.y0)
        o, d = self.off[sel], self.dfn[sel]
        bc = lambda idx, v: np.bincount(idx, v[sel], minlength=n)
        lg3 = sh['tpm'][sel].sum() / max(sh['tpa'][sel].sum(), 1)
        lgft = sh['ftm'][sel].sum() / max(sh['fta'][sel].sum(), 1)
        A3o, M3o = bc(o, sh['tpa']), bc(o, sh['tpm'])
        A3d, M3d = bc(d, sh['tpa']), bc(d, sh['tpm'])
        Afo, Mfo = bc(o, sh['fta']), bc(o, sh['ftm'])
        dev = lambda M, A: np.where(A > 0, M / np.maximum(A, 1) , 0.0)
        e3o = A3o / (A3o + kw['k3']) * np.where(A3o > 0, dev(M3o, A3o) - lg3, 0.0)     # shrunk offense 3P% skill
        e3d = A3d / (A3d + kw['k3d']) * np.where(A3d > 0, dev(M3d, A3d) - lg3, 0.0)    # shrunk defense 3P% allowed
        efo = Afo / (Afo + kw['kft']) * np.where(Afo > 0, dev(Mfo, Afo) - lgft, 0.0)    # shrunk offense FT% skill (defense: none)
        p3e = lg3 + e3o[self.off] + e3d[self.dfn]
        pfe = lgft + efo[self.off]
        lk = kw['w3'] * 3 * (sh['tpm'] - sh['tpa'] * p3e) + kw['w_ft'] * (sh['ftm'] - sh['fta'] * pfe)
        return np.where(self.ok, lk, 0.0)

    def solve(self, date, override=None):
        cut = (pd.Timestamp(date) - self.d0).days
        self.y = self.y0 - KW['w'] * 100 * self.luck(cut) / self.poss_row
        try:
            return super().solve(date, override)
        finally:
            self.y = self.y0


def games_with_box():
    games = pd.read_parquet('/home/claude/wt/main-merge/data/games.parquet')
    games = games[games.season <= 2020].copy()          # slice BEFORE any prediction
    T = pd.read_parquet('/home/claude/scratch/exp011/out/box.parquet')[['game_id', 'team', 'tpm', 'tpa', 'ftm', 'fta']]
    for side in ('home', 'away'):
        games = games.merge(T.rename(columns={'team': f'{side}_id', **{k: f'{side}_{k}' for k in ('tpm', 'tpa', 'ftm', 'fta')}}),
                            on=['game_id', f'{side}_id'], how='left')
    return games


if __name__ == '__main__':
    label = sys.argv[1]
    for a in sys.argv[2:]:
        k, v = a.split('='); KW[k] = float(v)
    model.SeasonModel = LuckSM
    games = games_with_box()
    p = load_params('/home/claude/wt/main-merge/data/best_params.json')
    t0 = time.time()
    pred, _ = walk_forward(games, list(range(2012, 2021)), p)
    pred['day'] = (pred.date - pred.groupby('season').date.transform('min')).dt.days
    pred.drop(columns=[c for c in pred if c.startswith(('home_t', 'home_f', 'away_t', 'away_f'))]).to_parquet(f'/home/claude/scratch/exp011/out/raw_{label}.parquet')
    print(label, KW, len(pred), pred.season.max(), round(time.time() - t0), 's')
