"""EXP-007: monthly re-check of EXP-002 - does the model add information to the opening line yet?

    python experiments/blend_check.py [--season 2027] [--results data/out/results_games.csv] [--no-fetch]

Uses the Record tab's pre-game model lines (data/out/results_games.csv: pred_margin / pred_total, rated the morning of
each game) and RAW opening lines from the ESPN mirror (cbb/fetch_lines.py -> data/lines_<season>.parquet; raw opens
are home-perspective; don't use attach_lines' opens, which take neutral-site signs from the closing moneyline).

For each days-into-season bucket it finds the weight w on the model that minimizes MAE vs the actual result for
    blend = w * model + (1 - w) * opening line
with a by-date bootstrap range. Pre-registered rule (set before any of these runs): EXP-002 is worth re-opening
(a one-shot holdout test on 2026, the only holdout season with opening lines) when a bucket with >= 300 games has
best w >= 0.15 AND its bootstrap 80% range excludes 0. Appends a dated section to experiments/blend_check.md.
"""
import argparse, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "cbb"))
DATA = ROOT / "data"
BUCKETS = [(0, 14), (15, 30), (31, 60), (61, 90), (91, 999)]
W = np.round(np.arange(0, 1.0001, 0.05), 2)
DROPPED = {}                     # games dropped by the 2026-12-01 cleaning rule (Pinnacle book only)


def best_w(actual, model, line):
    maes = [np.abs(actual - (w * model + (1 - w) * line)).mean() for w in W]
    i = int(np.argmin(maes))
    return W[i], maes[i]


def boot_range(d, col_a, col_m, col_l, n=300, seed=0):
    rng = np.random.default_rng(seed)
    dates = d.day.unique()
    ws = []
    for _ in range(n):
        s = d[d.day.isin(rng.choice(dates, len(dates)))]
        ws.append(best_w(s[col_a].to_numpy(), s[col_m].to_numpy(), s[col_l].to_numpy())[0])
    return np.quantile(ws, 0.1), np.quantile(ws, 0.9)


def pinnacle_lines(season):
    """Pinnacle (and OddsPapi-DraftKings) opening lines from experiments/pinnacle/openers.py (amendment 2026-12-01)."""
    p = ROOT / "experiments" / "pinnacle" / f"lines_{season}.csv"
    return pd.read_csv(p) if p.exists() else None


def data_checks(season, results):
    """Pre-specified checks from the 2026-12-01 amendment: Pinnacle coverage of graded games, and whether OddsPapi's
    first DraftKings quote matches the ESPN DraftKings opener (is OddsPapi's first quote a true opener?)."""
    pin = pinnacle_lines(season)
    if pin is None:
        return None
    r = pd.read_csv(results)
    r = r[r.season == season] if "season" in r else r
    graded = r.dropna(subset=["margin", "pred_margin"])
    raw = pd.read_parquet(DATA / f"lines_{season}.parquet")[["game_id", "spread_open", "total_open"]]
    cov = graded.game_id.isin(pin.dropna(subset=["pin_spread_open"]).game_id).mean()
    m = pin.merge(raw, on="game_id").dropna(subset=["dkop_spread_open", "spread_open"])
    diff = (m.dkop_spread_open - m.spread_open).abs()
    hrs = pin.pin_open_hours_before.dropna() if "pin_open_hours_before" in pin else pd.Series(dtype=float)
    dk_hrs = pin.dkop_open_hours_before.dropna() if "dkop_open_hours_before" in pin else pd.Series(dtype=float)
    return dict(graded=len(graded), coverage=cov, dk_games=len(m), dk_med_abs=diff.median(), dk_within_half=(diff <= 0.5).mean(),
                pin_hours=hrs.median(), dk_hours=dk_hrs.median(),
                opener_ok=bool(len(m) and diff.median() <= 0.5 and (diff <= 0.5).mean() >= 0.8))


