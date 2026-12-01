"""EXP-013: live PAPER trading of the model's disagreements with DraftKings (no real bets are ever placed).

Pre-registered in experiments/LOG.md (EXP-013). Runs after the dashboard build in every hourly workflow run:
  1. BET: on the first run where today's model stamp, today's projections and DraftKings' main lines for today's games
     all exist, every game that tips more than 15 minutes later gets at most one paper bet per market:
       spread: d = model home margin - DK home margin; |d| >= 3 -> 1 unit on the model's side at DK's line and price.
       total:  d = (model total + season-to-date bias) - DK total; |d| >= 3 -> over/under at DK's line and price.
               bias = mean(total_close - pred_total) over this season's graded games before today (leak-free).
  2. TRACK: until tip, later runs record DK's latest line and price for the side bet (the last one is the
     "last seen before tip" closing proxy).
  3. SETTLE: once results_games.csv has the final score, grade at the logged price (1 unit risked).
Writes experiments/paper/paper_log.csv (one row per bet) and paper_summary.md. Never touches the dashboard.

Usage: python experiments/paper/paper_trade.py [--date YYYY-MM-DD] [--now ISO] [--out DIR] [--data DIR]
"""
import argparse, json, math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
THRESH = 3.0
MIN_LEAD = timedelta(minutes=15)
BOOK = "DraftKings Sportsbook"
COLS = ["bet_id", "date", "game_id", "tipoff", "away", "home", "market", "side", "pick", "model_value", "edge_pts",
        "line_at_bet", "price_at_bet", "bet_at", "model", "last_line", "last_price", "last_seen_at", "n_seen",
        "espn_close", "final", "outcome", "units", "settled_at"]


def profit(price, outcome):
    if outcome == "P":
        return 0.0
    if outcome == "L":
        return -1.0
    return price / 100.0 if price > 0 else 100.0 / abs(price)


def dk_lines(board):
    """{(game_id, market, side): (line, american price)} for DraftKings' main spread/total lines."""
    b = board[(board.venue == BOOK) & board.market.isin(["spread", "total"])]
    return {(int(r.game_id), r.market, r.side): (float(r.line), float(r.ask_american)) for r in b.itertuples()
            if pd.notna(r.line) and pd.notna(r.ask_american)}


def total_bias(results, asof):
    r = results[(results.date_s < str(asof)) & results.total_close.notna() & results.pred_total.notna()]
    return float((r.total_close - r.pred_total).mean()) if len(r) else 0.0


def new_bets(asof, now, proj, lines, results, model_name, have):
    out = []
    bias = total_bias(results, asof)
    for g in proj.itertuples():
        tip = pd.Timestamp(g.tipoff)
        if str(g.date) != str(asof) or tip.tz_convert("UTC") <= now + MIN_LEAD:
            continue
        gid = int(g.game_id)
        # spread: model home margin vs DK home margin
        h = lines.get((gid, "spread", "home")); a = lines.get((gid, "spread", "away"))
        if f"{gid}-spread" not in have and (h or a):
            home_line = h[0] if h else -a[0]
            d = (g.home_pts - g.away_pts) + home_line          # model margin - market margin (market margin = -home_line)
            if abs(d) >= THRESH:
                side = "home" if d > 0 else "away"
                q = h if side == "home" else a
                if q:
                    team = g.home if side == "home" else g.away
                    out.append(dict(bet_id=f"{gid}-spread", market="spread", side=side, pick=f"{team} {q[0]:+g}",
                                    model_value=round(g.home_pts - g.away_pts, 2), edge_pts=round(abs(d), 2),
                                    line_at_bet=q[0], price_at_bet=q[1], g=g))
        o = lines.get((gid, "total", "over")); u = lines.get((gid, "total", "under"))
        if f"{gid}-total" not in have and (o or u):
            line = (o or u)[0]
            adj = g.total + bias
            d = adj - line
            if abs(d) >= THRESH:
                side = "over" if d > 0 else "under"
                q = o if side == "over" else u
                if q:
                    out.append(dict(bet_id=f"{gid}-total", market="total", side=side, pick=f"{side.title()} {q[0]:g}",
                                    model_value=round(adj, 2), edge_pts=round(abs(d), 2),
                                    line_at_bet=q[0], price_at_bet=q[1], g=g))
    rows = []
    for b in out:
        g = b.pop("g")
        rows.append(dict(b, date=str(asof), game_id=int(g.game_id), tipoff=str(g.tipoff), away=g.away, home=g.home,
                         bet_at=now.isoformat(timespec="minutes"), model=model_name, last_line=b["line_at_bet"],
                         last_price=b["price_at_bet"], last_seen_at=now.isoformat(timespec="minutes"), n_seen=1))
    return rows


def track(log, now, lines):
    for i, r in log[log.outcome.isna()].iterrows():
        if pd.Timestamp(r.tipoff).tz_convert("UTC") <= now:
            continue
        q = lines.get((int(r.game_id), r.market, r.side))
        if q:
            log.loc[i, ["last_line", "last_price", "last_seen_at"]] = [q[0], q[1], now.isoformat(timespec="minutes")]
            log.loc[i, "n_seen"] = int(log.loc[i, "n_seen"]) + 1
    return log


