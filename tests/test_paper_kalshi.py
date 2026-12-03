"""EXP-014/014b/014c Kalshi paper tracker: ladder center, side choice, realistic taker fills and trade-based maker fills (mocked API)."""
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
    qty, vwap, how, depth = K.take(FakeAPI(book=book), "T", "yes", limit=0.45)
    assert how == "orderbook" and qty == 100 and vwap == pytest.approx((40 * 0.44 + 60 * 0.445) / 100)
    assert depth == 140                                     # all size resting at <= 45c (the 50c ask is beyond the limit)
    qty, vwap, _, depth = K.take(FakeAPI(book={"yes": [], "no": [(0.50, 500)]}), "T", "yes", limit=0.45)
    assert qty == 0 and vwap is None and depth == 0         # price moved: the edge is gone -> missed (IOC cancels)
    qty, vwap, how, _ = K.take(FakeAPI(book=None, market={"yes_bid_dollars": "0.40", "yes_bid_size_fp": "25"}), "T", "no", limit=0.61)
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
    assert r.combo_qty == 100 and r.rest_qty == 0 and r.combo_pnl == pytest.approx(r.taker_pnl)   # taker filled it all


def test_shadow_arm_and_test_tag():
    now = pd.Timestamp("2026-12-02T15:00Z")
    rungs = K.ladder(board_rows()); c = K.center(rungs)
    api = FakeAPI(book={"yes": [(0.40, 300)], "no": [(0.56, 300)]})
    for margin, want in [(c + 2.7, "shadow"), (c + 3.2, "bet"), (c + 2.3, "no bet"), (c - 2.7, "shadow")]:
        proj = pd.DataFrame([dict(game_id=1, date="2026-12-03", away="A", home="H", home_pts=70.0 + margin, away_pts=70.0)])
        new = K.evaluate(board_rows(), proj, pd.DataFrame(columns=K.COLS), now, api)
        assert new[0]["decision"] == want and new[0]["test"] == K.TEST
        if want != "no bet":                                  # shadow orders are simulated exactly like bets
            assert new[0]["taker_qty"] > 0 and new[0]["depth_at_limit"] > 0 and new[0]["maker_status"] in ("resting", "skipped (would cross)")
        else:
            assert "taker_qty" not in new[0]


def test_summary_splits_arms():
    rows = [dict(game_id=1, test="EXP-014", decision="bet", side="no", taker_qty=100, taker_vwap=0.51, taker_pnl=47.25, maker_qty=0,
                 combo_qty=100, combo_cost=51.0, combo_pnl=47.25, result="no", seen_ask=0.51, last_mid=0.5),
            dict(game_id=5, test="EXP-014b", decision="bet", side="no", taker_qty=100, taker_vwap=0.49, taker_pnl=49.25, maker_qty=0,
                 combo_qty=100, combo_cost=49.0, combo_pnl=49.25, result="no", seen_ask=0.49),
            dict(game_id=2, test=K.TEST, decision="bet", side="yes", taker_qty=100, taker_vwap=0.40, taker_pnl=-41.68, maker_qty=0,
                 combo_qty=100, combo_cost=40.0, combo_pnl=-41.68, result="no", seen_ask=0.40, depth_at_limit=250),
            dict(game_id=3, test=K.TEST, decision="shadow", side="yes", taker_qty=50, taker_vwap=0.50, taker_pnl=23.12, maker_qty=0,
                 combo_qty=50, combo_cost=25.0, combo_pnl=23.12, result="yes", seen_ask=0.50, depth_at_limit=50),
            dict(game_id=4, test=K.TEST, decision="no bet")]
    text, st = K.summary(pd.DataFrame(rows).reindex(columns=K.COLS), pd.Timestamp("2026-12-05T00:00Z"))
    assert st["evaluated"] == 3 and st["bets"] == 1 and st["primary"]["combined"]["pnl"] == -41.68
    assert st["shadow"]["taker"]["pnl"] == 23.12 and st["exp014"]["taker"]["pnl"] == 47.25 and st["exp014b"]["combined"]["pnl"] == 49.25
    assert st["combined"] == st["primary"]["combined"] and st["taker"] == st["primary"]["taker"]
    assert "Shadow" in text and "EXP-014b, closed Dec 3" in text and "EXP-014, closed Dec 1" in text


