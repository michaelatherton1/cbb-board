"""EXP-011 pre-registered holdout. Run ONCE, by the lead.

    python experiments/exp011/run_holdout.py <label>

Candidate = EXP-010a as wired for production (cbb/prior.py: ProjPrior with the frozen projection history, lam_eff 8)
            + the in-model shooting-luck adjustment, luck_w 0.5 (model.Params.luck_w; K 539 / 1089 / 244, frozen).
Baseline  = the same code path with luck_w 0 (EXP-010a alone).
Both through backtest.run (walk-forward 2012-2026, each with its own calibration fit on TRAIN 2012-2020 only), scored
with experiments/scoreboard.summarize (imported, not edited).

Before any prediction: data/games.parquet must carry the shooting columns (python cbb/prep.py) and the pre-registered
data gate is re-checked (both teams' shooting for every D-I game of each holdout season).

Writes
  experiments/results/<label>.json            candidate, scoreboard format
  experiments/results/<label>_criteria.json   the four pre-registered criteria + report-only numbers
  data/backtest_<label>.parquet, data/backtest_<label>_base.parquet (backtest.run; replay_2027 --cal own uses them)

KEEP only if all four hold (negative delta = candidate better):
  1. all-days margin MAE delta <= -0.015      2. margin MAE improves in >= 4 of the 6 seasons
  3. days 0-30 margin MAE delta <= 0           4. total MAE delta <= +0.010
"""
import argparse, json, sys, time
from dataclasses import asdict, fields
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments"))
sys.path.insert(0, str(ROOT / "cbb"))
import scoreboard  # noqa: E402  (locked; imported, not edited)
import backtest  # noqa: E402
import prior  # noqa: E402
import projection  # noqa: E402
from model import Params, SHOT  # noqa: E402

LUCK_W = 0.5                         # frozen (pre-registered); not a command-line option
GATE = 0.9995                        # pre-registered gate: 100.0% (to 0.1%) of D-I games with both teams' shooting
SHOT_COLS = [f"{s}_{k}" for s in ("home", "away") for k in SHOT]


def choice(luck_w, cfg=None):
    """The EXP-010a production model (prior_config: projection, lam_eff, frozen history) with luck_w."""
    cfg = cfg or prior.load_config()
    return prior.Choice("projection", float(cfg["lam_eff"]), cfg["calibration"], cfg=cfg, luck_w=float(luck_w))


def params_guard():
    """prior.choose()'s check: best_params.json must equal the rating params the projection was frozen with (else
    production would not run EXP-010a). Returns the differing keys."""
    frozen_rp = projection.load(projection.COEFS)[0].get("rating_params") or {}
    cur = asdict(backtest.load_params())
    return [k for k, v in frozen_rp.items() if k != "lam_eff" and k in cur and cur[k] != v]


def data_gate(games, seasons):
    """Share of D-I games with all shooting columns for both teams, per season (no predictions)."""
    miss = [c for c in SHOT_COLS if c not in games]
    if miss:
        return None, miss
    d = games[games.d1 & games.season.isin(seasons)]
    cov = d[SHOT_COLS].notna().all(axis=1).groupby(d.season).mean()
    return {int(s): float(cov.get(s, 0.0)) for s in seasons}, []


def run_one(luck_w, label, games):
    """backtest.run of the production EXP-010a path with luck_w (a fresh ProjPrior: its cache holds the prior built
    from the previous season's final ratings, which luck changes)."""
    ch = choice(luck_w)
    roster = prior.make_roster(ch, games, max(backtest.TEST) + 1)
    p = prior.params(ch)
    assert p.luck_w == luck_w and roster is not None
    return backtest.run(p, roster=roster, label=label), p


def day_col(df):
    return (df.date - df.groupby("season").date.transform("min")).dt.days


def date_bootstrap(m, col="dlt", B=2000, seed=0):
    """95% interval of the mean per-game delta, resampling game dates."""
    g = m.groupby("date")[col].agg(["sum", "size"])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), (B, len(g)))
    bs = g["sum"].to_numpy()[idx].sum(1) / g["size"].to_numpy()[idx].sum(1)
    return [float(x) for x in np.percentile(bs, [2.5, 97.5])]


