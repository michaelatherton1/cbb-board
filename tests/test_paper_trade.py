"""EXP-013 paper trading: grading, price math and line-move sign conventions (synthetic data)."""
import importlib.util, sys
from pathlib import Path
import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location("paper", Path(__file__).resolve().parents[1] / "experiments/paper/paper_trade.py")
P = importlib.util.module_from_spec(spec); spec.loader.exec_module(P)


def test_profit():
    assert P.profit(-110, "W") == pytest.approx(100 / 110) and P.profit(120, "W") == 1.2
    assert P.profit(-110, "L") == -1.0 and P.profit(-110, "P") == 0.0


def _proj():
    return pd.DataFrame([dict(date="2026-12-01", tipoff="2026-12-01 19:00:00-05:00", game_id=1, away="A", home="H",
                              home_pts=80.0, away_pts=70.0, total=150.0)])


def _board(home_line, total_line):
    rows = [dict(venue=P.BOOK, game_id=1, market="spread", side="home", line=home_line, ask_american=-110),
            dict(venue=P.BOOK, game_id=1, market="spread", side="away", line=-home_line, ask_american=-110),
            dict(venue=P.BOOK, game_id=1, market="total", side="over", line=total_line, ask_american=-105),
            dict(venue=P.BOOK, game_id=1, market="total", side="under", line=total_line, ask_american=-115)]
    return P.dk_lines(pd.DataFrame(rows))


def test_bet_rule_sides_and_thresholds():
    now = pd.Timestamp("2026-12-01T15:00Z")
    res = pd.DataFrame(dict(date_s=["2026-11-30"], total_close=[150.0], pred_total=[148.0], game_id=[9], margin=[0], total=[0], spread_close=[0]))
    rows = P.new_bets("2026-12-01", now, _proj(), _board(-6.5, 147.5), res, "m", set())
    got = {r["market"]: r for r in rows}
    assert got["spread"]["side"] == "home" and got["spread"]["line_at_bet"] == -6.5      # model +10 vs market +6.5
    assert got["total"]["side"] == "over" and got["total"]["model_value"] == 152.0        # 150 + bias 2 vs 147.5
    assert P.new_bets("2026-12-01", now, _proj(), _board(-8.5, 151.5), res, "m", set()) == []   # |d| < 3 both
    late = pd.Timestamp("2026-12-02T00:00Z")                                                 # within 15 min of tip
    assert P.new_bets("2026-12-01", late, _proj(), _board(-6.5, 147.5), res, "m", set()) == []
    assert P.new_bets("2026-12-01", now, _proj(), _board(-6.5, 147.5), res, "m", {"1-spread", "1-total"}) == []


def test_settle_and_move():
    log = pd.DataFrame([dict(bet_id="1-spread", game_id=1, market="spread", side="away", line_at_bet=4.5, price_at_bet=-110,
                             last_line=3.5, outcome=None, tipoff="2026-12-01 19:00:00-05:00"),
                        dict(bet_id="1-total", game_id=1, market="total", side="under", line_at_bet=160.5, price_at_bet=-113,
                             last_line=159.0, outcome=None, tipoff="2026-12-01 19:00:00-05:00")]).reindex(columns=P.COLS)
    log = log.astype({"outcome": "object", "settled_at": "object"})
    res = pd.DataFrame(dict(game_id=[1], margin=[4.0], total=[161.0], spread_close=[-3.5], total_close=[159.0]))
    out = P.settle(log, res, pd.Timestamp("2026-12-02T06:00Z"))
    s, t = out.iloc[0], out.iloc[1]
    assert s.outcome == "W" and s.units == pytest.approx(100 / 110, abs=1e-4)  # away +4.5, lost by 4 -> covers
    assert s.espn_close == 3.5 and P.move_toward(s, s.last_line) == 1.0    # 4.5 -> 3.5: market moved to our side
    assert t.outcome == "L" and t.units == -1.0                            # under 160.5, total 161
    assert P.move_toward(t, 159.0) == 1.5                                  # under: total fell 1.5 toward us
