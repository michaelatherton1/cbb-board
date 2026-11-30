"""Luck-to-date features: for every D-I game, each team's shooting luck from games strictly before that date."""
import numpy as np, pandas as pd

SUMS = ['tpm', 'tpa', 'ftm', 'fta', 'o_tpm', 'o_tpa', 'o_ftm', 'o_fta']


def team_to_date(T):
    """T: box rows (season, game_id, date, team, ...). Returns (season, team, date) -> sums over games strictly before date,
    plus league 3P% / FT% from all D-I team-games strictly before date (same season)."""
    T = T.assign(n=1.0)
    td = T.groupby(['season', 'team', 'date'])[SUMS + ['n']].sum().sort_index()
    cum = td.groupby(level=[0, 1]).cumsum() - td           # strictly before this date
    lgd = T.groupby(['season', 'date'])[['tpm', 'tpa', 'ftm', 'fta']].sum().sort_index()
    lgc = lgd.groupby(level=0).cumsum() - lgd
    lg = pd.DataFrame({'lg3': lgc.tpm / lgc.tpa, 'lgft': lgc.ftm / lgc.fta})
    lg = lg.groupby(level=0).bfill().fillna({'lg3': 0.34, 'lgft': 0.70})   # opening day: no history (sums are 0 anyway)
    cum = cum.reset_index().merge(lg.reset_index(), on=['season', 'date'])
    c = cum
    c['O3'] = 3 * (c.tpm - c.tpa * c.lg3)
    c['D3'] = 3 * (c.o_tpm - c.o_tpa * c.lg3)
    c['OFT'] = c.ftm - c.fta * c.lgft
    c['DFT'] = c.o_ftm - c.o_fta * c.lgft
    return c


def game_features(games, T):
    """games: frame with game_id, season, date, home_id, away_id. Adds h_* and a_* luck-to-date columns (0 if no history)."""
    c = team_to_date(T)
    keep = ['season', 'team', 'date', 'n', 'tpa', 'fta', 'o_tpa', 'o_fta', 'O3', 'D3', 'OFT', 'DFT']
    c = c[keep]
    out = games.copy()
    for side in ('home', 'away'):
        pre = side[0] + '_'
        x = c.rename(columns={k: pre + k for k in keep[3:]}).rename(columns={'team': f'{side}_id'})
        out = out.merge(x, on=['season', f'{side}_id', 'date'], how='left')
    return out
