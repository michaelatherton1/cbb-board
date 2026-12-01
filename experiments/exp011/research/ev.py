"""Shared evaluation: calibration fit on 2012-2016, scored on 2017-2020 (all <= 2020)."""
import sys
sys.path.insert(0, '/home/claude/wt/main-merge/cbb')
import numpy as np, pandas as pd
from backtest import fit_calibration, apply_calibration
FIT = list(range(2012, 2017)); EVAL = list(range(2017, 2021))
BUCKETS = [(0, 14, '0-14'), (15, 30, '15-30'), (31, 60, '31-60'), (61, 999, '61+')]
K = dict(k3=539.0, k3d=1089.0, kft=244.0, kftd=1917.0)   # split-half reliability, 2012-2016


def calibrate(pred):
    assert pred.season.max() <= 2020
    cal = fit_calibration(pred[pred.season.isin(FIT)])
    return apply_calibration(pred, cal), cal


def luck_cols(F, lam_m=4.0, lam_t=12.0, k=K):
    """Bayes-shrunk luck per team (pts over games to date) and the 1-parameter margin/total features."""
    out = {}
    for s in 'ha':
        lo3 = F[f'{s}_O3'] * k['k3'] / (F[f'{s}_tpa'] + k['k3'])
        ld3 = F[f'{s}_D3'] * k['k3d'] / (F[f'{s}_o_tpa'] + k['k3d'])
        loft = F[f'{s}_OFT'] * k['kft'] / (F[f'{s}_fta'] + k['kft'])
        ldft = F[f'{s}_DFT'] * k['kftd'] / (F[f'{s}_o_fta'] + k['kftd'])
        out[s + 'net_m'] = (lo3 + loft - ld3 - ldft) / (F[f'{s}_n'] + lam_m)
        out[s + 'sum_t'] = (lo3 + loft + ld3 + ldft) / (F[f'{s}_n'] + lam_t)
    return pd.DataFrame({'xm': out['hnet_m'] - out['anet_m'], 'xt': out['hsum_t'] + out['asum_t']}, index=F.index)


def boot(d, e0, e1, n=1000, seed=0):
    """Paired MAE change with a 95% interval resampling dates."""
    diff = (np.abs(e1) - np.abs(e0))
    g = pd.DataFrame({'date': d.date.to_numpy(), 'x': diff}).groupby('date').x.agg(['sum', 'size'])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), (n, len(g)))
    s, c = g['sum'].to_numpy(), g['size'].to_numpy()
    bs = s[idx].sum(1) / c[idx].sum(1)
    return diff.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)


def report(d, pm1, pt1, name):
    """d: eval frame with margin, total, pred_margin, pred_total, day, season, date."""
    em0, em1 = d.margin - d.pred_margin, d.margin - pm1
    et0, et1 = d.total - d.pred_total, d.total - pt1
    rows = []
    def add(lbl, m):
        bm = boot(d[m], em0[m].to_numpy(), em1[m].to_numpy())
        bt = boot(d[m], et0[m].to_numpy(), et1[m].to_numpy())
        rows.append(dict(slice=lbl, n=int(m.sum()), m_base=np.abs(em0[m]).mean(), m_new=np.abs(em1[m]).mean(), dm=bm[0], dm_lo=bm[1], dm_hi=bm[2],
                         t_base=np.abs(et0[m]).mean(), t_new=np.abs(et1[m]).mean(), dt=bt[0], dt_lo=bt[1], dt_hi=bt[2]))
    add('all', np.ones(len(d), bool))
    for lo, hi, b in BUCKETS:
        add('day ' + b, d.day.between(lo, hi).to_numpy())
    for s in sorted(d.season.unique()):
        add(str(s), (d.season == s).to_numpy())
    r = pd.DataFrame(rows).set_index('slice')
    print(f'\n== {name}')
    print(r.round(4).to_string())
    return r
