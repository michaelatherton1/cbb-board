"""Per team-game shooting rows from team_box, D-I games only, seasons <= 2020 unless asked otherwise."""
import numpy as np, pandas as pd
DATA = '/home/claude/wt/main-merge/data/'
COLS = dict(tpm='three_point_field_goals_made', tpa='three_point_field_goals_attempted',
            ftm='free_throws_made', fta='free_throws_attempted')

def load_box(games, seasons):
    """One row per (game_id, team) for D-I games in `games`: own shooting and opponent's shooting."""
    rows = []
    for s in seasons:
        t = pd.read_parquet(DATA + f'team_box_{s}.parquet', columns=['game_id', 'team_id', 'opponent_team_id'] + list(COLS.values()))
        x = pd.DataFrame({'game_id': pd.to_numeric(t.game_id, errors='coerce'), 'team': pd.to_numeric(t.team_id, errors='coerce'),
                          'opp': pd.to_numeric(t.opponent_team_id, errors='coerce')})
        for k, c in COLS.items():
            x[k] = pd.to_numeric(t[c], errors='coerce')
        rows.append(x)
    T = pd.concat(rows).dropna().drop_duplicates(['game_id', 'team'])
    g = games[games.d1 & games.season.isin(seasons)][['game_id', 'season', 'date', 'home_id', 'away_id']]
    out = []
    for side, oside in (('home', 'away'), ('away', 'home')):
        a = g.merge(T, left_on=['game_id', f'{side}_id'], right_on=['game_id', 'team'])
        a = a[a.opp == a[f'{oside}_id']]
        out.append(a)
    T = pd.concat(out)
    # attach the opponent's shooting in the same game
    o = T[['game_id', 'team', 'tpm', 'tpa', 'ftm', 'fta']].rename(columns={'team': 'opp', 'tpm': 'o_tpm', 'tpa': 'o_tpa', 'ftm': 'o_ftm', 'fta': 'o_fta'})
    T = T.merge(o, on=['game_id', 'opp'])
    return T[['season', 'game_id', 'date', 'team', 'opp', 'tpm', 'tpa', 'ftm', 'fta', 'o_tpm', 'o_tpa', 'o_ftm', 'o_fta']].sort_values(['date', 'game_id']).reset_index(drop=True)
