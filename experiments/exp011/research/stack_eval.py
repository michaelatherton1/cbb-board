import numpy as np, pandas as pd
from ev import calibrate, report, luck_cols, boot, FIT, EVAL
F = pd.read_parquet('out/feats.parquet')
b10, _ = calibrate(pd.read_parquet('out/raw_p10.parquet'))
base, _ = calibrate(pd.read_parquet('out/raw_base.parquet'))
d0 = base[base.season.between(2018, 2020) & (base.day <= 30)]; d1 = b10[b10.season.between(2018, 2020) & (b10.day <= 30)]
print('sanity: 2018-20 days 0-30 margin MAE production', round(np.abs(d0.margin - d0.pred_margin).mean(), 4), 'EXP-010a proxy', round(np.abs(d1.margin - d1.pred_margin).mean(), 4))
P, _ = calibrate(pd.read_parquet('out/raw_p10_b05.parquet'))
m = b10[['game_id', 'season', 'date', 'day', 'margin', 'total', 'pred_margin', 'pred_total']].merge(
    P[['game_id', 'pred_margin', 'pred_total']].rename(columns={'pred_margin': 'pm1', 'pred_total': 'pt1'}), on='game_id')
d = m[m.season.isin(EVAL)]
report(d, d.pm1, d.pt1, '(b) w=0.5 on top of EXP-010a proxy (vs EXP-010a proxy)')
# post-hoc a2 on top of the EXP-010a proxy
Q = b10.merge(F.drop(columns=['season', 'date', 'home_id', 'away_id']), on='game_id')
tr, te = Q.season.isin(FIT).to_numpy(), Q.season.isin(EVAL).to_numpy()
for lam, gm, gt, nm in [(4, -0.379, -0.247, 'gamma from production fit, lam 4'), (8, None, None, 'gamma refit on proxy 2012-16, lam 8')]:
    L = luck_cols(Q, lam_m=lam)
    if gm is None:
        gm = np.linalg.lstsq(L.xm.to_numpy()[tr, None], (Q.margin - Q.pred_margin).to_numpy()[tr], rcond=None)[0][0]
        gt = np.linalg.lstsq(L.xt.to_numpy()[tr, None], (Q.total - Q.pred_total).to_numpy()[tr], rcond=None)[0][0]
    dq = Q[te]
    r = report(dq, dq.pred_margin + gm * L.xm[te], dq.pred_total + gt * L.xt[te], f'(a2) post-hoc on EXP-010a proxy: {nm} (gm {gm:.3f}, gt {gt:.3f})')
