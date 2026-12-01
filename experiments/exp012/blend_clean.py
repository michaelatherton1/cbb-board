import pandas as pd, numpy as np
b = pd.read_parquet('/home/claude/wt/exp-006-totals/data/backtest_exp006_lam_style12.parquet')
b = b[(b.season >= 2013) & (b.season <= 2020) & b.d1 & b.spread_close.notna()].copy()
neu = 'neutral' if 'neutral' in b else [c for c in b.columns if 'neutral' in c][0]
b['mkt'] = -b.spread_close
b['wrong_side'] = (np.sign(b.mkt) != np.sign(b.pred_margin)) & (b.mkt.abs() >= 8) & (b.pred_margin.abs() >= 8)
print("share of games where model and close disagree on a >= 8-pt favorite (likely sign errors):")
print(b.groupby(['season', b[neu].astype(bool)]).wrong_side.mean().unstack().round(3).rename(columns={False: 'home', True: 'neutral'}).to_string())
c = b[(b.season >= 2018) & ~b[neu].astype(bool)]
print("\nclean subset: 2018-2020, true home games only")
for lo, hi in [(0, 14), (15, 30), (31, 60), (61, 200)]:
    s = c[c.day.between(lo, hi)]
    ws = np.arange(0, 0.41, 0.05); m = [np.abs(s.margin - (w * s.pred_margin + (1 - w) * s.mkt)).mean() for w in ws]
    k = int(np.argmin(m))
    print(f"   days {lo:3d}-{hi:3d} n={len(s):5d}  close {m[0]:.3f}  model {np.abs(s.margin - s.pred_margin).mean():.3f}  best w_model {ws[k]:.2f} -> {m[k]:.3f} ({m[k]-m[0]:+.3f} vs close)")
