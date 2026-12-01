"""EXP-010a pre-registered holdout (part A + check 4). Run ONCE, by the lead.

    python experiments/exp010a/run_holdout.py <label> [--cbbd DIR]

What it does, in order:
  1. Data gate (pre-registered): the CBBD roster must cover >= 95% of box-score minutes in every holdout season;
     stops before any prediction if not.
  2. The locked scorecard path with the candidate: backtest.run(p, roster=ProjPrior(...), label) where p is
     data/best_params.json + experiments/exp010a/params.json (lam_eff 8), the projection frozen in
     data/projection_coefs.json (fit 2014-2020). Scored with experiments/scoreboard.summarize and written to
     experiments/results/<label>.json in the scoreboard format.
  3. The production baseline through the same backtest.run (label <label>_prod), and the pre-registered criteria
     (days 0-30 margin MAE: overall delta with a date-bootstrap 95% interval, seasons improved, overall margin
     MAE, 2026 days 0-30) -> experiments/results/<label>_criteria.json.
"""
import argparse, hashlib, json, sys, time
from dataclasses import fields
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments"))
sys.path.insert(0, str(ROOT / "cbb"))
import scoreboard  # noqa: E402  (locked; imported, not edited)
import backtest  # noqa: E402
import projection  # noqa: E402
from model import Params  # noqa: E402

PARAMS = Path(__file__).resolve().parent / "params.json"
GATE = 0.95


def candidate_params(path=PARAMS):
    """Exactly scoreboard.py's --params handling: best_params.json overridden by the json file."""
    p = backtest.load_params()
    over = json.loads(Path(path).read_text())
    names = {f.name for f in fields(Params)}
    return Params(**{**{f.name: getattr(p, f.name) for f in fields(Params)}, **{k: v for k, v in over.items() if k in names}})


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def data_gate(cbbd, seasons):
    cov = {s: projection.roster_coverage(s, cbbd)["all"] for s in seasons}
    return cov, all(v >= GATE for v in cov.values())


def day_col(df):
    return (df.date - df.groupby("season").date.transform("min")).dt.days


def date_bootstrap(m, B=2000, seed=0):
    """95% interval of the mean per-game delta, resampling game dates."""
    g = m.groupby("date").dlt.agg(["sum", "size"])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), (B, len(g)))
    bs = g["sum"].to_numpy()[idx].sum(1) / g["size"].to_numpy()[idx].sum(1)
    return [float(x) for x in np.percentile(bs, [2.5, 97.5])]


