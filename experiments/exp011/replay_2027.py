"""EXP-011 live-season replay (report only): EXP-010a + luck (luck_w 0.5) vs EXP-010a. Run ONCE, by the lead, after
run_holdout.py.

    python experiments/exp011/replay_2027.py --holdout-label <label> [--season 2027] [--cal own|prod] [--fetch-lines]

Walk-forward exactly as cbb/results.py replays the season: games = prep.load_all(2010..season),
walk_forward(games, [season], prior.params(choice), start=2010, roster=prior.make_roster(choice, games, season)),
i.e. the EXP-010a production path (frozen projection history, this season's projection from data/cbbd_live,
lam_eff 8) with luck_w 0 (baseline) and 0.5 (candidate), same frozen settings as the holdout.
Calibration --cal own (default): each model's fit_calibration on ALL 2012-2026 seasons of its holdout backtest
(data/backtest_<label>_base.parquet, data/backtest_<label>.parquet), i.e. what production would run after a merge
(prior.py calibrate / calibrate --luck). --cal prod: EXP-010a's production calibration (prior_config "calibration",
data/calibration_projection.json) for both.
Reports the whole season, games from --start (default 2026-11-03, the pre-registration's wording; the season's first
D-I games are Nov 1-2), days 0-30, by week, totals and vs the closing spread, each with a date-bootstrap interval.
Writes experiments/results/<label>_replay_<season>.json. Does not touch data/out.
"""
import argparse, importlib.util, json, sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cbb"))
import prep  # noqa: E402
import prior  # noqa: E402
from model import walk_forward  # noqa: E402
from backtest import apply_calibration, attach_lines, fit_calibration  # noqa: E402


def _sibling(name):
    """experiments/exp011/<name>.py by path (experiments/exp010a has modules with the same names)."""
    spec = importlib.util.spec_from_file_location(f"exp011_{name}", Path(__file__).resolve().parent / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RH = _sibling("run_holdout")

DATA = prep.DATA
OUT = ROOT / "experiments" / "results"


def replay(games, season, luck_w, cal, roster_season=None):
    """Calibrated walk-forward predictions for every D-I game of `season` (results.replay with luck_w and cal)."""
    ch = RH.choice(luck_w)
    roster = prior.make_roster(ch, games, roster_season or season)
    pred, _ = walk_forward(games, [season], prior.params(ch), start=prior.CHAIN_START, roster=roster)
    if roster.cache.get(season) is None:
        raise RuntimeError(f"no {season} projection (CBBD roster rows for this season's teams?)")
    return apply_calibration(pred, cal)


def own_calibration(label, season, data=DATA):
    hist = pd.read_parquet(Path(data) / f"backtest_{label}.parquet")
    assert hist.season.max() < season, "calibration must come from seasons before the replayed one"
    return fit_calibration(hist)


def compare(base, cand, season, start=None):
    m = RH.paired(base, cand, [season])
    out = dict(first_date=str(m.date.min().date()), through=str(m.date.max().date()), n_dates=int(m.date.nunique()),
               all=RH._slice(m), days0_30=RH._slice(m[m.day <= 30]),
               by_week={int(w): dict(n=int(len(g)), base=float(g.eb.mean()), cand=float(g.ec.mean()),
                                     delta=float(g.dlt.mean())) for w, g in m.groupby(m.day // 7)})
    if start is not None:
        out["from_start"] = dict(start=str(pd.Timestamp(start).date()), **RH._slice(m[m.date >= pd.Timestamp(start)]))
    mk = m[m.spread_close.notna()] if "spread_close" in m else m.iloc[:0]
    out["vs_close"] = dict(n=int(len(mk)), base=float(mk.eb.mean()), cand=float(mk.ec.mean()),
                           market=float((mk.margin + mk.spread_close).abs().mean()), delta=float(mk.dlt.mean()),
                           delta_ci95=RH.date_bootstrap(mk)) if len(mk) else None
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--holdout-label", required=True, help="label used for run_holdout.py (data/backtest_<label>*.parquet)")
    ap.add_argument("--season", type=int, default=2027)
    ap.add_argument("--start", default="2026-11-03")
    ap.add_argument("--cal", choices=["own", "prod"], default="own")
    ap.add_argument("--fetch-lines", action="store_true", help="fetch missing closing lines first (as results.py)")
    a = ap.parse_args(argv)
    s = a.season
    if a.cal == "own":
        for lab in (a.holdout_label, f"{a.holdout_label}_base"):
            if not (DATA / f"backtest_{lab}.parquet").exists():
                sys.exit(f"data/backtest_{lab}.parquet not found: run experiments/exp011/run_holdout.py "
                         f"{a.holdout_label} first (or use --cal prod)")
        cal_b, cal_c = own_calibration(f"{a.holdout_label}_base", s), own_calibration(a.holdout_label, s)
    else:
        cal_b = cal_c = json.loads((DATA / prior.load_config()["calibration"]).read_text())

    games = prep.load_all(range(prior.CHAIN_START, s + 1))           # as results.main
    base = replay(games, s, 0.0, cal_b)
    cand = replay(games, s, RH.LUCK_W, cal_c)
    if a.fetch_lines:
        import results
        print("lines fetched:", results.update_lines(s, base.game_id))
    base, cand = attach_lines(base), attach_lines(cand)

    r = compare(base, cand, s, a.start)
    r.update(season=s, luck_w=RH.LUCK_W, cal=a.cal, cal_base=cal_b, cal_cand=cal_c, holdout_label=a.holdout_label)
    OUT.mkdir(exist_ok=True)
    (OUT / f"{a.holdout_label}_replay_{s}.json").write_text(json.dumps(r, indent=1, default=float))
    print(f"{s} replay {r['first_date']} to {r['through']} ({r['n_dates']} dates; calibration: {a.cal})")
    rows = [("whole season", r["all"]), ("days 0-30", r["days0_30"])]
    if "from_start" in r:
        rows.insert(1, (f"from {r['from_start']['start']}", r["from_start"]))
    for name, x in rows:
        if x["n"]:
            print(f"   {name:16s} n={x['n']:5d} margin MAE EXP-010a {x['base']:.3f} | +luck {x['cand']:.3f} | "
                  f"delta {x['delta']:+.4f} ({x['delta_ci95'][0]:+.4f} to {x['delta_ci95'][1]:+.4f}); "
                  f"total {x['total_base']:.3f} -> {x['total_cand']:.3f}")
    for w, x in r["by_week"].items():
        print(f"   week {w}: n={x['n']:4d} delta {x['delta']:+.4f}")
    v = r["vs_close"]
    if v:
        print(f"   vs closing spread (n={v['n']}): EXP-010a {v['base']:.3f} | +luck {v['cand']:.3f} | market {v['market']:.3f} "
              f"(delta {v['delta']:+.4f}, {v['delta_ci95'][0]:+.4f} to {v['delta_ci95'][1]:+.4f})")
    return r


if __name__ == "__main__":
    main()
