"""EXP-012 pre-registered confirmation on the 2026 season. Run ONCE.
Model = EXP-010a + EXP-011 (data/backtest_exp011.parquet from the EXP-011 holdout, season 2026, D-I games).
Lines = CollegeBasketballData.com opening + closing lines (explicit home/away; primary book: Draft Kings)."""
import sys, importlib.util, numpy as np, pandas as pd
spec = importlib.util.spec_from_file_location("ex", __file__.replace("confirm_2026.py", "explore.py"))
src = open(spec.origin).read().split("report(join(P27")[0]          # reuse join(), bias_adj() without running exploration
src = src.replace("P25 = pd.read_parquet", "P25 = None and pd.read_parquet").replace("P27 = pd.read_parquet('pred_2027_exp011.parquet'); P27 = P27[P27.d1] if 'd1' in P27 else P27", "")
exec(src)
W = {"spread": (0.0, 0.25), "total": (0.1, 0.2)}                    # frozen blend weights: (days 0-14, day 15+)
P = pd.read_parquet(sys.argv[1]); P = P[(P.season == 2026) & P.d1]
def boot_slope(x, y, dates, n=2000, seed=0):
    g = pd.DataFrame(dict(x=x, y=y, d=dates)).groupby('d'); parts = [v for _, v in g]; rng = np.random.default_rng(seed); out = []
    for _ in range(n):
        s = pd.concat([parts[i] for i in rng.integers(0, len(parts), len(parts))]); out.append(np.polyfit(s.x, s.y, 1)[0])
    return np.percentile(out, [2.5, 97.5])
def wilson(k, n):
    p = k / n; z = 1.96; c = (p + z*z/(2*n)) / (1 + z*z/n); h = z*np.sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1 + z*z/n); return c - h, c + h
res = {}
for prov in ['Draft Kings', 'Bovada', 'ESPN BET']:
    m = join(P, 2026, prov); m = m.sort_values('date').reset_index(drop=True)
    print(f"\n=== 2026 {prov}: matched {len(m)} games ({'PRIMARY' if prov == 'Draft Kings' else 'replication, report only'}) ===")
    for kind, mod, op, cl, act in [('spread', m.pred_margin, m.open_m, m.close_m, m.margin), ('total', bias_adj(m), m.open_t, m.close_t, m.total)]:
        ok = (op.notna() & cl.notna()).to_numpy(); mod, op, cl, act = mod[ok], op[ok], cl[ok], act[ok]; day = m.day[ok]; dates = m.date[ok]
        d = mod - op; mv = cl - op
        sl = np.polyfit(d, mv, 1)[0]; lo, hi = boot_slope(d.to_numpy(), mv.to_numpy(), dates.to_numpy())
        big = d.abs() >= 3; moved = big & (mv != 0); tw = (np.sign(mv[moved]) == np.sign(d[moved])).mean()
        late = day >= 15; w0, w1 = W[kind]; w = np.where(day >= 15, w1, w0); blend = op + w * d
        b_mae, o_mae = np.abs(act - blend)[late].mean(), np.abs(act - op)[late].mean()
        S1, S2, S3 = lo > 0, tw >= 0.60, b_mae <= o_mae
        print(f" {kind.upper()} n={ok.sum()}  MAE open {np.abs(act-op).mean():.3f} close {np.abs(act-cl).mean():.3f} model {np.abs(act-mod).mean():.3f}")
        print(f"   S1 slope (close-open)~(model-open) {sl:.3f}  95% CI [{lo:.3f}, {hi:.3f}] -> {'PASS' if S1 else 'FAIL'}")
        print(f"   S2 |model-open|>=3: {moved.sum()} moved lines, toward model {tw:.1%} -> {'PASS' if S2 else 'FAIL'}")
        print(f"   S3 day 15+ blend MAE {b_mae:.3f} vs open {o_mae:.3f} ({b_mae-o_mae:+.3f}); close {np.abs(act-cl)[late].mean():.3f} -> {'PASS' if S3 else 'FAIL'}")
        for t in (2, 3, 5):
            s = d.abs() >= t; r = (act - op)[s] * np.sign(d[s]); k, n = int((r > 0).sum()), int((r != 0).sum())
            rc = (act - cl)[s] * np.sign(d[s]); kc, nc = int((rc > 0).sum()), int((rc != 0).sum())
            a, b = wilson(k, max(n, 1)); print(f"   report |model-open|>={t}: bet at OPEN {k}-{n-k} = {k/max(n,1):.1%} (95% CI {a:.1%}-{b:.1%}) | at CLOSE {kc}-{nc-kc} = {kc/max(nc,1):.1%}")
        if prov == 'Draft Kings':
            res[kind] = dict(S1=bool(S1), S2=bool(S2), S3=bool(S3))
print("\nPRIMARY (Draft Kings):", res)
for kind, r in res.items():
    print(f"  {kind}: line-move signal {'CONFIRMED' if r['S1'] and r['S2'] else 'NOT confirmed'}; blend beats the open on accuracy: {'YES' if r['S3'] else 'NO'}")