def paired(base, cand, seasons):
    keep = ["game_id", "season", "date", "margin", "total", "pred_margin", "pred_total"]
    keep += [c for c in ("spread_close", "total_close") if c in base]
    m = base[keep].drop_duplicates("game_id").merge(
        cand[["game_id", "pred_margin", "pred_total"]].drop_duplicates("game_id"), on="game_id", suffixes=("_b", "_c"))
    m = m[m.season.isin(seasons)].copy()
    m["day"] = day_col(m)
    m["eb"], m["ec"] = (m.margin - m.pred_margin_b).abs(), (m.margin - m.pred_margin_c).abs()
    m["tb"], m["tc"] = (m.total - m.pred_total_b).abs(), (m.total - m.pred_total_c).abs()
    m["dlt"], m["dlt_t"] = m.ec - m.eb, m.tc - m.tb
    return m


def _slice(x):
    if not len(x):
        return dict(n=0)
    return dict(n=int(len(x)), base=float(x.eb.mean()), cand=float(x.ec.mean()), delta=float(x.dlt.mean()),
                delta_ci95=date_bootstrap(x), total_base=float(x.tb.mean()), total_cand=float(x.tc.mean()),
                total_delta=float(x.dlt_t.mean()))


def criteria(cand, base, seasons=None):
    """Pre-registered EXP-011 checks on the holdout (negative delta = candidate better) + report-only numbers."""
    seasons = seasons or backtest.TEST
    m = paired(base, cand, seasons)
    by = {int(s): _slice(g) for s, g in m.groupby("season")}
    e = m[m.day <= 30]
    out = dict(
        n=int(len(m)), base_all=float(m.eb.mean()), cand_all=float(m.ec.mean()), delta_all=float(m.dlt.mean()),
        delta_all_ci95=date_bootstrap(m),
        seasons_improved=int(sum(v["delta"] < 0 for v in by.values())), n_seasons=len(by), by_season=by,
        days0_30=_slice(e),
        total_base=float(m.tb.mean()), total_cand=float(m.tc.mean()), total_delta=float(m.dlt_t.mean()),
        total_delta_ci95=date_bootstrap(m, "dlt_t"),
        by_day={name: _slice(m[m.day.between(lo, hi)]) for lo, hi, name in scoreboard.DAY_BUCKETS},
    )
    if "spread_close" in m:
        mk = m[m.spread_close.notna()]
        if len(mk):
            vc = dict(n=int(len(mk)), base=float(mk.eb.mean()), cand=float(mk.ec.mean()),
                      market=float((mk.margin + mk.spread_close).abs().mean()),
                      delta=float(mk.dlt.mean()), delta_ci95=date_bootstrap(mk), by_day={})
            for lo, hi, name in scoreboard.DAY_BUCKETS:
                b = mk[mk.day.between(lo, hi)]
                if len(b):
                    vc["by_day"][name] = dict(n=int(len(b)), base=float(b.eb.mean()), cand=float(b.ec.mean()),
                                              market=float((b.margin + b.spread_close).abs().mean()))
            out["vs_close"] = vc
    out["C1_all_days_improves_by_0.015"] = out["delta_all"] <= -0.015
    out["C2_improves_in_4_of_6_seasons"] = out["seasons_improved"] >= 4
    out["C3_days0_30_not_worse"] = out["days0_30"]["delta"] <= 0
    out["C4_total_not_worse_by_0.010"] = out["total_delta"] <= 0.010
    out["KEEP"] = bool(out["C1_all_days_improves_by_0.015"] and out["C2_improves_in_4_of_6_seasons"]
                       and out["C3_days0_30_not_worse"] and out["C4_total_not_worse_by_0.010"])
    return out


