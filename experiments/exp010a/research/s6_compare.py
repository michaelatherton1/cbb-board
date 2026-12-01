import numpy as np, pandas as pd, sys
OUT = '/home/claude/scratch/exp010/out/'
labels = sys.argv[1:]
base = pd.read_parquet(OUT + 'pred_base4.parquet')
bins = [-1, 14, 30, 60, 999]; names = ['0-14', '15-30', '31-60', '61+']
def tab(pr, seasons):
    x = pr[pr.season.isin(seasons)].copy()
    x['b'] = pd.cut(x.day, bins, labels=names)
    e = (x.margin - x.pred_margin).abs(); et = (x.total - x.pred_total).abs()
    r = e.groupby(x.b, observed=True).mean().to_dict(); r['0-30'] = e[x.day <= 30].mean(); r['all'] = e.mean()
    r['tot0-30'] = et[x.day <= 30].mean(); r['tot_all'] = et.mean(); r['n0-30'] = (x.day <= 30).sum()
    return r
def boot(pr, seasons, B=2000, maxday=30):
    m = base[['game_id', 'margin', 'pred_margin', 'date', 'season', 'day']].merge(pr[['game_id', 'pred_margin']], on='game_id', suffixes=('_b', '_c'))
    m = m[m.season.isin(seasons) & (m.day <= maxday)]
    m['dlt'] = (m.margin - m.pred_margin_c).abs() - (m.margin - m.pred_margin_b).abs()
    g = m.groupby('date').dlt.agg(['sum', 'size'])
    rng = np.random.default_rng(0); idx = rng.integers(0, len(g), (B, len(g)))
    bs = g['sum'].to_numpy()[idx].sum(1) / g['size'].to_numpy()[idx].sum(1)
    return m.dlt.mean(), np.percentile(bs, [2.5, 97.5]), m.groupby('season').dlt.mean().round(3).to_dict()
for seasons, nm in [(range(2018, 2021), '2018-2020'), (range(2014, 2018), '2014-2017')]:
    rows = {l: tab(pd.read_parquet(OUT + f'pred_{l}.parquet'), seasons) for l in ['base4'] + labels}
    print(f'\n== margin MAE by days into season, {nm}'); print(pd.DataFrame(rows).T.round(3).to_string())
    for l in labels:
        pr = pd.read_parquet(OUT + f'pred_{l}.parquet')
        m, ci, bys = boot(pr, seasons); ma, cia, _ = boot(pr, seasons, maxday=999)
        print(f'  {l}: d0-30 delta {m:+.4f} [{ci[0]:+.4f},{ci[1]:+.4f}] by season {bys} | all-days delta {ma:+.4f} [{cia[0]:+.4f},{cia[1]:+.4f}]')
