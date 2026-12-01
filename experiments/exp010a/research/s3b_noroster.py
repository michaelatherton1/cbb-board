"""Leak-free projection: no season-s roster. Candidates = last season's non-senior, undrafted players + committed recruits."""
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
OUT = '/home/claude/scratch/exp010/out/'; D = '/home/claude/wt/cbbd-data/cbbd/'
FIT = list(range(2014, 2018)); M0 = 250.0
P = pd.read_parquet(OUT + 'player_seasons.parquet')
tr = pd.read_parquet(OUT + 'team_ratings.parquet')
# same player value as s3
P['raw'] = 100 * P.gmsc / P.poss
bench = np.average(P.raw[P.minutes < 200], weights=P.minutes[P.minutes < 200])
P['raw_sh'] = (P.minutes * P.raw + M0 * bench) / (P.minutes + M0)
wm = lambda col: P.groupby(['season', 'team_id']).apply(lambda g: np.average(g[col], weights=g.minutes), include_groups=False).reindex(pd.MultiIndex.from_arrays([P.season, P.team_id])).to_numpy()
P['w_raw'], P['w_raw_sh'] = wm('raw'), wm('raw_sh')
T = P.drop_duplicates(['season', 'team_id']); tf = T[T.season.isin(range(2013, 2017))]
k = np.polyfit(tf.w_raw, tf.pure_net, 1)[0]
P['v'] = P.pure_net + k * (P.raw_sh - P.w_raw_sh)
# seasons played (any D-I minutes) through each season, using box 2010+
seen = [pd.read_parquet(f'/home/claude/cbb-board/data/player_box_{s}.parquet', columns=['athlete_id', 'minutes']).dropna().query('minutes > 0').athlete_id.astype(int).drop_duplicates().to_frame().assign(season=s) for s in range(2010, 2021)]
seen = pd.concat(seen)
# draft picks: draft year y removes the player before season y+1
ro = pd.read_parquet(D + 'rosters.parquet'); idmap = ro.assign(aid=pd.to_numeric(ro.sourceId, errors='coerce')).dropna(subset=['aid']).drop_duplicates('id').set_index('id').aid
dr = pd.read_parquet(D + 'draft_picks.parquet'); dr['aid'] = dr.athleteId.map(idmap)
drafted = set(zip(dr.year + 1, dr.aid.dropna().astype(int)))
print('draft picks linked', dr.aid.notna().mean().round(3))
teams = pd.read_parquet(D + 'teams.parquet'); cb2espn = dict(zip(teams.id, pd.to_numeric(teams.sourceId, errors='coerce')))
rec = pd.read_parquet(D + 'recruiting_players.parquet'); rec['aid'] = rec.athleteId.map(idmap); rec['team_id'] = rec.committedTo_id.map(cb2espn)
rows = []
for s in range(2014, 2021):
    prev = P[P.season == s - 1].sort_values('minutes').drop_duplicates('athlete_id', keep='last')
    nseas = seen[seen.season <= s - 1].groupby('athlete_id').size()
    c = prev[['athlete_id', 'team_id', 'minutes', 'gp', 'v', 'ms', 'mpg']].rename(columns={'minutes': 'h_min', 'gp': 'h_gp', 'v': 'h_v', 'ms': 'h_ms', 'mpg': 'h_mpg'})
    c['nseas'] = c.athlete_id.map(nseas).fillna(1)
    c = c[(c.nseas < 4) & ~pd.Series([(s, a) in drafted for a in c.athlete_id], index=c.index)]
    c['cat'] = 'ret'
    r = rec[(rec.year == s - 1) & rec.team_id.isin(tr[tr.season == s].team_id)][['aid', 'team_id', 'rating', 'stars']].rename(columns={'aid': 'athlete_id'})
    r['cat'] = 'fr'; r['nseas'] = 0
    x = pd.concat([c, r], ignore_index=True); x['season'] = s
    rows.append(x)
R = pd.concat(rows, ignore_index=True)
R['team_id'] = R.team_id.astype(int)
cur = P[['season', 'athlete_id', 'team_id', 'ms', 'v', 'minutes']].rename(columns={'ms': 'a_ms', 'v': 'a_v', 'minutes': 'a_min'})
R = R.merge(cur, on=['season', 'athlete_id', 'team_id'], how='left'); R['a_ms'] = R.a_ms.fillna(0)
R['tm_hist_ms'] = R.groupby(['season', 'team_id']).h_ms.transform(lambda z: z.fillna(0).sum())
R['tm_n_fr'] = R.groupby(['season', 'team_id']).rating.transform(lambda z: z.notna().sum())
R['catc'] = (R.cat == 'fr').astype(int)
X = ['catc', 'h_min', 'h_gp', 'h_v', 'h_ms', 'h_mpg', 'nseas', 'rating', 'tm_hist_ms', 'tm_n_fr']
gbm = lambda: HistGradientBoostingRegressor(max_iter=200, learning_rate=0.05, max_leaf_nodes=15, random_state=0)
R['m_hat'] = np.nan
for s in range(2014, 2021):
    trn = [t for t in FIT if t != s] if s in FIT else FIT
    f = gbm().fit(R.loc[R.season.isin(trn), X], R.loc[R.season.isin(trn), 'a_ms'])
    R.loc[R.season == s, 'm_hat'] = f.predict(R.loc[R.season == s, X]).clip(0, None)
fit = R[R.season.isin(FIT) & R.a_v.notna()]
ret = fit[fit.cat == 'ret']
dev = ret.groupby(ret.nseas.clip(1, 3)).apply(lambda g: np.average(g.a_v - g.h_v, weights=g.h_min), include_groups=False).to_dict()
fr = fit[fit.cat == 'fr']; b_fr = np.polyfit(fr.rating, fr.a_v, 1, w=np.sqrt(fr.a_min))
# unknown newcomers: season-s players not among candidates
known = set(zip(R.season, R.athlete_id, R.team_id))
Pn = P[P.season.isin(FIT)]; Pn = Pn[[(a, b, c) not in known for a, b, c in zip(Pn.season, Pn.athlete_id, Pn.team_id)]]
v_new = np.average(Pn.v, weights=Pn.minutes)
print('dev', {int(a): round(b, 2) for a, b in dev.items()}, 'fresh', np.round(b_fr, 2), 'v_new', round(v_new, 2), 'unknown share of floor', round(Pn.ms.sum() / P[P.season.isin(FIT)].ms.sum(), 3))
R['v_hat'] = np.where(R.cat == 'fr', np.polyval(b_fr, R.rating.fillna(0.8)), R.h_v + R.nseas.clip(1, 3).map(dev))
R['contrib'] = R.m_hat / 5 * R.v_hat
g = R.groupby(['season', 'team_id']).agg(c=('contrib', 'sum'), m=('m_hat', 'sum')).reset_index()
# teams with no candidates at all get pure newcomers
allt = tr[tr.season.between(2014, 2020)][['season', 'team_id']]
g = allt.merge(g, on=['season', 'team_id'], how='left').fillna(0)
g['m'] = g.m.clip(0, 5)
g['proj'] = g.c + (5 - g.m) / 5 * v_new
g['proj'] = g.proj - g.groupby('season').proj.transform('mean')
print('minutes corr 2018-20', round(np.corrcoef(R.m_hat[R.season >= 2018], R.a_ms[R.season >= 2018])[0, 1], 3))
g[['season', 'team_id', 'proj']].to_parquet(OUT + 'team_proj_noroster.parquet')