def check(season, results, fetch=True, book="dk"):
    if fetch:
        import prep, fetch_lines
        prep.download([season], force_current=season)
        fetch_lines.run(season)
    r = pd.read_csv(results)
    r = r[r.season == season] if "season" in r else r
    raw = pd.read_parquet(DATA / f"lines_{season}.parquet")[["game_id", "spread_open", "total_open", "spread_close", "total_close"]]
    if book == "pinnacle":   # amendment 2026-12-01: Pinnacle's opener replaces DraftKings'; close stays ESPN-DK (context)
        pin = pinnacle_lines(season)
        raw = raw.drop(columns=["spread_open", "total_open"]).merge(pin, on="game_id", how="right")
        # addendum 2026-12-01: drop mis-mapped markets (Pinnacle close far from the ESPN-DK close)
        bad_s = (raw.pin_spread_close - raw.spread_close).abs() > 6
        bad_t = (raw.pin_total_close - raw.total_close).abs() > 8
        raw.loc[bad_s, "pin_spread_open"] = np.nan
        raw.loc[bad_t, "pin_total_open"] = np.nan
        DROPPED.update(spread=int(bad_s.sum()), total=int(bad_t.sum()))
        raw = raw[["game_id", "pin_spread_open", "pin_total_open", "spread_close", "total_close"]] \
            .rename(columns={"pin_spread_open": "spread_open", "pin_total_open": "total_open"})
    d = r[["game_id", "day", "margin", "total", "pred_margin", "pred_total"]].merge(raw, on="game_id")
    d = d.dropna(subset=["margin", "pred_margin", "spread_open"])
    d["open_m"], d["close_m"] = -d.spread_open, -d.spread_close
    rows = []
    for lo, hi in BUCKETS + [(0, 999)]:
        b = d[d.day.between(lo, hi)]
        if len(b) < 50:
            continue
        w, mae = best_w(b.margin.to_numpy(), b.pred_margin.to_numpy(), b.open_m.to_numpy())
        q10, q90 = boot_range(b, "margin", "pred_margin", "open_m")
        rows.append(dict(days=f"{lo}-{hi}" if hi < 999 else (f"{lo}+" if lo else "all"), games=len(b),
                         model=np.abs(b.margin - b.pred_margin).mean(), open=np.abs(b.margin - b.open_m).mean(),
                         close=np.abs(b.margin - b.close_m).mean() if b.close_m.notna().any() else np.nan,   # games with a DK close
                         best_w=w, blend=mae, w_80pct=f"{q10:.2f}-{q90:.2f}",
                         # the "all" row is shown for context but is not a bucket under the rule
                         signal=bool((lo, hi) != (0, 999) and len(b) >= 300 and w >= 0.15 and q10 > 0)))
    tab = pd.DataFrame(rows)
    t = d.dropna(subset=["total", "pred_total", "total_open"])
    tw, tm = best_w(t.total.to_numpy(), t.pred_total.to_numpy(), t.total_open.to_numpy())
    totals = dict(games=len(t), model=np.abs(t.total - t.pred_total).mean(), open=np.abs(t.total - t.total_open).mean(),
                  best_w=tw, blend=tm)
    return tab, totals, d.day.max()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=2027)
    ap.add_argument("--results", default=str(DATA / "out" / "results_games.csv"))
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "experiments" / "blend_check.md"))
    ap.add_argument("--book", choices=["auto", "pinnacle", "dk"], default="auto",
                    help="opening line the rule uses; auto = Pinnacle when experiments/pinnacle/lines_<season>.csv "
                         "exists (amendment 2026-12-01), else DraftKings")
    a = ap.parse_args()
    book = a.book if a.book != "auto" else ("pinnacle" if pinnacle_lines(a.season) is not None else "dk")
    now = datetime.now(ZoneInfo("America/Chicago")).strftime("%Y-%m-%d %H:%M CT")
    tab, totals, maxday = check(a.season, a.results, fetch=not a.no_fetch, book=book)
    reopen = bool(tab.signal.any()) if len(tab) else False
    name = {"pinnacle": "Pinnacle opener (OddsPapi)", "dk": "DraftKings opener (ESPN)"}[book]
    md = [f"\n## {now}: season {a.season}, through day {maxday}\n",
          f"Margin MAE vs result by days into season, benchmark = **{name}** (w = weight on the model; 0 = opening "
          f"line only; close = DraftKings close via ESPN, context only):\n",
          tab.round(3).to_markdown(index=False), "",
          f"Totals: {totals['games']} games, model {totals['model']:.3f} | open {totals['open']:.3f} | "
          f"best w {totals['best_w']:.2f} -> {totals['blend']:.3f}", ""]
    if book == "pinnacle":
        dk_tab, dk_tot, _ = check(a.season, a.results, fetch=False, book="dk")
        c = data_checks(a.season, a.results)
        md += ["For continuity, the same table against the DraftKings opener (ESPN; all games with a DK opener):\n",
               dk_tab.round(3).to_markdown(index=False), "",
               f"Totals vs DK opener: {dk_tot['games']} games, model {dk_tot['model']:.3f} | open {dk_tot['open']:.3f} | "
               f"best w {dk_tot['best_w']:.2f} -> {dk_tot['blend']:.3f}", "",
               f"Data checks: Pinnacle opener for {c['coverage']:.1%} of {c['graded']} graded games"
               f"{' (below 80%: verdict provisional)' if c['coverage'] < 0.8 else ''}. "
               f"OddsPapi's first DraftKings quote vs the ESPN DraftKings opener ({c['dk_games']} games): median |diff| "
               f"{c['dk_med_abs']:.2f} pts, within 0.5 pts in {c['dk_within_half']:.0%}"
               f"{'' if c['opener_ok'] else ' -> OddsPapi first quotes may not be true openers'}. "
               f"Median first quote before tip: Pinnacle {c['pin_hours']:.1f} h, DraftKings (OddsPapi) {c['dk_hours']:.1f} h. "
               f"Dropped as mis-mapped (Pinnacle close > 6 pts / 8 pts from the DK close): {DROPPED.get('spread', 0)} spreads, "
               f"{DROPPED.get('total', 0)} totals.", ""]
    md += [f"**Re-open EXP-002? {'YES' if reopen else 'no'}** (benchmark: {name}; rule: a bucket with >= 300 games, "
           f"best w >= 0.15, 80% range excluding 0)\n"]
    text = "\n".join(md)
    print(text)
    p = Path(a.out)
    if not p.exists():
        p.write_text("# EXP-007: monthly opening-line re-check\n\nSee experiments/blend_check.py for the method and "
                     "the pre-registered rule.\n")
    with open(p, "a") as f:
        f.write(text)


if __name__ == "__main__":
    main()
