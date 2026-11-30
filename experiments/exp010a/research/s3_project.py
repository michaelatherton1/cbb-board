import numpy as np, pandas as pd, sys
from sklearn.ensemble import HistGradientBoostingRegressor
OUT = '/home/claude/scratch/exp010/out/'
M0 = float(sys.argv[1]) if len(sys.argv) > 1 else 250.0
FIT = list(range(2014, 2018))                 # sub-model fit seasons (targets); s-1 history from 2013-2016
P = pd.read_parquet(OUT + 'player_seasons.parquet')
R = pd.read_parquet(OUT + 'roster_rows.parquet')
tr = pd.read_parquet(OUT + 'team_ratings.parquet')

# ---- 1. player value (pts/100 net, team-strength adjusted) ----
P['raw'] = 100 * P.gmsc / P.poss
bench = np.average(P.raw[P.minutes < 200], weights=P.minutes[P.minutes < 200])
P['raw_sh'] = (P.minutes * P.raw + M0 * bench) / (P.minutes + M0)
P['w_raw'] = P.groupby(['season', 'team_id']).apply(lambda g: np.average(g.raw, weights=g.minutes), include_groups=False).reindex(pd.MultiIndex.from_arrays([P.season, P.team_id])).to_numpy()
P['w_raw_sh'] = P.groupby(['season', 'team_id']).apply(lambda g: np.average(g.raw_sh, weights=g.minutes), include_groups=False).reindex(pd.MultiIndex.from_arrays([P.season, P.team_id])).to_numpy()
T = P.drop_duplicates(['season', 'team_id'])
tf = T[T.season.isin(range(2013, 2017))]
k = np.polyfit(tf.w_raw, tf.pure_net, 1)[0]
print(f'k (team net per unit of minutes-weighted GmSc/100) = {k:.3f}; team-level corr {np.corrcoef(tf.w_raw, tf.pure_net)[0,1]:.3f}')
P['v'] = P.pure_net + k * (P.raw_sh - P.w_raw_sh)

# ---- 2. history for each roster row ----
H = P.sort_values('minutes').groupby(['season', 'athlete_id']).agg(
    team=('team_id', 'last'), min=('minutes', 'sum'), gp=('gp', 'sum'), v=('v', 'last'), ms=('ms', 'last'),
    mpg=('mpg', 'last'), tnet=('pure_net', 'last')).reset_index()
H1 = H.assign(season=H.season + 1).add_prefix('p1_').rename(columns={'p1_season': 'season', 'p1_athlete_id': 'athlete_id'})
H2 = H.assign(season=H.season + 2).add_prefix('p2_').rename(columns={'p2_season': 'season', 'p2_athlete_id': 'athlete_id'})
R = R[R.season >= 2014].merge(H1, on=['season', 'athlete_id'], how='left').merge(H2, on=['season', 'athlete_id'], how='left')
has1 = R.p1_min.fillna(0) >= 40
has2 = (~has1) & (R.p2_min.fillna(0) >= 40)
R['cat'] = np.select([has1 & (R.p1_team == R.team_id), has1, has2, R.fresh_rec], ['ret', 'trn', 'sat', 'fr'], 'oth')
for c in ['team', 'min', 'gp', 'v', 'ms', 'mpg', 'tnet']:
    R['h_' + c] = np.where(has1, R['p1_' + c], np.where(has2, R['p2_' + c], np.nan))
R['h_same'] = (R.h_team == R.team_id).astype(float)
R['exp'] = (R.season - R.startSeason).clip(0, 6)
# actual season-s outcome (target for sub-models)
cur = P[['season', 'athlete_id', 'team_id', 'ms', 'v', 'minutes']].rename(columns={'ms': 'a_ms', 'v': 'a_v', 'minutes': 'a_min'})
R = R.merge(cur, on=['season', 'athlete_id', 'team_id'], how='left')
R['a_ms'] = R.a_ms.fillna(0.0)
print(R.groupby('cat').agg(n=('athlete_id', 'size'), mean_ms=('a_ms', 'mean'), share_played=('a_min', lambda x: x.notna().mean())).round(3))
print('share of season-s floor time by category (2014-2020):', (R.groupby('cat').a_ms.sum() / R.a_ms.sum()).round(3).to_dict())

