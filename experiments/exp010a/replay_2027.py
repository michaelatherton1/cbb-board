"""EXP-010a check 5: live 2027 replay, production vs candidate. Run ONCE, by the lead, after run_holdout.py.

    python experiments/exp010a/replay_2027.py --holdout-label <label> [--cbbd DIR] [--cal own|prod] [--fetch-lines]

Walk-forward exactly as cbb/results.py: games = prep.load_all(2010..2027), walk_forward(games, [2027], p, start=2010),
calibrated, closing lines attached.
  production: data/best_params.json, data/calibration.json (what results.py runs today).
  candidate:  best_params + experiments/exp010a/params.json (lam_eff 8), roster=ProjPrior(frozen
              data/projection_coefs.json, CBBD 2027 roster as on disk). Calibration (--cal own, default): what
              production would run after a merge, i.e. fit_calibration on ALL 2012-2026 seasons of the holdout run's
              data/backtest_<label>.parquet (as backtest.py's __main__ writes data/calibration.json).
              --cal prod: data/calibration.json for the candidate too (sensitivity).
Prints days 0-30 margin MAE for both, the difference with a date-bootstrap 95% interval, and both vs the closing
spread where one exists. Writes experiments/results/<label>_replay_2027.json. Does not touch data/out.
"""
import argparse, json, sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cbb"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import prep  # noqa: E402
import projection  # noqa: E402
from model import walk_forward  # noqa: E402
from backtest import load_params, apply_calibration, attach_lines, fit_calibration  # noqa: E402
from run_holdout import candidate_params, date_bootstrap, sha  # noqa: E402

DATA = prep.DATA
OUT = ROOT / "experiments" / "results"
MAX_DAY = 30


def compare(base, cand):
    keep = ["game_id", "date", "day", "margin", "pred_margin", "total", "pred_total", "spread_close"]
    m = base[keep].drop_duplicates("game_id").merge(
        cand[["game_id", "pred_margin", "pred_total"]].drop_duplicates("game_id"), on="game_id", suffixes=("_b", "_c"))
    m = m[m.day <= MAX_DAY].copy()
    m["eb"], m["ec"] = (m.margin - m.pred_margin_b).abs(), (m.margin - m.pred_margin_c).abs()
    m["dlt"] = m.ec - m.eb
    mk = m[m.spread_close.notna()]
    return dict(
        through=str(m.date.max().date()), n=int(len(m)), n_dates=int(m.date.nunique()),
        production=float(m.eb.mean()), candidate=float(m.ec.mean()), delta=float(m.dlt.mean()),
        delta_ci95=date_bootstrap(m),
        total_mae=dict(production=float((m.total - m.pred_total_b).abs().mean()),
                       candidate=float((m.total - m.pred_total_c).abs().mean())),
        vs_close=dict(n=int(len(mk)), production=float(mk.eb.mean()), candidate=float(mk.ec.mean()),
                      market=float((mk.margin + mk.spread_close).abs().mean()),
                      delta=float(mk.dlt.mean()), delta_ci95=date_bootstrap(mk)) if len(mk) else None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--holdout-label", required=True, help="label used for run_holdout.py (data/backtest_<label>.parquet)")
    ap.add_argument("--season", type=int, default=2027)
    ap.add_argument("--cbbd", default=None)
    ap.add_argument("--coefs", default=str(projection.COEFS))
    ap.add_argument("--cal", choices=["own", "prod"], default="own")
    ap.add_argument("--fetch-lines", action="store_true", help="fetch missing closing lines first (as results.py)")
    a = ap.parse_args()
    s = a.season
    cbbd_dir = Path(a.cbbd) if a.cbbd else projection.default_cbbd_dir()
    prod_cal = json.loads((DATA / "calibration.json").read_text())
    if a.cal == "own":
        bt = DATA / f"backtest_{a.holdout_label}.parquet"
        if not bt.exists():
            sys.exit(f"{bt} not found: run experiments/exp010a/run_holdout.py {a.holdout_label} first (or use --cal prod)")
        hist = pd.read_parquet(bt)
        assert hist.season.max() < s, "calibration must come from seasons before the replayed one"
        cand_cal = fit_calibration(hist)
    else:
        cand_cal = prod_cal

    games = prep.load_all(range(2010, s + 1))                      # as results.main
    base, _ = walk_forward(games, [s], load_params(), start=2010)
    base = apply_calibration(base, prod_cal)
    p = candidate_params()
    roster = projection.ProjPrior(p, cbbd_dir, a.coefs, games=games)
    cand, _ = walk_forward(games, [s], p, start=2010, roster=roster)
    cand = apply_calibration(cand, cand_cal)
    if a.fetch_lines:
        import results
        print("lines fetched:", results.update_lines(s, base.game_id))
    base, cand = attach_lines(base), attach_lines(cand)

    r = compare(base, cand)
    rows = roster.proj.rows.get(s)
    r.update(season=s, cal=a.cal, cand_cal=cand_cal, holdout_label=a.holdout_label, coefs_sha=sha(a.coefs),
             cbbd_sha={f: sha(cbbd_dir / f"{f}.parquet") for f in ("rosters", "recruiting_players", "teams")},
             roster_teams_projected=int(rows.team_id.nunique()) if rows is not None else 0,
             name_match=roster.proj.cbbd.match_stats.get(s))
    OUT.mkdir(exist_ok=True)
    (OUT / f"{a.holdout_label}_replay_{s}.json").write_text(json.dumps(r, indent=1, default=float))
    print(f"{s} replay through {r['through']}, days 0-{MAX_DAY}: n={r['n']} games on {r['n_dates']} dates "
          f"(candidate calibration: {a.cal}; {r['roster_teams_projected']} teams projected)")
    print(f"   margin MAE production {r['production']:.3f} | candidate {r['candidate']:.3f} | delta {r['delta']:+.4f} "
          f"(95% date-bootstrap {r['delta_ci95'][0]:+.4f} to {r['delta_ci95'][1]:+.4f})")
    v = r["vs_close"]
    if v:
        print(f"   vs closing spread (n={v['n']}): production {v['production']:.3f} | candidate {v['candidate']:.3f} | "
              f"market {v['market']:.3f} (delta {v['delta']:+.4f}, {v['delta_ci95'][0]:+.4f} to {v['delta_ci95'][1]:+.4f})")
    print(f"   check 5 (point estimate < 0): {r['delta'] < 0}")


if __name__ == "__main__":
    main()