def vs_production(h_cand, h_base, path):
    """Report only: candidate and EXP-010a vs plain production (experiments/results/baseline.json)."""
    if not Path(path).exists():
        return None
    pb = json.loads(Path(path).read_text())["holdout"]
    r = dict(file=Path(path).name, n_production=pb["n"], same_n=pb["n"] == h_cand["n"],
             production=dict(margin_mae=pb["margin_mae"], total_mae=pb["total_mae"]))
    for name, h in (("candidate", h_cand), ("exp010a", h_base)):
        r[name] = dict(margin_mae=h["margin_mae"], total_mae=h["total_mae"],
                       margin_delta=h["margin_mae"] - pb["margin_mae"], total_delta=h["total_mae"] - pb["total_mae"],
                       by_day={k: v["margin_mae"] - pb["by_day"][k]["margin_mae"] for k, v in h["by_day"].items()
                               if k in pb.get("by_day", {})})
    return r


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("label")
    a = ap.parse_args(argv)
    games = pd.read_parquet(backtest.DATA / "games.parquet")
    cov, miss = data_gate(games, backtest.TEST)
    if miss:
        sys.exit(f"data/games.parquet lacks the shooting columns {miss}: rebuild it with python cbb/prep.py first")
    print("data gate (D-I games with both teams' shooting):", {s: round(v, 4) for s, v in cov.items()})
    if not all(v >= GATE for v in cov.values()):
        sys.exit("data gate FAILED: not running the holdout")
    cfg = prior.load_config()
    if cfg.get("prior") != "projection" or params_guard():
        sys.exit(f"not EXP-010a as wired: prior={cfg.get('prior')}, best_params differs in {params_guard()}")
    print(f"EXP-010a path: prior={cfg['prior']} lam_eff={cfg['lam_eff']} frozen={cfg['frozen']}; candidate luck_w={LUCK_W}")

    t0 = time.time()
    (cand, cal_c), p = run_one(LUCK_W, a.label, games)
    t1 = time.time()
    (base, cal_b), p0 = run_one(0.0, f"{a.label}_base", games)
    t2 = time.time()
    te_c, te_b = cand[cand.season.isin(backtest.TEST)], base[base.season.isin(backtest.TEST)]
    res = {"label": a.label, "roster": "ProjPrior (EXP-010a production path, frozen history) + luck_w 0.5", "post": None,
           "params": {f.name: getattr(p, f.name) for f in fields(Params)},
           "seconds": round(t1 - t0), "holdout": scoreboard.summarize(te_c)}
    scoreboard.OUT.mkdir(exist_ok=True)
    (scoreboard.OUT / f"{a.label}.json").write_text(json.dumps(res, indent=1))

    c = criteria(cand, base)
    hb = scoreboard.summarize(te_b)
    c.update(luck_w=LUCK_W, k=dict(k3_off=539.0, k3_def=1089.0, kft_off=244.0), data_gate=cov,
             calibration=dict(candidate=cal_c, baseline=cal_b), baseline_holdout=hb,
             vs_production=vs_production(res["holdout"], hb, scoreboard.OUT / "baseline.json"),
             seconds=dict(candidate=round(t1 - t0), baseline=round(t2 - t1)))
    (scoreboard.OUT / f"{a.label}_criteria.json").write_text(json.dumps(c, indent=1))

    print(f"\n[{a.label}] holdout n={c['n']} ({c['seconds']['candidate']}s + {c['seconds']['baseline']}s)")
    print(f"All days margin MAE: EXP-010a {c['base_all']:.4f} -> candidate {c['cand_all']:.4f} ({c['delta_all']:+.4f}, "
          f"95% date-bootstrap {c['delta_all_ci95'][0]:+.4f} to {c['delta_all_ci95'][1]:+.4f})")
    for s, r in c["by_season"].items():
        print(f"   {s}: n={r['n']:5d} {r['base']:.3f} -> {r['cand']:.3f} ({r['delta']:+.4f})  total {r['total_delta']:+.4f}")
    for k, r in c["by_day"].items():
        if not r["n"]:
            continue
        print(f"   {k:11s} n={r['n']:5d} {r['base']:.3f} -> {r['cand']:.3f} ({r['delta']:+.4f}, "
              f"{r['delta_ci95'][0]:+.4f} to {r['delta_ci95'][1]:+.4f})")
    print(f"Total MAE: {c['total_base']:.4f} -> {c['total_cand']:.4f} ({c['total_delta']:+.4f})")
    if c.get("vs_close"):
        v = c["vs_close"]
        print(f"Vs closing line (n={v['n']}): EXP-010a {v['base']:.3f}, candidate {v['cand']:.3f}, market {v['market']:.3f}")
    vp = c["vs_production"]
    if vp:
        print(f"Vs plain production ({vp['file']}, n match {vp['same_n']}): margin {vp['production']['margin_mae']:.4f} -> "
              f"{vp['candidate']['margin_mae']:.4f} ({vp['candidate']['margin_delta']:+.4f}); total "
              f"{vp['production']['total_mae']:.4f} -> {vp['candidate']['total_mae']:.4f} ({vp['candidate']['total_delta']:+.4f})")
    print(f"C1 (all days <= -0.015): {c['C1_all_days_improves_by_0.015']}  C2 (>= 4/6 seasons, got {c['seasons_improved']}): "
          f"{c['C2_improves_in_4_of_6_seasons']}  C3 (days 0-30 <= 0, {c['days0_30']['delta']:+.4f}): "
          f"{c['C3_days0_30_not_worse']}  C4 (total <= +0.010): {c['C4_total_not_worse_by_0.010']}  -> KEEP: {c['KEEP']}")
    return c


if __name__ == "__main__":
    main()
