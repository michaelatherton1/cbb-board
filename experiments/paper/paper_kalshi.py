"""EXP-014c: Kalshi SPREAD paper tracker, simulating an API trading bot. Paper only: it never places orders. It
simulates only trades that could really have been made.

Pre-registered in experiments/LOG.md (EXP-014c, 2026-12-03; replaced EXP-014b, which replaced EXP-014).
Runs every 15 minutes, around the clock, in .github/workflows/kalshi-paper.yml; the log lives on branch paper/kalshi-bot.

1. SIGNAL (first sighting only). Each run reads Kalshi's spread markets LIVE and matches them to the latest model
   projections. For each game that tips 12-36 h from now, evaluate once, at the first run where Kalshi has a usable
   two-sided ladder:
     Kalshi center = the home margin where the ladder's mid prices cross 50% (rungs with bid > 2c, ask < 98c,
       spread <= 15c);
     d = model home margin (latest projections) - Kalshi center;
     |d| >= 3 -> "bet" (primary arm); 2.5 <= |d| < 3 -> "shadow" (secondary arm, reported separately);
     both buy the rung nearest the center, on the model's side (YES or NO).
   Each game is evaluated once, bet or not, so no later, better-looking price is ever cherry-picked.
2. TAKER = an immediate-or-cancel limit order sent EXEC_DELAY seconds after the decision (API latency), at the
   price seen at decision + 1c, for TARGET contracts. Simulated by re-reading Kalshi's live order book and walking
   real resting depth at <= that limit; whatever isn't there is cancelled ("partial" / "missed").
   Also records depth_at_limit: every contract resting at <= the limit (how much size was really there).
   Fee per order = round up to the cent (0.07 x contracts x P x (1 - P)).
3. MAKER = a post-only limit bid 1c above the current best bid on our side, good till canceled with expiration at
   tip (skipped if it would cross: Kalshi rejects post-only orders that cross). It fills only from real trades
   printed AFTER placement in which a taker sold into that price or lower; we are the best bid, so we are first in
   line. Maker fee coefficient 0.0175. Fills are recounted from scratch every check.
   COMBINED (EXP-014c primary) = the taker order, then the unfilled remainder (TARGET - taker fill) rests as that
   maker bid. Taker-only and maker-only (a full TARGET bid) are logged alongside as secondary measures.
4. TRACK the rung's mid at every run until tip (last mid seen before tip = closing proxy); SETTLE from Kalshi's own
   market result.
Writes experiments/paper/kalshi_log.csv, kalshi_summary.md, kalshi_summary.json.
"""
import argparse, json, math, os, sys, time
from datetime import date as Date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cbb"))
KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
UA = {"User-Agent": "cbb-board paper tracker (research; no trading)"}
TEST = "EXP-014c"                                   # earlier rows: EXP-014 (to 2026-12-01 23:30Z), EXP-014b (to 2026-12-03)
THRESH, SHADOW, WIN_LO, WIN_HI = 3.0, 2.5, 12.0, 36.0
TARGET, SLIP = 100, 0.01
EXEC_DELAY = int(os.environ.get("KALSHI_PAPER_DELAY", "10"))
TAKER_C, MAKER_C = 0.07, 0.0175
ACTIVE = ("bet", "shadow")
BIG, BIG_FROM = 4.0, "2026-12-11T22:45:00+00:00"   # EXP-014c sub-test: same orders, gap >= 4, judged only on later games                          # decisions that simulate orders
COLS = ["game_id", "test", "date", "tipoff", "away", "home", "evaluated_at", "hrs_to_tip", "model_margin", "kalshi_center",
        "d", "decision", "ticker", "side", "rung", "seen_bid", "seen_ask", "seen_ask_size",
        "taker_status", "taker_qty", "taker_vwap", "taker_fee", "taker_checked_at", "depth_at_limit",
        "maker_price", "maker_placed_at", "maker_qty", "maker_status",
        "last_mid", "last_seen_at", "result", "taker_pnl", "maker_pnl", "settled_at", "note",
        "cross_qty", "rest_qty", "combo_qty", "combo_cost", "combo_pnl", "maker_checked"]


def fee(coef, qty, p):
    return math.ceil(round(coef * qty * p * (1 - p) * 100, 6)) / 100 if qty > 0 else 0.0


def num(x):
    try:
        v = float(x)
        return None if math.isnan(v) else v
    except (TypeError, ValueError):
        return None


