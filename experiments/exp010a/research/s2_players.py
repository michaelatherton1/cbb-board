"""Player-season box values (2012-2019) and season-s roster rows (2014-2020) with s-1/s-2 history."""
import numpy as np, pandas as pd
OUT = '/home/claude/scratch/exp010/out/'
D = '/home/claude/wt/cbbd-data/cbbd/'
tr = pd.read_parquet(OUT + 'team_ratings.parquet')
COLS = ['athlete_id', 'team_id', 'game_id', 'minutes', 'points', 'field_goals_made', 'field_goals_attempted',
        'three_point_field_goals_made', 'free_throws_made', 'free_throws_attempted', 'offensive_rebounds',
        'defensive_rebounds', 'assists', 'steals', 'blocks', 'turnovers', 'fouls']
ps = []
for s in range(2012, 2021):
    b = pd.read_parquet(f'/home/claude/cbb-board/data/player_box_{s}.parquet', columns=COLS)
    b = b.dropna(subset=['athlete_id', 'minutes']); b = b[b.minutes > 0]
    b['athlete_id'] = b.athlete_id.astype(int); b['team_id'] = b.team_id.astype(int)
    a = b.groupby(['athlete_id', 'team_id']).agg(gp=('game_id', 'nunique'), **{c: (c, 'sum') for c in COLS[3:]}).reset_index()
    tg = b.groupby('team_id').game_id.nunique().rename('team_gp')
    a = a.join(tg, on='team_id'); a['season'] = s
    ps.append(a)
P = pd.concat(ps, ignore_index=True)
P = P.merge(tr[['season', 'team_id', 'pure_net', 'adj_t']], on=['season', 'team_id'], how='inner')   # D-I teams only
gmsc = (P.points + 0.4 * P.field_goals_made - 0.7 * P.field_goals_attempted - 0.4 * (P.free_throws_attempted - P.free_throws_made)
        + 0.7 * P.offensive_rebounds + 0.3 * P.defensive_rebounds + P.steals + 0.7 * P.assists + 0.7 * P.blocks - 0.4 * P.fouls - P.turnovers)
P['gmsc'] = gmsc
# per-100-possession box value: player possessions ~ minutes/40 * team pace
P['poss'] = P.minutes / 40 * P.adj_t
P['tm_min'] = P.groupby(['season', 'team_id']).minutes.transform('sum')
P['ms'] = 5 * P.minutes / P.tm_min           # share of a 5-man floor (team sums to 5)
P['mpg'] = P.minutes / P.team_gp
P.to_parquet(OUT + 'player_seasons.parquet')
print(P.groupby('season').size().to_dict())

# roster rows for seasons 2014-2020
ro = pd.read_parquet(D + 'rosters.parquet')
ro['aid'] = pd.to_numeric(ro.sourceId, errors='coerce'); ro['tid'] = pd.to_numeric(ro.teamSourceId, errors='coerce')
rec = pd.read_parquet(D + 'recruiting_players.parquet')
idmap = ro.dropna(subset=['aid']).drop_duplicates('id').set_index('id').aid
rec['aid'] = rec.athleteId.map(idmap)
print('recruits linked to ESPN id:', round(rec.aid.notna().mean(), 3), rec.groupby('year').aid.apply(lambda x: x.notna().mean()).round(2).to_dict())
rec = rec.dropna(subset=['aid']).sort_values('rating', ascending=False).drop_duplicates('aid')
R = []
for s in range(2013, 2021):
    r = ro[(ro.team_season == s) & ro.tid.isin(tr[tr.season == s].team_id)][['tid', 'aid', 'startSeason', 'height', 'position']].dropna(subset=['aid', 'tid'])
    r = r.drop_duplicates(['tid', 'aid']).rename(columns={'tid': 'team_id', 'aid': 'athlete_id'})
    r['athlete_id'] = r.athlete_id.astype(int); r['team_id'] = r.team_id.astype(int); r['season'] = s
    R.append(r)
R = pd.concat(R, ignore_index=True)
# recruit info: class year = season - 1
R = R.merge(rec[['aid', 'year', 'stars', 'rating', 'ranking']].rename(columns={'aid': 'athlete_id', 'year': 'rec_year'}), on='athlete_id', how='left')
R['fresh_rec'] = R.rec_year == R.season - 1
R.loc[R.rec_year.notna() & ~R.fresh_rec, ['stars', 'rating', 'ranking']] = np.nan
R.to_parquet(OUT + 'roster_rows.parquet')
print(R.groupby('season').agg(n=('athlete_id', 'size'), teams=('team_id', 'nunique'), fr=('fresh_rec', 'sum')))
