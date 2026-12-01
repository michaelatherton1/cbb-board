"""Design (a): post-hoc luck correction of calibrated predictions."""
import numpy as np, pandas as pd
from ev import calibrate, luck_cols, report, FIT, EVAL
R = pd.read_parquet('out/raw_base.parquet')
F = pd.read_parquet('out/feats.parquet')
P, cal = calibrate(R)
P = P.merge(F.drop(columns=['season', 'date', 'home_id', 'away_id']), on='game_id')
print('cal', {k: np.round(v, 3) for k, v in cal.items()})
tr, te = P.season.isin(FIT).to_numpy(), P.season.isin(EVAL).to_numpy()
rm, rt = (P.margin - P.pred_margin).to_numpy(), (P.total - P.pred_total).to_numpy()

# (a1) free linear on luck sums shrunk by games + 4 (margins) / + 12 (totals)
Xm = np.column_stack([P[f'h_{c}'] / (P.h_n + 4) - P[f'a_{c}'] / (P.a_n + 4) for c in ['O3', 'D3', 'OFT', 'DFT']])
Xt = np.column_stack([P[f'h_{c}'] / (P.h_n + 12) + P[f'a_{c}'] / (P.a_n + 12) for c in ['O3', 'D3', 'OFT', 'DFT']])
cm = np.linalg.lstsq(Xm[tr], rm[tr], rcond=None)[0]; ct = np.linalg.lstsq(Xt[tr], rt[tr], rcond=None)[0]
print('a1 margin coefs O3,D3,OFT,DFT', cm.round(3), ' total coefs', ct.round(3))
d = P[te]
report(d, d.pred_margin + Xm[te] @ cm, d.pred_total + Xt[te] @ ct, 'a1 free linear (8 coefs, fit 2012-16)')

# (a2) Bayes-shrunk luck, one coefficient for margins and one for totals
L = luck_cols(P)
gm = np.linalg.lstsq(L.xm.to_numpy()[tr, None], rm[tr], rcond=None)[0][0]
gt = np.linalg.lstsq(L.xt.to_numpy()[tr, None], rt[tr], rcond=None)[0][0]
print('a2 gamma margin', round(gm, 3), 'gamma total', round(gt, 3))
for s in range(2012, 2017):
    m = (P.season == s).to_numpy()
    print('   per-season fit', s, round(np.linalg.lstsq(L.xm.to_numpy()[m, None], rm[m], rcond=None)[0][0], 3), round(np.linalg.lstsq(L.xt.to_numpy()[m, None], rt[m], rcond=None)[0][0], 3))
report(d, d.pred_margin + gm * L.xm[te], d.pred_total + gt * L.xt[te], 'a2 Bayes luck, 2 coefs (fit 2012-16)')
report(d, d.pred_margin - 1.0 * L.xm[te], d.pred_total - 1.0 * L.xt[te], 'a2 fixed gamma = -1 (no fit)')
P[['game_id']].assign(xm=L.xm, xt=L.xt).to_parquet('out/a2_feats.parquet')