class Kalshi:
    def __init__(self, session=None, base=KALSHI):
        self.s, self.base = session or requests.Session(), base

    def get(self, path, params=None):
        for i in range(3):
            try:
                r = self.s.get(self.base + path, params=params or {}, headers=UA, timeout=20)
                if r.status_code == 200:
                    return r.json()
                if r.status_code not in (429, 500, 502, 503, 504):
                    return None
            except requests.RequestException:
                pass
            time.sleep(2 * (i + 1))
        return None

    def market(self, ticker):
        j = self.get(f"/markets/{ticker}")
        return (j or {}).get("market")

    def book(self, ticker):
        """Resting BIDS on each side as [(price_dollars, qty)], best first; None if unreadable."""
        j = self.get(f"/markets/{ticker}/orderbook", {"depth": 50}) or {}
        ob = j.get("orderbook_fp") or j.get("orderbook") or {}
        out = {}
        for side in ("yes", "no"):
            lv = ob.get(f"{side}_dollars")
            if lv is None and ob.get(side) is not None:
                lv = [[num(p) / 100 if num(p) is not None else None, q] for p, q in ob[side]]
            if lv is None:
                return None
            out[side] = sorted(((num(p), num(q)) for p, q in lv if num(p) is not None and num(q)),
                               key=lambda t: -t[0])
        return out

    def trades(self, ticker, min_ts):
        rows, cursor = [], None
        for _ in range(10):
            p = {"ticker": ticker, "min_ts": int(min_ts), "limit": 1000}
            if cursor:
                p["cursor"] = cursor
            j = self.get("/markets/trades", p) or {}
            for t in j.get("trades") or []:
                dollars = t.get("yes_price_dollars") is not None
                yp = num(t.get("yes_price_dollars") if dollars else t.get("yes_price"))
                np_ = num(t.get("no_price_dollars") if dollars else t.get("no_price"))
                if not dollars and yp is not None and yp > 1:
                    yp, np_ = yp / 100, (np_ / 100 if np_ is not None else None)
                rows.append(dict(ts=pd.Timestamp(t.get("created_time")), yes=yp, no=np_ if np_ is not None else (1 - yp if yp is not None else None),
                                 qty=num(t.get("count_fp") if t.get("count_fp") is not None else t.get("count")) or 0,
                                 taker=t.get("taker_side")))
            cursor = j.get("cursor")
            if not cursor or not j.get("trades"):
                break
        return rows


def ladder(rows):
    """Kalshi spread rows of one game from the board -> list of rungs with home-margin x and P(home margin > x)."""
    out = []
    for r in rows.itertuples():
        if r.ask is None or pd.isna(r.ask) or pd.isna(r.bid):
            continue
        k = -float(r.line)                                   # YES row of team T: "T wins by over k" has line -k
        if k <= 0:
            continue                                         # NO rows carry +k (the other team); use YES rows only
        mid = (r.ask + r.bid) / 2
        ok = r.bid > 0.02 and r.ask < 0.98 and (r.ask - r.bid) <= 0.15
        x, p = (k, mid) if r.side == "home" else (-k, 1 - mid)
        out.append(dict(ticker=r.market_id, team_side=r.side, k=k, x=x, p=p, ok=ok, bid=float(r.bid), ask=float(r.ask),
                        ask_size=num(r.ask_size)))
    return out


def center(rungs):
    g = sorted((r for r in rungs if r["ok"]), key=lambda r: r["x"])
    for a, b in zip(g, g[1:]):
        if a["p"] >= 0.5 >= b["p"] and a["p"] != b["p"]:
            return a["x"] + (a["p"] - 0.5) / (a["p"] - b["p"]) * (b["x"] - a["x"])
    return None


def choose(rungs, c, d):
    """Rung nearest the center; buy YES or NO so the bet wins when the home margin lands on the model's side."""
    r = min((r for r in rungs if r["ok"]), key=lambda r: abs(r["x"] - c))
    want_over = d > 0                                        # want home margin > x
    yes = (r["team_side"] == "home") == want_over            # home rung: YES = over; away rung: YES = under
    seen_ask = r["ask"] if yes else 1 - r["bid"]
    seen_bid = r["bid"] if yes else 1 - r["ask"]
    return r, ("yes" if yes else "no"), seen_bid, seen_ask


