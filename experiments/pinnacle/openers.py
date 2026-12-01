"""EXP-007: opening and closing main lines per game from the OddsPapi pull (out/<tag>/snaps_*.parquet).

    python experiments/pinnacle/openers.py --tag s2027 --fixtures experiments/pinnacle/fixtures_2027.csv \
        --out experiments/pinnacle/lines_2027.csv

Per book (pinnacle, draftkings) and market type (spreads, totals):
  opener = at the book's first quote for that market type (first snapshots within OPEN_WINDOW_MIN minutes of it),
           the line whose two prices are closest to even (|1/p1 - 1/p2| smallest), ties to the larger limit.
  close  = among each line's last active pre-start snapshot, using lines quoted within CLOSE_WINDOW_MIN minutes of the
           book's latest pre-start quote, the line closest to even.
Spreads are converted to the home team's line (negative = home favored, the ESPN convention used in data/lines_*).
"""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd

OPEN_WINDOW_MIN = 10
CLOSE_WINDOW_MIN = 60


def main_line(snap, mtype):
    """snap: one row per (marketId, outcome) with handicap, outcome, price, limit. Returns (handicap, imbalance)."""
    if mtype == "spreads":
        a, b = "1", "2"
    else:
        a, b = "Over", "Under"
    p = snap.pivot_table(index="handicap", columns="outcome", values="price", aggfunc="last")
    lim = snap.pivot_table(index="handicap", columns="outcome", values="limit", aggfunc="last")
    if a not in p or b not in p:
        return np.nan, np.nan
    p = p[[a, b]].dropna()
    if p.empty:
        return np.nan, np.nan
    imb = (1 / p[a] - 1 / p[b]).abs()
    minlim = lim.reindex(p.index)[[c for c in (a, b) if c in lim]].min(axis=1).fillna(0) if len(lim) else 0
    order = pd.DataFrame(dict(imb=imb.round(4), lim=-minlim)).sort_values(["imb", "lim"])
    h = order.index[0]
    return float(h), float(imb.loc[h])


def lines_for(g, mtype, start):
    g = g[g.mtype == mtype]
    if g.empty:
        return {}
    g = g.assign(t=pd.to_datetime(g.createdAt, utc=True))
    first = g.sort_values("t").groupby(["marketId", "outcomeId"]).head(1)
    t0 = first.t.min()
    op = first[first.t <= t0 + pd.Timedelta(minutes=OPEN_WINDOW_MIN)]
    h_open, imb_open = main_line(op, mtype)
    pre = g[(g.t < start) & g.active.fillna(False).astype(bool)]
    last = pre.sort_values("t").groupby(["marketId", "outcomeId"]).tail(1)
    h_close = imb_close = np.nan
    if len(last):
        last = last[last.t >= last.t.max() - pd.Timedelta(minutes=CLOSE_WINDOW_MIN)]
        h_close, imb_close = main_line(last, mtype)
    return dict(open=h_open, open_imb=imb_open, open_time=t0, close=h_close, close_imb=imb_close)


def build(tag_dir, fixtures):
    fm = pd.read_csv(fixtures)
    snaps = pd.concat([pd.read_parquet(p) for p in sorted(Path(tag_dir).glob("snaps_*.parquet"))], ignore_index=True)
    snaps["outcome"] = snaps.outcome.astype(str)
    rows = []
    for fid, g in snaps.groupby("fixtureId"):
        f = fm[fm.fixtureId == fid]
        if f.empty:
            continue
        f = f.iloc[0]
        start = pd.Timestamp(f.startTime)
        row = dict(game_id=int(f.game_id), fixtureId=fid, startTime=f.startTime, p1_is_home=bool(f.p1_is_home))
        for book, gb in g.groupby("book"):
            pre = {"pinnacle": "pin", "draftkings": "dkop"}.get(book, book)
            s, t = lines_for(gb, "spreads", start), lines_for(gb, "totals", start)
            sign = 1 if f.p1_is_home else -1          # handicap is participant1's line
            if s:
                row[f"{pre}_spread_open"] = sign * s["open"]
                row[f"{pre}_spread_close"] = sign * s["close"]
                row[f"{pre}_spread_open_imb"] = s["open_imb"]
                row[f"{pre}_open_time"] = s["open_time"]
                row[f"{pre}_open_hours_before"] = (start - s["open_time"]).total_seconds() / 3600
            if t:
                row[f"{pre}_total_open"], row[f"{pre}_total_close"] = t["open"], t["close"]
                row[f"{pre}_total_open_imb"] = t["open_imb"]
        rows.append(row)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="s2027")
    ap.add_argument("--fixtures", default=str(Path(__file__).parent / "fixtures_2027.csv"))
    ap.add_argument("--out", default=str(Path(__file__).parent / "lines_2027.csv"))
    a = ap.parse_args()
    d = build(Path(__file__).parent / "out" / a.tag, a.fixtures)
    d.to_csv(a.out, index=False)
    print(f"{len(d)} games -> {a.out}")
    print(d.drop(columns=[c for c in d if c.endswith("_time")]).describe().T.round(2).to_string())
