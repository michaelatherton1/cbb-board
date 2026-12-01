"""EXP-014: Kalshi SPREAD paper tracker. Paper only: it never places orders. It simulates only trades that could
really have been made.

Pre-registered in experiments/LOG.md (EXP-014). Runs after the dashboard build in every hourly workflow run.

1. SIGNAL (first sighting only). For each matched game whose Kalshi spread ladder is on the dashboard and that tips
   12-36 h from now, evaluate once, at the first run where Kalshi has a usable two-sided ladder:
     Kalshi center = the home margin where the ladder's mid prices cross 50% (rungs with bid > 2c, ask < 98c,
       spread <= 15c);
     d = model home margin (today's projections) - Kalshi center;
     |d| >= 3 -> candidate: the rung nearest the center, on the model's side (YES or NO).
   Each game is evaluated once, bet or not, so no later, better-looking price is ever cherry-picked.
2. TAKER, realistic. Wait EXEC_DELAY seconds (time to act), then re-read the live market (and its order book when
   readable). Buy up to TARGET contracts only at prices <= the price seen at decision + 1c, walking real resting
   depth. If nothing is left at that limit, it is "missed" (the edge was gone or the size was fake).
   Fee per order = round up to the cent (0.07 x contracts x P x (1 - P)).
3. MAKER, realistic. Rest a bid 1c above the current best bid on our side (only if that doesn't cross the ask), for
   TARGET contracts. It fills only from real trades printed AFTER placement in which a taker sold into that price
   or lower; we are the best bid, so we are first in line. Cancel at tip. Maker fee coefficient 0.0175.
4. TRACK the rung's mid at every run until tip (last mid seen before tip = closing proxy); SETTLE from Kalshi's own
   market result.
Writes experiments/paper/kalshi_log.csv, kalshi_summary.md, kalshi_summary.json.
"""
import argparse, json, math, os, sys, time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cbb"))
KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
UA = {"User-Agent": "cbb-board paper tracker (research; no trading)"}
THRESH, WIN_LO, WIN_HI = 3.0, 12.0, 36.0
TARGET, SLIP = 100, 0.01
EXEC_DELAY = int(os.environ.get("KALSHI_PAPER_DELAY", "90"))
TAKER_C, MAKER_C = 0.07, 0.0175
COLS = ["game_id", "date", "tipoff", "away", "home", "evaluated_at", "hrs_to_tip", "model_margin", "kalshi_center",
        "d", "decision", "ticker", "side", "rung", "seen_bid", "seen_ask", "seen_ask_size",
        "taker_status", "taker_qty", "taker_vwap", "taker_fee", "taker_checked_at",
        "maker_price", "maker_placed_at", "maker_qty", "maker_status",
        "last_mid", "last_seen_at", "result", "taker_pnl", "maker_pnl", "settled_at", "note"]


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
    """Buy up to TARGET contracts of `side` at <= limit from live resting orders. Returns (qty, vwap, how)."""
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
    qty = cost = 0.0
    for p, q in sorted(levels):
        if p > limit + 1e-9 or qty >= TARGET:
            break
        n = min(q, TARGET - qty); qty += n; cost += n * p
    return qty, (cost / qty if qty else None), how


