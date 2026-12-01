"""EXP-014 Kalshi paper tracker: ladder center, side choice, realistic taker fills and trade-based maker fills (mocked API)."""
import importlib.util
from pathlib import Path
import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location("pk", Path(__file__).resolve().parents[1] / "experiments/paper/paper_kalshi.py")
K = importlib.util.module_from_spec(spec); spec.loader.exec_module(K)
K.EXEC_DELAY = 0


class FakeAPI:
    def __init__(self, book=None, market=None, trades=()):
        self._book, self._market, self._trades = book, market or {}, list(trades)

    def book(self, t):
        return self._book

    def market(self, t):
        return self._market

    def trades(self, t, min_ts):
        return self._trades


def board_rows(game_id=1, tip="2026-12-03 19:00:00-05:00"):
    # Home team H favored ~ -6: YES rows "H wins by over k" (side home, line -k) and "A wins by over k" (side away)
    rows = []
    for k, mid in [(1.5, 0.80), (4.5, 0.62), (7.5, 0.42), (10.5, 0.25)]:
        rows.append(dict(venue="Kalshi", market="spread", game_id=game_id, tipoff=tip, side="home", line=-k,
                         ask=mid + 0.02, bid=mid - 0.02, ask_size=200, market_id=f"T-H{k}"))
    rows.append(dict(venue="Kalshi", market="spread", game_id=game_id, tipoff=tip, side="away", line=-1.5,
                     ask=0.13, bid=0.09, ask_size=100, market_id="T-A1.5"))
    return pd.DataFrame(rows)


def test_fee_rounds_up_per_order():
    assert K.fee(0.07, 100, 0.5) == 1.75 and K.fee(0.07, 1, 0.5) == 0.02 and K.fee(0.07, 0, 0.5) == 0.0


def test_center_and_choice():
    rungs = K.ladder(board_rows())
    c = K.center(rungs)
    assert 6.0 < c < 6.5                                   # home margin where P crosses 50% (between 4.5 and 7.5)
    r, side, sb, sa = K.choose(rungs, c, d=+4)            # model likes home more -> want margin > x
    assert r["k"] == 7.5 and side == "yes" and sa == pytest.approx(0.44)
    r, side, sb, sa = K.choose(rungs, c, d=-4)            # model likes home less -> NO on the home rung
    assert side == "no" and sa == pytest.approx(1 - 0.40)


def test_taker_only_fills_real_depth_within_limit():
    book = {"yes": [(0.40, 30)], "no": [(0.56, 40), (0.555, 100), (0.50, 500)]}   # bids; YES asks = 1 - NO bids
    qty, vwap, how = K.take(FakeAPI(book=book), "T", "yes", limit=0.45)
    assert how == "orderbook" and qty == 100 and vwap == pytest.approx((40 * 0.44 + 60 * 0.445) / 100)
    qty, vwap, _ = K.take(FakeAPI(book={"yes": [], "no": [(0.50, 500)]}), "T", "yes", limit=0.45)
    assert qty == 0 and vwap is None                        # price moved: the edge is gone -> missed
    qty, vwap, how = K.take(FakeAPI(book=None, market={"yes_bid_dollars": "0.40", "yes_bid_size_fp": "25"}), "T", "no", limit=0.61)
    assert how == "top-of-book" and qty == 25 and vwap == pytest.approx(0.60)


def test_maker_fills_only_from_later_crossing_trades():
    row = pd.Series(dict(ticker="T", side="yes", maker_price=0.41, maker_qty=0.0, maker_placed_at="2026-12-02T15:00:00+00:00",
                         tipoff="2026-12-03 19:00:00-05:00"))
    ts = lambda s: pd.Timestamp(s)
    trades = [dict(ts=ts("2026-12-02T14:00Z"), yes=0.40, no=0.60, qty=50, taker="no"),   # before placement: ignored
              dict(ts=ts("2026-12-02T16:00Z"), yes=0.42, no=0.58, qty=50, taker="no"),   # above our bid: ignored
              dict(ts=ts("2026-12-02T17:00Z"), yes=0.41, no=0.59, qty=30, taker="yes"),  # a buyer, not a seller: ignored
              dict(ts=ts("2026-12-02T18:00Z"), yes=0.41, no=0.59, qty=60, taker="no"),   # seller at our price: fills
              dict(ts=ts("2026-12-04T01:00Z"), yes=0.30, no=0.70, qty=500, taker="no")]  # after tip (Dec 4 00:00Z): ignored
    assert K.maker_fill(FakeAPI(trades=trades), row, ts("2026-12-03T12:00Z")) == 60


def test_evaluate_once_window_and_settle(tmp_path):
    now = pd.Timestamp("2026-12-02T15:00Z")                 # 29 h before the 00:00Z tip
    proj = pd.DataFrame([dict(game_id=1, date="2026-12-03", away="A", home="H", home_pts=80.0, away_pts=70.0)])  # model +10
    api = FakeAPI(book={"yes": [(0.40, 300)], "no": [(0.56, 300)]})
    log = pd.DataFrame(columns=K.COLS)
    new = K.evaluate(board_rows(), proj, log, now, api)
    assert len(new) == 1 and new[0]["decision"] == "bet" and new[0]["side"] == "yes" and new[0]["taker_qty"] == 100
    log = pd.concat([log, pd.DataFrame(new).reindex(columns=K.COLS)], ignore_index=True)
    assert K.evaluate(board_rows(), proj, log, now, api) == []             # never re-evaluated
    far = K.evaluate(board_rows(tip="2026-12-05 19:00:00-05:00"), proj.assign(game_id=1), pd.DataFrame(columns=K.COLS), now, api)
    assert far == []                                                       # outside the 12-36 h window
    log = log.astype({c: "object" for c in ["result", "settled_at", "maker_status", "note", "last_seen_at", "taker_status"]})
    settled = K.update(log, pd.DataFrame(columns=["venue", "market"]), pd.Timestamp("2026-12-04T04:00Z"),
                       FakeAPI(market={"result": "yes"}, trades=[]))
    r = settled.iloc[0]
    assert r.result == "yes" and r.taker_pnl == pytest.approx(100 * (1 - 0.44) - K.fee(0.07, 100, 0.44))