def take(api, ticker, side, limit):
    """Immediate-or-cancel buy of up to TARGET contracts of `side` at <= limit, from live resting orders.
    Returns (qty, vwap, how, depth): depth = all contracts resting at <= limit."""
    bk = api.book(ticker)
    if bk is not None:
        opp = bk["no" if side == "yes" else "yes"]           # buying YES hits NO bids at 1 - price, and vice versa
        levels = [(1 - p, q) for p, q in opp]
        how = "orderbook"
    else:
        m = api.market(ticker) or {}
        if side == "yes":
            a, q = num(m.get("yes_ask_dollars")), num(m.get("yes_ask_size_fp"))
        else:
            b, q = num(m.get("yes_bid_dollars")), num(m.get("yes_bid_size_fp"))
            a = 1 - b if b is not None else None
        levels = [(a, q)] if a is not None and q else []
        how = "top-of-book"
    qty = cost = depth = 0.0
    for p, q in sorted(levels):
        if p > limit + 1e-9:
            break
        depth += q
        n = min(q, TARGET - qty)
        if n > 0:
            qty += n; cost += n * p
    return qty, (cost / qty if qty else None), how, depth


def maker_fill(api, row, now):
    """Contracts that real takers sold into our resting bid's price or lower, after placement and before tip.
    Counted from scratch on every call (uncapped); callers cap it at the order size."""
    placed = pd.Timestamp(row.maker_placed_at)
    tip = pd.Timestamp(row.tipoff).tz_convert("UTC")
    got = 0.0
    for t in api.trades(row.ticker, placed.timestamp()):
        if t["ts"] <= placed or t["ts"] >= tip:
            continue
        px = t["yes"] if row.side == "yes" else t["no"]
        sold_to_bid = t["taker"] == ("no" if row.side == "yes" else "yes")    # taker hit the bids on our side
        if px is not None and sold_to_bid and px <= row.maker_price + 1e-9:
            got += t["qty"]
    return got


def set_fills(log, i, cross):
    """Maker-only fill (a full TARGET bid) and the combined order's resting-remainder fill, from one trade count."""
    r = log.loc[i]
    tq = float(num(r.taker_qty) or 0)
    rq = min(max(TARGET - tq, 0), cross)
    log.loc[i, ["cross_qty", "maker_qty", "rest_qty", "combo_qty", "maker_checked"]] = [cross, min(TARGET, cross), rq, tq + rq, "v2"]


def settle_pnl(log, i, res):
    """Taker, maker-only and combined P&L after fees for row i with Kalshi result `res`."""
    r = log.loc[i]; win = res == r.side
    tq = float(num(r.taker_qty) or 0); mq = float(num(r.maker_qty) or 0); rq = float(num(r.rest_qty) or 0)
    tv, mpx = num(r.taker_vwap), num(r.maker_price)
    tp = (tq * ((1 - tv) if win else -tv) - float(num(r.taker_fee) or 0)) if tq else 0.0
    mp = (mq * ((1 - mpx) if win else -mpx) - fee(MAKER_C, mq, mpx)) if mq else 0.0
    rp = (rq * ((1 - mpx) if win else -mpx) - fee(MAKER_C, rq, mpx)) if rq else 0.0
    log.loc[i, ["result", "taker_pnl", "maker_pnl", "combo_qty", "combo_cost", "combo_pnl"]] = [
        res, round(tp, 2), round(mp, 2), tq + rq, round(tq * (tv or 0) + rq * (mpx or 0), 4), round(tp + rp, 2)]