def settle(log, results, now):
    res = results.drop_duplicates("game_id").set_index("game_id")
    for i, r in log[log.outcome.isna()].iterrows():
        gid = int(r.game_id)
        if gid not in res.index or pd.isna(res.loc[gid, "margin"]):
            continue
        g = res.loc[gid]
        if r.market == "spread":
            m = g.margin if r.side == "home" else -g.margin
            x = m + r.line_at_bet
            log.loc[i, "final"] = float(g.margin)
            if pd.notna(g.spread_close):
                log.loc[i, "espn_close"] = float(g.spread_close) if r.side == "home" else -float(g.spread_close)
        else:
            x = (g.total - r.line_at_bet) * (1 if r.side == "over" else -1)
            log.loc[i, "final"] = float(g.total)
            if pd.notna(g.total_close):
                log.loc[i, "espn_close"] = float(g.total_close)
        outcome = "W" if x > 0 else "L" if x < 0 else "P"
        log.loc[i, ["outcome", "units", "settled_at"]] = [outcome, round(profit(r.price_at_bet, outcome), 4),
                                                          now.isoformat(timespec="minutes")]
    return log


def move_toward(r, line):
    """Points the line moved toward the bet from line_at_bet to `line` (positive = market came our way)."""
    if pd.isna(line):
        return np.nan
    if r.market == "spread":
        return r.line_at_bet - line          # our side's handicap shrank -> market moved to our side
    return (line - r.line_at_bet) * (1 if r.side == "over" else -1)


def summary(log, asof):
    lines = [f"# EXP-013 paper trading (DraftKings, 1 unit per bet, paper only) - updated {asof}", "",
             "Pre-registered rule and stop: see EXP-013 in experiments/LOG.md. Primary metric: line move toward the model",
             "(bet line -> last DK line seen before tip). Secondary: record and ROI at the logged prices.", ""]
    stats = {}
    for mkt in ["spread", "total"]:
        d = log[log.market == mkt]
        if not len(d):
            lines.append(f"## {mkt}: no bets yet"); continue
        mv = d.apply(lambda r: move_toward(r, r.last_line), axis=1).dropna()
        s = d[d.outcome.notna()]
        w, l, p = (s.outcome == "W").sum(), (s.outcome == "L").sum(), (s.outcome == "P").sum()
        units = s.units.sum()
        ci = 1.96 * mv.std(ddof=1) / math.sqrt(len(mv)) if len(mv) > 1 else float("nan")
        espn = s.apply(lambda r: move_toward(r, r.espn_close), axis=1).dropna()
        lines += [f"## {mkt}: {len(d)} bets ({len(s)} settled)",
                  f"- Line move toward the model by the last DK line seen: mean {mv.mean():+.2f} pts (95% CI {mv.mean()-ci:+.2f} to {mv.mean()+ci:+.2f}), "
                  f"moved toward {(mv > 0).mean():.0%}, away {(mv < 0).mean():.0%}, unchanged {(mv == 0).mean():.0%}",
                  f"- Vs the ESPN/DK closing line (settled bets): mean {espn.mean():+.2f} pts (n {len(espn)})" if len(espn) else "- Vs the ESPN/DK closing line: none yet",
                  f"- Record {w}-{l}-{p}, units {units:+.2f}, ROI {units / max(len(s) - p, 1):+.1%} per unit risked" if len(s) else "- Record: none settled yet",
                  ""]
        stats[mkt] = dict(bets=len(d), settled=len(s), w=int(w), l=int(l), p=int(p), units=round(float(units), 2),
                          move_mean=round(float(mv.mean()), 3) if len(mv) else None)
    return "\n".join(lines) + "\n", stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=str(datetime.now(ZoneInfo("America/New_York")).date()))
    ap.add_argument("--now", default=None)
    ap.add_argument("--out", default=str(ROOT / "experiments" / "paper"))
    ap.add_argument("--data", default=str(ROOT / "data" / "out"))
    a = ap.parse_args()
    now = pd.Timestamp(a.now) if a.now else pd.Timestamp(datetime.now(timezone.utc))
    now = now.tz_convert("UTC") if now.tzinfo else now.tz_localize("UTC")
    out, data = Path(a.out), Path(a.data)
    out.mkdir(parents=True, exist_ok=True)
    logf = out / "paper_log.csv"
    log = pd.read_csv(logf) if logf.exists() else pd.DataFrame(columns=COLS)
    log = log.astype({"outcome": "object", "settled_at": "object"})
    results = pd.read_csv(data / "results_games.csv") if (data / "results_games.csv").exists() else pd.DataFrame(
        columns=["game_id", "date_s", "margin", "total", "pred_total", "total_close", "spread_close"])
    board_f, proj_f, stamp_f = data / f"board_{a.date}.csv", data / f"projections_{a.date}.csv", data / f"model_{a.date}.json"
    lines = dk_lines(pd.read_csv(board_f)) if board_f.exists() else {}
    if stamp_f.exists() and proj_f.exists() and lines:
        stamp = json.loads(stamp_f.read_text())
        pr = stamp.get("prior") or {}
        model_name = f"{pr.get('name', 'production')}{'+luck' if pr.get('luck_w') else ''} (built {stamp.get('built')})"
        rows = new_bets(a.date, now, pd.read_csv(proj_f), lines, results, model_name, set(log.bet_id))
        if rows:
            log = pd.concat([log, pd.DataFrame(rows).reindex(columns=COLS)], ignore_index=True)
        print(f"paper: {len(rows)} new bets for {a.date}")
    else:
        print(f"paper: no bets placed (stamp {stamp_f.exists()}, projections {proj_f.exists()}, DK lines {len(lines)})")
    log = track(log, now, lines)
    log = settle(log, results, now)
    log.reindex(columns=COLS).to_csv(logf, index=False)
    text, stats = summary(log, a.date)
    (out / "paper_summary.md").write_text(text)
    (out / "paper_summary.json").write_text(json.dumps(dict(updated=now.isoformat(timespec="minutes"), **stats), indent=1))
    print(text)


if __name__ == "__main__":
    main()