def maker_fill(api, row, now):
    """Fill the resting bid from real trades after placement: takers selling our side at <= our price."""
    placed = pd.Timestamp(row.maker_placed_at)
    tip = pd.Timestamp(row.tipoff).tz_convert("UTC")
    got = float(row.maker_qty or 0)
    for t in api.trades(row.ticker, placed.timestamp()):
        if t["ts"] <= placed or t["ts"] >= tip:
            continue
        px = t["yes"] if row.side == "yes" else t["no"]
        sold_to_bid = t["taker"] == ("no" if row.side == "yes" else "yes")    # taker hit the bids on our side
        if px is not None and sold_to_bid and px <= row.maker_price + 1e-9:
            got = min(TARGET, got + t["qty"])
    return got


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
        rec = dict(game_id=gid, date=str(g.date), tipoff=str(rows.tipoff.iloc[0]), away=g.away, home=g.home,
                   evaluated_at=now.isoformat(timespec="minutes"), hrs_to_tip=round(hrs, 1), model_margin=round(m, 2),
                   kalshi_center=round(c, 2), d=round(d, 2), decision="no bet")
        if abs(d) >= THRESH:
            r, side, sb, sa = choose(rungs, c, d)
            rec.update(decision="bet", ticker=r["ticker"], side=side,
                       rung=f"{'home' if r['team_side'] == 'home' else 'away'} wins by over {r['k']:g}", seen_bid=sb,
                       seen_ask=sa, seen_ask_size=r["ask_size"] if side == "yes" else None)
            mp = round(sb + 0.01, 2)
            if mp < sa - 1e-9:
                rec.update(maker_price=mp, maker_placed_at=now.isoformat(timespec="seconds"), maker_qty=0.0, maker_status="resting")
            else:
                rec.update(maker_status="skipped (would cross)")
        new.append(rec)
    bets = [r for r in new if r["decision"] == "bet"]
    if bets and EXEC_DELAY:
        time.sleep(EXEC_DELAY)
    for r in bets:
        qty, vwap, how = take(api, r["ticker"], r["side"], round(r["seen_ask"] + SLIP, 2))
        r.update(taker_qty=qty, taker_vwap=round(vwap, 4) if vwap else None,
                 taker_fee=fee(TAKER_C, qty, vwap) if vwap else 0.0,
                 taker_status=("filled" if qty >= TARGET else "partial" if qty > 0 else "missed") + f" ({how})",
                 taker_checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    return new


def update(log, board, now, api):
    mids = {}
    k = board[(board.venue == "Kalshi") & (board.market == "spread")]
    for r in k.itertuples():
        if r.line < 0 and not pd.isna(r.ask) and not pd.isna(r.bid):          # YES rows
            mids[r.market_id] = (r.ask + r.bid) / 2
    for i, r in log[(log.decision == "bet") & log.result.isna()].iterrows():
        tip = pd.Timestamp(r.tipoff).tz_convert("UTC")
        if now < tip and r.ticker in mids:
            ym = mids[r.ticker]
            log.loc[i, ["last_mid", "last_seen_at"]] = [round(ym if r.side == "yes" else 1 - ym, 4), now.isoformat(timespec="minutes")]
        if r.maker_status == "resting":
            try:
                log.loc[i, "maker_qty"] = maker_fill(api, r, now)
            except Exception as e:                                             # never break the run
                log.loc[i, "note"] = f"maker check failed: {e}"[:200]
            if now >= tip:
                log.loc[i, "maker_status"] = "closed at tip"
        if now >= tip + pd.Timedelta(hours=3):
            m = api.market(r.ticker) or {}
            res = (m.get("result") or "").lower()
            if res in ("yes", "no"):
                win = res == r.side
                if r.maker_status == "resting":
                    log.loc[i, "maker_qty"] = maker_fill(api, r, now); log.loc[i, "maker_status"] = "closed at tip"
                tq, mq = float(r.taker_qty or 0), float(log.loc[i, "maker_qty"] or 0)
                tp = (tq * ((1 - r.taker_vwap) if win else -r.taker_vwap) - r.taker_fee) if tq else 0.0
                mp = (mq * ((1 - r.maker_price) if win else -r.maker_price) - fee(MAKER_C, mq, r.maker_price)) if mq else 0.0
                log.loc[i, ["result", "taker_pnl", "maker_pnl", "settled_at"]] = [res, round(tp, 2), round(mp, 2), now.isoformat(timespec="minutes")]
    return log


def summary(log, now):
    b = log[log.decision == "bet"]; s = b[b.result.notna()]
    ev = len(log)
    lines = [f"# EXP-014 Kalshi spread paper tracker (paper only) - updated {now:%Y-%m-%d %H:%M} UTC", "",
             f"Games evaluated at first sighting (12-36 h before tip): {ev}; bets (|model - Kalshi| >= 3): {len(b)}.",
             "Taker = re-read live depth after a 90 s delay, fill only at <= the seen ask + 1c. Maker = rest a bid 1c above",
             "the best bid; filled only by real later trades crossing it. Pre-registered rule and stop: EXP-014 in LOG.md.", ""]
    st = {}
    for kind, q, pnl, px in [("taker", "taker_qty", "taker_pnl", "taker_vwap"), ("maker", "maker_qty", "maker_pnl", "maker_price")]:
        f = s[s[q].fillna(0) > 0]
        contracts = f[q].sum()
        per = f[pnl] / f[q] if len(f) else pd.Series(dtype=float)
        ci = 1.96 * per.std(ddof=1) / math.sqrt(len(per)) if len(per) > 1 else float("nan")
        filled_any = (b[q].fillna(0) > 0).mean() if len(b) else float("nan")
        lines.append(f"## {kind}: {len(f)} settled bets with fills, {contracts:.0f} contracts, fill rate {filled_any:.0%} of bets")
        if len(f):
            lines.append(f"- P&L {f[pnl].sum():+.2f} $ on {(f[q] * f[px]).sum():.2f} $ staked; per contract (bet-weighted) "
                         f"{per.mean():+.3f} $ (95% CI {per.mean() - ci:+.3f} to {per.mean() + ci:+.3f}); win {(f.result == f.side).mean():.0%}")
        lines.append("")
        st[kind] = dict(bets=int(len(f)), contracts=float(contracts), pnl=round(float(f[pnl].sum()), 2) if len(f) else 0.0,
                        per_contract=round(float(per.mean()), 4) if len(per) else None)
    mv = (b.last_mid - b.seen_ask).dropna()
    lines.append(f"Kalshi price of the bet side, seen ask -> last mid before tip: {mv.mean():+.3f} $ (n {len(mv)})" if len(mv) else "Kalshi price move: none yet")
    return "\n".join(lines) + "\n", dict(updated=now.isoformat(timespec="minutes"), evaluated=ev, bets=int(len(b)), **st)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=str(datetime.now(ZoneInfo("America/New_York")).date()))
    ap.add_argument("--now", default=None)
    ap.add_argument("--out", default=str(ROOT / "experiments" / "paper"))
    ap.add_argument("--data", default=str(ROOT / "data" / "out"))
    a = ap.parse_args()
    now = pd.Timestamp(a.now) if a.now else pd.Timestamp(datetime.now(timezone.utc))
    now = now.tz_convert("UTC") if now.tzinfo else now.tz_localize("UTC")
    out, data = Path(a.out), Path(a.data); out.mkdir(parents=True, exist_ok=True)
    logf = out / "kalshi_log.csv"
    log = pd.read_csv(logf) if logf.exists() else pd.DataFrame(columns=COLS)
    log = log.reindex(columns=COLS).astype({c: "object" for c in ["result", "settled_at", "maker_status", "note", "last_seen_at", "taker_status"]})
    api = Kalshi()
    bf, pf, sf = data / f"board_{a.date}.csv", data / f"projections_{a.date}.csv", data / f"model_{a.date}.json"
    if bf.exists() and pf.exists() and sf.exists():
        board = pd.read_csv(bf)
        new = evaluate(board, pd.read_csv(pf), log, now, api)
        if new:
            log = pd.concat([log, pd.DataFrame(new).reindex(columns=COLS)], ignore_index=True)
        print(f"kalshi paper: evaluated {len(new)} new games, {sum(r['decision'] == 'bet' for r in new)} bets")
        log = update(log, board, now, api)
    else:
        print(f"kalshi paper: missing inputs (board {bf.exists()}, projections {pf.exists()}, stamp {sf.exists()})")
        log = update(log, pd.DataFrame(columns=["venue", "market"]), now, api)
    log.reindex(columns=COLS).to_csv(logf, index=False)
    text, st = summary(log, now)
    (out / "kalshi_summary.md").write_text(text); (out / "kalshi_summary.json").write_text(json.dumps(st, indent=1))
    print(text)


if __name__ == "__main__":
    main()