def criteria(cand, base):
    """Pre-registered EXP-010a checks on the 2021-2026 holdout (negative delta = candidate better)."""
    keep = ["game_id", "season", "date", "margin", "pred_margin", "spread_close"]
    m = base[keep].drop_duplicates("game_id").merge(cand[["game_id", "pred_margin"]].drop_duplicates("game_id"),
                                                    on="game_id", suffixes=("_b", "_c"))
    m = m[m.season.isin(backtest.TEST)].copy()
    m["day"] = day_col(m)
    m["eb"], m["ec"] = (m.margin - m.pred_margin_b).abs(), (m.margin - m.pred_margin_c).abs()
    m["dlt"] = m.ec - m.eb
    e = m[m.day <= 30]
    by = e.groupby("season").agg(n=("dlt", "size"), base=("eb", "mean"), cand=("ec", "mean"), delta=("dlt", "mean"))
    mk = e[e.spread_close.notna()]
    out = dict(
        n_days0_30=int(len(e)), base_days0_30=float(e.eb.mean()), cand_days0_30=float(e.ec.mean()),
        delta_days0_30=float(e.dlt.mean()), delta_days0_30_ci95=date_bootstrap(e),
        by_season={int(s): {k: (int(v) if k == "n" else float(v)) for k, v in r.items()} for s, r in by.iterrows()},
        seasons_improved=int((by.delta < 0).sum()), n_seasons=int(len(by)),
        base_all=float(m.eb.mean()), cand_all=float(m.ec.mean()), delta_all=float(m.dlt.mean()),
        delta_all_ci95=date_bootstrap(m),
        vs_close_days0_30=dict(n=int(len(mk)), base=float(mk.eb.mean()), cand=float(mk.ec.mean()),
                               market=float((mk.margin + mk.spread_close).abs().mean())) if len(mk) else None,
    )
    out["A1_days0_30_improves_by_0.05"] = out["delta_days0_30"] <= -0.05
    out["A2_improves_in_4_of_6_seasons"] = out["seasons_improved"] >= 4
    out["A3_overall_not_worse"] = out["delta_all"] <= 0
    out["A_keep"] = out["A1_days0_30_improves_by_0.05"] and out["A2_improves_in_4_of_6_seasons"] and out["A3_overall_not_worse"]
    s26 = out["by_season"].get(2026)
    out["B4_2026_days0_30_improves"] = bool(s26 and s26["delta"] < 0)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("label")
    ap.add_argument("--cbbd", default=None, help="CBBD parquet dir (default $CBBD_DIR or data/cbbd)")
    ap.add_argument("--coefs", default=str(projection.COEFS))
    a = ap.parse_args()
    cbbd_dir = Path(a.cbbd) if a.cbbd else projection.default_cbbd_dir()
    cb = projection.CBBD(cbbd_dir)
    cov, ok = data_gate(cb, backtest.TEST)
    print("data gate (CBBD roster share of box-score minutes):", {s: round(v, 4) for s, v in cov.items()})
    if not ok:
        sys.exit(f"data gate FAILED (< {GATE:.0%} in some holdout season): not running the holdout")

    t0 = time.time()
    p = candidate_params()
    roster = projection.ProjPrior(p, cbbd_dir, a.coefs)
    pred, cal = backtest.run(p, roster=roster, label=a.label)
    te = pred[pred.season.isin(backtest.TEST)]
    res = {"label": a.label, "roster": "ProjPrior (EXP-010a, frozen projection)", "post": None,
           "params": {f.name: getattr(p, f.name) for f in fields(Params)},
           "seconds": round(time.time() - t0), "holdout": scoreboard.summarize(te)}
    scoreboard.OUT.mkdir(exist_ok=True)
    (scoreboard.OUT / f"{a.label}.json").write_text(json.dumps(res, indent=1))
    h = res["holdout"]
    print(f"[{a.label}] holdout n={h['n']} margin MAE={h['margin_mae']:.3f} total MAE={h['total_mae']:.3f} ({res['seconds']}s)")
    for k, v in h["by_day"].items():
        print(f"   {k:11s} n={v['n']:5d} margin MAE={v['margin_mae']:.3f}")
    if h["vs_market"]:
        vm = h["vs_market"]
        print(f"   vs closing line (n={vm['n']}): model {vm['model_margin_mae']:.3f} | market {vm['market_margin_mae']:.3f}")

    base, _ = backtest.run(backtest.load_params(), label=f"{a.label}_prod")
    c = criteria(pred, base)
    c.update(data_gate=cov, coefs=a.coefs, coefs_sha=sha(a.coefs),
             cbbd_sha={f: sha(cbbd_dir / f"{f}.parquet") for f in ("rosters", "recruiting_players", "teams")})
    (scoreboard.OUT / f"{a.label}_criteria.json").write_text(json.dumps(c, indent=1))
    print(f"\nDays 0-30 margin MAE: production {c['base_days0_30']:.3f} -> candidate {c['cand_days0_30']:.3f} "
          f"(delta {c['delta_days0_30']:+.4f}, 95% date-bootstrap {c['delta_days0_30_ci95'][0]:+.4f} to "
          f"{c['delta_days0_30_ci95'][1]:+.4f}; n={c['n_days0_30']})")
    for s, r in c["by_season"].items():
        print(f"   {s}: n={r['n']:5d} {r['base']:.3f} -> {r['cand']:.3f} ({r['delta']:+.4f})")
    print(f"All days: {c['base_all']:.4f} -> {c['cand_all']:.4f} ({c['delta_all']:+.4f})")
    if c["vs_close_days0_30"]:
        v = c["vs_close_days0_30"]
        print(f"Days 0-30 vs close (n={v['n']}): production {v['base']:.3f}, candidate {v['cand']:.3f}, market {v['market']:.3f}")
    print(f"A1 (>= 0.05 better): {c['A1_days0_30_improves_by_0.05']}  A2 (>= 4/6 seasons, got {c['seasons_improved']}): "
          f"{c['A2_improves_in_4_of_6_seasons']}  A3 (overall not worse): {c['A3_overall_not_worse']}  -> A keep: {c['A_keep']}")
    print(f"B4 (2026 days 0-30 improves): {c['B4_2026_days0_30_improves']}")


if __name__ == "__main__":
    main()