def _bid_row(**kw):
    r = dict(game_id=9, test=K.TEST, decision="bet", ticker="T", side="yes", tipoff="2026-12-03 19:00:00-05:00",
             seen_ask=0.54, taker_qty=42.0, taker_vwap=0.544, taker_fee=K.fee(0.07, 42, 0.544), maker_price=0.48,
             maker_placed_at="2026-12-02T23:00:10+00:00", maker_qty=0.0, maker_status="resting")
    r.update(kw)
    return pd.DataFrame([r]).reindex(columns=K.COLS)


CROSS = [dict(ts=pd.Timestamp("2026-12-03T02:00Z"), yes=0.48, no=0.52, qty=30, taker="no"),
         dict(ts=pd.Timestamp("2026-12-03T05:00Z"), yes=0.47, no=0.53, qty=45, taker="no")]   # 75 contracts sold into our 48c bid


def test_maker_fill_is_counted_from_scratch_every_check():
    log, api = _bid_row(), FakeAPI(trades=CROSS)
    for h in ("2026-12-03T10:00Z", "2026-12-03T14:00Z", "2026-12-03T18:00Z"):     # repeated checks must not add the same trades again
        log = K.update(log, pd.DataFrame(columns=["venue", "market"]), pd.Timestamp(h), api)
    r = log.iloc[0]
    assert r.cross_qty == 75 and r.maker_qty == 75 and r.rest_qty == 58         # maker-only 75 of 100; remainder of 58 fully filled
    assert r.combo_qty == 100 and pd.isna(r.result)                            # combined size known before settlement


def test_combined_order_takes_then_rests_remainder():
    log = K.update(_bid_row(), pd.DataFrame(columns=["venue", "market"]), pd.Timestamp("2026-12-04T04:00Z"),
                   FakeAPI(market={"result": "yes"}, trades=CROSS))
    r = log.iloc[0]
    taker = 42 * (1 - 0.544) - K.fee(0.07, 42, 0.544)
    rest = 58 * (1 - 0.48) - K.fee(0.0175, 58, 0.48)
    assert r.maker_status == "closed at tip" and r.combo_qty == 100
    assert r.combo_pnl == pytest.approx(round(taker + rest, 2)) and r.combo_cost == pytest.approx(42 * 0.544 + 58 * 0.48)
    assert r.maker_pnl == pytest.approx(round(75 * (1 - 0.48) - K.fee(0.0175, 75, 0.48), 2))


def test_old_settled_bids_are_recounted_once():
    log = _bid_row(maker_qty=100.0, maker_status="closed at tip", result="no", maker_pnl=-48.44, taker_pnl=-23.0,
                   settled_at="2026-12-04T04:00")                                  # inflated by the old cumulative count
    api = FakeAPI(trades=CROSS)
    log = K.update(log, pd.DataFrame(columns=["venue", "market"]), pd.Timestamp("2026-12-04T06:00Z"), api)
    r = log.iloc[0]
    assert r.maker_qty == 75 and r.maker_checked == "v2 (recounted after fix)"
    assert r.maker_pnl == pytest.approx(round(-75 * 0.48 - K.fee(0.0175, 75, 0.48), 2)) and r.combo_qty == 100
    api._trades = CROSS * 3                                                        # a later check must not recount again
    log = K.update(log, pd.DataFrame(columns=["venue", "market"]), pd.Timestamp("2026-12-04T07:00Z"), api)
    assert log.iloc[0].maker_qty == 75


def test_latest_build_uses_newest_finished_build(tmp_path):
    for d in ("2026-12-01", "2026-12-02", "2026-12-03"):
        (tmp_path / f"projections_{d}.csv").write_text("x\n")
    (tmp_path / "model_2026-12-01.json").write_text("{}")
    (tmp_path / "model_2026-12-03.json").write_text("{}")
    from datetime import date
    assert K.latest_build(tmp_path, date(2026, 12, 2)) == date(2026, 12, 1)    # Dec 2 build not finished; Dec 3 is in the future
    assert K.latest_build(tmp_path, date(2026, 12, 3)) == date(2026, 12, 3)
    assert K.latest_build(tmp_path, date(2026, 11, 30)) is None