def evaluate(board, proj, log, now, api):
    seen = set(log.game_id.astype(int)) if len(log) else set()
    k = board[(board.venue == "Kalshi") & (board.market == "spread")]
    new = []
    for gid, rows in k.groupby("game_id"):
        gid = int(gid)
        if gid in seen:
            continue
        tip = pd.Timestamp(rows.tipoff.iloc[0]).tz_convert("UTC")
        hrs = (tip - now).total_seconds() / 3600
        if not (WIN_LO <= hrs <= WIN_HI):
            continue
        p = proj[proj.game_id == gid]
        if not len(p):
            continue
        rungs = ladder(rows); c = center(rungs)
        if c is None:
            continue                                          # not yet a usable two-sided ladder: try next run
        g = p.iloc[0]; m = float(g.home_pts - g.away_pts); d = m - c
        rec = dict(game_id=gid, test=TEST, date=str(g.date)[:10], tipoff=str(rows.tipoff.iloc[0]), away=g.away, home=g.home,
                   evaluated_at=now.isoformat(timespec="minutes"), hrs_to_tip=round(hrs, 1), model_margin=round(m, 2),
                   kalshi_center=round(c, 2), d=round(d, 2), decision="no bet")
        if abs(d) >= SHADOW:
            r, side, sb, sa = choose(rungs, c, d)
            rec.update(decision="bet" if abs(d) >= THRESH else "shadow", ticker=r["ticker"], side=side,
                       rung=f"{'home' if r['team_side'] == 'home' else 'away'} wins by over {r['k']:g}", seen_bid=sb,
                       seen_ask=sa, seen_ask_size=r["ask_size"] if side == "yes" else None)
            mp = round(sb + 0.01, 2)
            if mp < sa - 1e-9:
                rec.update(maker_price=mp, maker_placed_at=now.isoformat(timespec="seconds"), maker_qty=0.0, maker_status="resting")
            else:
                rec.update(maker_status="skipped (would cross)")
        new.append(rec)
    bets = [r for r in new if r["decision"] in ACTIVE]
    if bets and EXEC_DELAY:
        time.sleep(EXEC_DELAY)
    for r in bets:
        qty, vwap, how, depth = take(api, r["ticker"], r["side"], round(r["seen_ask"] + SLIP, 2))
        r.update(taker_qty=qty, taker_vwap=round(vwap, 4) if vwap else None, depth_at_limit=depth, rest_qty=0.0, combo_qty=qty,
                 taker_fee=fee(TAKER_C, qty, vwap) if vwap else 0.0,
                 taker_status=("filled" if qty >= TARGET else "partial" if qty > 0 else "missed") + f" ({how})",
                 taker_checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    return new


def latest_build(data, today):
    """Latest slate date <= today with a finished model build (projections + model stamp)."""
    best = None
    for pf in Path(data).glob("projections_*.csv"):
        try:
            d = Date.fromisoformat(pf.stem.split("_", 1)[1])
        except ValueError:
            continue
        if d <= today and (Path(data) / f"model_{d}.json").exists() and (best is None or d > best):
            best = d
    return best


def live_board(proj, season, now, session=None):
    """Kalshi spread rows read LIVE now, matched to the projected games (what a bot would see at this moment)."""
    import venues
    from board import match
    ev = venues.kalshi_events(venues.KALSHI_SERIES["spread"], (now - pd.Timedelta(days=1)).timestamp(), session or requests)
    q = pd.DataFrame(venues.parse_kalshi(ev, "spread"), columns=venues.COLS)
    q = q[pd.to_numeric(q.ask, errors="coerce").notna()]
    if q.empty:
        return pd.DataFrame(columns=["venue", "market"])
    m, _ = match(q, proj.assign(date=pd.to_datetime(proj.date)), season)
    b = m.merge(proj[["game_id", "tipoff"]], on="game_id")
    for c in ("line", "ask", "bid", "ask_size"):
        b[c] = pd.to_numeric(b[c], errors="coerce")
    return b


def update(log, board, now, api):
    log = log.astype({c: "object" for c in ("maker_checked", "result", "maker_status", "note", "settled_at", "last_seen_at")})
    mids = {}
    k = board[(board.venue == "Kalshi") & (board.market == "spread")]
    for r in k.itertuples():
        if r.line < 0 and not pd.isna(r.ask) and not pd.isna(r.bid):          # YES rows
            mids[r.market_id] = (r.ask + r.bid) / 2
    for i, r in log[log.decision.isin(ACTIVE) & log.result.isna()].iterrows():
        tip = pd.Timestamp(r.tipoff).tz_convert("UTC")
        if now < tip and r.ticker in mids:
            ym = mids[r.ticker]
            log.loc[i, ["last_mid", "last_seen_at"]] = [round(ym if r.side == "yes" else 1 - ym, 4), now.isoformat(timespec="minutes")]
        if r.maker_status == "resting":
            try:
                set_fills(log, i, maker_fill(api, r, now))
            except Exception as e:                                             # never break the run
                log.loc[i, "note"] = f"maker check failed: {e}"[:200]
            if now >= tip:
                log.loc[i, "maker_status"] = "closed at tip"
        if now >= tip + pd.Timedelta(hours=3):
            m = api.market(r.ticker) or {}
            res = (m.get("result") or "").lower()
            if res in ("yes", "no"):
                if log.loc[i, "maker_status"] == "resting" or (pd.notna(r.maker_placed_at) and pd.isna(log.loc[i, "maker_checked"])):
                    set_fills(log, i, maker_fill(api, r, now)); log.loc[i, "maker_status"] = "closed at tip"
                elif pd.isna(r.maker_placed_at):
                    log.loc[i, "rest_qty"] = 0.0
                settle_pnl(log, i, res)
                log.loc[i, "settled_at"] = now.isoformat(timespec="minutes")
    # one-time recount of bids settled before the from-scratch fix (2026-12-03): the old check could count a trade twice
    for i, r in log[log.decision.isin(ACTIVE) & log.result.notna() & log.maker_checked.isna()].iterrows():
        try:
            if pd.notna(r.maker_placed_at):
                set_fills(log, i, maker_fill(api, r, now))
                log.loc[i, "maker_checked"] = "v2 (recounted after fix)"
            else:
                log.loc[i, ["rest_qty", "maker_checked"]] = [0.0, "v2 (no bid)"]
            settle_pnl(log, i, r.result)
        except Exception as e:
            log.loc[i, "note"] = f"maker recount failed: {e}"[:200]
    return log


def arm(b):
    """Taker and maker results of one set of simulated orders."""
    s = b[b.result.notna()]
    lines, st = [], dict(orders=int(len(b)), settled=int(len(s)))
    kinds = [("combined", "combo_qty", "combo_pnl", None), ("taker", "taker_qty", "taker_pnl", "taker_vwap"),
             ("maker-only", "maker_qty", "maker_pnl", "maker_price")]
    for kind, q, pnl, px in kinds:
        f = s[pd.to_numeric(s[q], errors="coerce").fillna(0) > 0]
        contracts = f[q].astype(float).sum()
        per = f[pnl].astype(float) / f[q].astype(float) if len(f) else pd.Series(dtype=float)
        ci = 1.96 * per.std(ddof=1) / math.sqrt(len(per)) if len(per) > 1 else float("nan")
        filled_any = (pd.to_numeric(b[q], errors="coerce").fillna(0) > 0).mean() if len(b) else float("nan")
        rate = f"filled on {filled_any:.0%} of orders" if len(b) else "no orders yet"
        line = f"- {kind}: {len(f)} settled orders with fills, {contracts:.0f} contracts; {rate}"
        if len(f):
            rng = (f"95% CI {per.mean() - ci:+.3f} to {per.mean() + ci:+.3f}" if len(per) >= 10
                   else f"95% CI shown from 10 settled orders; only {len(per)} so far, too few to judge")
            staked = f.combo_cost.astype(float).sum() if px is None else (f[q].astype(float) * f[px].astype(float)).sum()
            line += (f"; P&L {f[pnl].astype(float).sum():+.2f} $ on {staked:.2f} $ staked; "
                     f"per contract {per.mean():+.3f} $ ({rng}); win {(f.result == f.side).mean():.0%}")
        lines.append(line)
        st[kind] = dict(bets=int(len(f)), contracts=float(contracts), pnl=round(float(f[pnl].astype(float).sum()), 2) if len(f) else 0.0,
                        per_contract=round(float(per.mean()), 4) if len(per) else None)
    dep = pd.to_numeric(b.depth_at_limit, errors="coerce").dropna()
    if len(dep):
        lines.append(f"- contracts resting at <= our limit when the order went in: median {dep.median():.0f}, under {TARGET} on {(dep < TARGET).mean():.0%} of orders")
    mv = (pd.to_numeric(b.last_mid, errors="coerce") - pd.to_numeric(b.seen_ask, errors="coerce")).dropna()
    lines.append(f"- Kalshi price of the bet side, seen ask -> last mid before tip: {mv.mean():+.3f} $ (n {len(mv)})" if len(mv) else "- Kalshi price move: none yet")
    return lines, st


def summary(log, now):
    new = log[log.test == TEST]; old = log[log.test == "EXP-014b"]
    lines = [f"# EXP-014c Kalshi spread paper tracker, API bot simulation (paper only) - updated {now:%Y-%m-%d %H:%M} UTC", "",
             f"Checks Kalshi every 15 minutes, around the clock. Games evaluated once at first sighting 12-36 h before tip: {len(new)}.",
             f"Combined order (primary), sent {EXEC_DELAY} s after deciding: immediate-or-cancel at the seen ask + 1c, filled only from",
             "real resting depth; any remainder rests as a post-only bid 1c above the best bid, filled only by real later trades, until tip.",
             "Taker-only and maker-only (a full 100-contract bid) are shown for comparison. Pre-registered: EXP-014c in experiments/LOG.md.", ""]
    st = dict(updated=now.isoformat(timespec="minutes"), evaluated=int(len(new)))
    big = new[(new.decision == "bet") & (pd.to_numeric(new.d, errors="coerce").abs() >= BIG) &
              (pd.to_datetime(new.evaluated_at, utc=True, errors="coerce") >= pd.Timestamp(BIG_FROM))]
    for key, title, b in [("primary", f"Primary: |model - Kalshi| >= {THRESH:g}", new[new.decision == "bet"]),
                          ("big", f"Sub-test (pre-registered Dec 11): gap >= {BIG:g}, games evaluated from {BIG_FROM[:16]}Z", big),
                          ("shadow", f"Shadow: {SHADOW:g} <= |model - Kalshi| < {THRESH:g} (reported separately)", new[new.decision == "shadow"]),
                          ("exp014b", f"EXP-014b, closed Dec 3 (hourly checks): gap >= {THRESH:g}", old[old.decision == "bet"]),
                          ("exp014b_shadow", f"EXP-014b, closed Dec 3: gap {SHADOW:g}-{THRESH:g}", old[old.decision == "shadow"]),
                          ("exp014", "EXP-014, closed Dec 1 (90 s manual delay)", log[(log.test == "EXP-014") & (log.decision == "bet")])]:
        if key.startswith("exp014") and not len(b):
            continue
        ls, s = arm(b)
        lines += [f"## {title}: {len(b)} orders", *ls, ""]
        st[key] = s
    st["bets"] = st["primary"]["orders"]
    st["combined"], st["taker"], st["maker"] = st["primary"]["combined"], st["primary"]["taker"], st["primary"]["maker-only"]
    return "\n".join(lines) + "\n", st


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--now", default=None)
    ap.add_argument("--out", default=str(ROOT / "experiments" / "paper"))
    ap.add_argument("--data", default=str(ROOT / "data" / "out"))
    a = ap.parse_args()
    now = pd.Timestamp(a.now) if a.now else pd.Timestamp(datetime.now(timezone.utc))
    now = now.tz_convert("UTC") if now.tzinfo else now.tz_localize("UTC")
    out, data = Path(a.out), Path(a.data); out.mkdir(parents=True, exist_ok=True)
    logf = out / "kalshi_log.csv"
    log = pd.read_csv(logf) if logf.exists() else pd.DataFrame(columns=COLS)
    log = log.reindex(columns=COLS).astype({c: "object" for c in ["test", "result", "settled_at", "maker_status", "note", "last_seen_at", "taker_status"]})
    log["test"] = log.test.fillna("EXP-014")                                 # rows from before the API switch
    log = log.astype({"maker_checked": "object"})
    api = Kalshi()
    today = now.tz_convert("America/New_York").date()
    asof = latest_build(data, today)
    board = pd.DataFrame(columns=["venue", "market"])
    if asof is None:
        print(f"kalshi paper: no finished model build on or before {today}")
    else:
        proj = pd.read_csv(data / f"projections_{asof}.csv")
        try:
            board = live_board(proj, asof.year + 1 if asof.month >= 7 else asof.year, now, api.s)
        except Exception as e:                                                # Kalshi or matching down: retry next run
            print(f"kalshi paper: live Kalshi read failed ({e}); nothing evaluated this run")
        if len(board):
            new = evaluate(board, proj, log, now, api)
            if new:
                log = pd.concat([log, pd.DataFrame(new).reindex(columns=COLS)], ignore_index=True)
            print(f"kalshi paper: model build {asof}; {board.game_id.nunique()} games on Kalshi; evaluated {len(new)} new games, "
                  f"{sum(r['decision'] == 'bet' for r in new)} bets, {sum(r['decision'] == 'shadow' for r in new)} shadow")
    log = update(log, board, now, api)
    log.reindex(columns=COLS).to_csv(logf, index=False)
    text, st = summary(log, now)
    (out / "kalshi_summary.md").write_text(text); (out / "kalshi_summary.json").write_text(json.dumps(st, indent=1))
    print(text)


if __name__ == "__main__":
    main()