# ---- 3. expected-minutes model (GBM), season-out within 2014-2020 for eval, FIT-only for 2018-20 ----
R['catc'] = R.cat.map({'ret': 0, 'trn': 1, 'sat': 2, 'fr': 3, 'oth': 4})
X = ['catc', 'h_min', 'h_gp', 'h_v', 'h_ms', 'h_mpg', 'h_same', 'exp', 'rating', 'height']
# roster depth competition: team's sum of prior ms among history players
R['tm_hist_ms'] = R.groupby(['season', 'team_id']).h_ms.transform(lambda x: x.fillna(0).sum())
X += ['tm_hist_ms']
R['m_hat'] = np.nan
def gbm(): return HistGradientBoostingRegressor(max_iter=200, learning_rate=0.05, max_leaf_nodes=15, categorical_features=[0], random_state=0)
for s in range(2014, 2021):
    trn_s = [t for t in FIT if t != s] if s in FIT else FIT
    f = gbm().fit(R.loc[R.season.isin(trn_s), X], R.loc[R.season.isin(trn_s), 'a_ms'])
    R.loc[R.season == s, 'm_hat'] = f.predict(R.loc[R.season == s, X]).clip(0, None)
R['m_hat'] = 5 * R.m_hat / R.groupby(['season', 'team_id']).m_hat.transform('sum')
print('minutes model corr (2018-20):', round(np.corrcoef(R.m_hat[R.season >= 2018], R.a_ms[R.season >= 2018])[0, 1], 3))

# ---- 4. value assignment (fit on FIT seasons, minutes-weighted, actual season-s value as target) ----
fit = R[R.season.isin(FIT) & R.a_v.notna()]
dev = {}
for c in ['ret', 'trn', 'sat']:
    d = fit[fit.cat == c]
    dev[c] = d.groupby(d.exp.clip(1, 4)).apply(lambda g: np.average(g.a_v - g.h_v, weights=g.h_min), include_groups=False).to_dict()
print('development bump (v_s - v_hist) by cat/exp:', {c: {int(k): round(v, 2) for k, v in d.items()} for c, d in dev.items()})
fr = fit[(fit.cat == 'fr')]
b_fr = np.polyfit(fr.rating, fr.a_v, 1, w=np.sqrt(fr.a_min))
oth = fit[fit.cat == 'oth']
v_oth = np.average(oth.a_v, weights=oth.a_min)
print(f'freshman v = {b_fr[1]:.2f} + {b_fr[0]:.2f}*rating (rating range {fr.rating.min():.2f}-{fr.rating.max():.2f}); other newcomers v = {v_oth:.2f}')
def v_hat(df):
    v = np.full(len(df), v_oth)
    for c in ['ret', 'trn', 'sat']:
        m = (df.cat == c).to_numpy()
        v[m] = df.h_v[m] + df.exp[m].clip(1, 4).map(dev[c]).fillna(0).to_numpy()
    m = (df.cat == 'fr').to_numpy()
    v[m] = np.polyval(b_fr, df.rating[m])
    return v
R['v_hat'] = v_hat(R)
R.to_parquet(OUT + 'roster_proj_rows.parquet')

# ---- 5. team projection ----
R['contrib'] = R.m_hat / 5 * R.v_hat
proj = R.groupby(['season', 'team_id']).agg(proj=('contrib', 'sum'),
        sh_ret=('m_hat', lambda x: x[R.loc[x.index, 'cat'] == 'ret'].sum() / 5),
        n_fr4=('stars', lambda x: (x >= 4).sum())).reset_index()
for c in ['ret', 'trn', 'sat', 'fr', 'oth']:
    proj['c_' + c] = R[R.cat == c].groupby(['season', 'team_id']).contrib.sum().reindex(pd.MultiIndex.from_arrays([proj.season, proj.team_id])).fillna(0).to_numpy()
proj['proj'] = proj.proj - proj.groupby('season').proj.transform('mean')
proj.to_parquet(OUT + f'team_proj_M{int(M0)}.parquet')
