"""EXP-010a production wiring: prior choice / fallback (cbb/prior.py), CBBD fetch plan (cbb/cbbd_fetch.py), v2 freshman
name matching, the schedule conference map, the frozen history, and parity of the live paths with the candidate.

Synthetic tests run anywhere. Data tests need data/*.parquet (games, sched, team_box, player_box), the full CBBD pull
($CBBD_DIR or data/cbbd) and the committed data/cbbd_live + data/projection_frozen.json; they skip without them.
Parity: daily.py / results.py on 2027 (the live season, no tuning) must equal replay_2027's candidate path
(fresh ProjPrior on the full CBBD pull, walk_forward from 2010, lam_eff 8, own calibration) with the production
name matching for the live season.
"""
import json, sys
from datetime import date
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cbb"))
sys.path.insert(0, str(ROOT / "experiments" / "exp010a"))
import projection as PJ  # noqa: E402
import prior  # noqa: E402
import cbbd_fetch as CF  # noqa: E402
import daily, results, webpage  # noqa: E402,E401  (imported at collection: test_board.py later swaps requests.Session)

DATA = PJ.DATA
CBBD_FULL = PJ.default_cbbd_dir()


# ------------------------------------------------------------------ v2 name matching (synthetic)
@pytest.mark.parametrize("a,b,ok", [
    ("cam", "cameron", True), ("ant", "anthony", True), ("mike", "michael", True), ("tj", "terry", True),
    ("lat", "lattimore", True), ("rakeem", "rahkeem", True), ("zach", "zack", True), ("nic", "nicolas", True),
    ("chris", "devon", False), ("ben", "nic", False), ("larry", "keon", False), ("alex", "brett", False),
    ("tre", "malek", False), ("eric", "ethan", False), ("jo", "jordan", False)])
def test_first_compatible(a, b, ok):
    assert PJ.first_compatible(a, b) is ok


def test_last_compatible():
    t = PJ.name_tokens
    assert PJ.last_compatible(t("Dreylan Creasy"), t("Dreylan Creasy-Quirindoongo"))
    assert PJ.last_compatible(t("Reese Dixon-Waters"), t("Reese Waters"))
    assert PJ.last_compatible(t("Vince Hunter"), t("Vince Shamar Hunter"))
    assert PJ.last_compatible(t("Maurice Vassell"), t("Maurice Vassel"))
    assert not PJ.last_compatible(t("Greg Tribe"), t("Greg Trier"))           # short names need an exact match
    assert not PJ.last_compatible(t("Cher"), t("Cher Smith"))                 # one token is not a full name
    assert PJ.name_tokens("Ant Brown Jr.") == ["ant", "brown"] and PJ.name_tokens("Na'jai Hines") == ["najai", "hines"]
    assert PJ.canon_key(t("Cam Johnson")) == PJ.canon_key(t("Cameron Johnson"))


def _fixture():
    # ESPN team ids 100, 200, 300 (300 not D-I in `teams`); CBBD 10 -> 100, 20 -> 200, 30 -> 300; season 2027
    ro = pd.DataFrame([
        # tid, aid, name, startSeason, height
        (100, 1, "Ant Brown Jr.", 2027, 75), (100, 2, "Cameron Lomax", 2027, 73), (100, 3, "Chris Lee", 2026, 80),
        (100, 9, "DeVon Walker", 2027, 78),
        (200, 4, "Cole Cloer", 2027, 80), (200, 5, "Sam Fleming", 2027, 79), (200, 6, "Jordan Baker", 2027, 76),
        (200, 7, "Tall Guy", 2027, 70),
        (300, 8, "Unique Name", 2027, 77), (100, 11, "Jordan Baker", 2026, 76), (200, 12, "Linked Kid", 2027, 77),
    ], columns=["tid", "aid", "name", "startSeason", "height"]).assign(team_season=2027)
    ro = pd.concat([ro, pd.DataFrame([(100, 13, "Old Timer", 2026, 77)], columns=["tid", "aid", "name", "startSeason", "height"])
                    .assign(team_season=2026)], ignore_index=True)
    ro["tid"], ro["aid"] = ro.tid.astype(float), ro.aid.astype(float)
    rec = pd.DataFrame([
        # year, name, committed CBBD id, heightInches, aid
        (2026, "Anthony Brown", 10, 73, np.nan),      # B: Ant ~ Anthony, suffix dropped
        (2026, "Cam Lomax", 10, 72, np.nan),          # B (canonical Cam == Cameron)
        (2026, "Chris Lee", 10, 80, np.nan),          # A: exact name on the committed team (v1 rule, no first-year test)
        (2026, "Cole Cloer", 99, 79, np.nan),         # C: committed elsewhere (not on that roster) -> unique first-year
        (2026, "Sam Fleming", np.nan, 79, np.nan),    # C: no committed team
        (2026, "Jordan Baker", np.nan, 74, np.nan),   # two Jordan Bakers on rosters -> no match
        (2026, "Tall Guy", np.nan, 80, np.nan),       # height 80 vs 70 -> no match
        (2026, "Unique Name", np.nan, 77, np.nan),    # only on a non-D-I roster -> no match
        (2026, "Chris Walker", 10, 82, np.nan),       # 'Chris' is not 'DeVon' -> no match
        (2026, "Linked Kid", 20, 77, 12.0),           # already linked: kept
        (2026, "Linked Kid Two", np.nan, 77, np.nan),
        (2025, "Old Timer", 10, 77, np.nan),          # older class: never matched against the 2027 roster
    ], columns=["year", "name", "committedTo_id", "heightInches", "aid"])
    return ro, rec, {10: 100.0, 20: 200.0, 30: 300.0}


def test_name_match_v2_fixture():
    ro, rec, cb2espn = _fixture()
    st = {}
    out = PJ.name_match(rec, ro, cb2espn, 2027, st, version="v2", teams=[100, 200])
    got = dict(zip(out.name, out.aid))
    assert got["Anthony Brown"] == 1 and got["Cam Lomax"] == 2 and got["Chris Lee"] == 3
    assert got["Cole Cloer"] == 4 and got["Sam Fleming"] == 5 and got["Linked Kid"] == 12
    for n in ("Jordan Baker", "Tall Guy", "Unique Name", "Chris Walker", "Linked Kid Two", "Old Timer"):
        assert np.isnan(got[n]), n
    assert st[2027] == dict(cls=11, linked=1, unlinked=10, matched=5, matched_A=1, matched_B=2, matched_C=2)
    # v1 (pre-registered) unchanged: only the exact committed-team match
    st1 = {}
    o1 = PJ.name_match(rec, ro, cb2espn, 2027, st1)
    assert dict(zip(o1.name, o1.aid))["Chris Lee"] == 3 and st1[2027]["matched"] == 1


def test_name_match_v2_no_double_claims():
    ro, rec, cb2espn = _fixture()
    rec = pd.concat([rec, rec[rec.name == "Sam Fleming"].assign(name="Samuel Fleming")], ignore_index=True)
    out = PJ.name_match(rec, ro, cb2espn, 2027, {}, version="v2", teams=[100, 200])
    # two recruits whose canonical names collide: neither is matched in the fallback pass
    assert out[out.name.isin(["Sam Fleming", "Samuel Fleming"])].aid.isna().all()


def test_read_cbbd_per_season_files(tmp_path):
    pd.DataFrame({"team_season": [2026], "x": [1]}).to_parquet(tmp_path / "rosters_2026.parquet")
    pd.DataFrame({"team_season": [2027], "x": [2]}).to_parquet(tmp_path / "rosters_2027.parquet")
    assert PJ.read_cbbd(tmp_path, "rosters").team_season.tolist() == [2026, 2027]
    with pytest.raises(FileNotFoundError):
        PJ.read_cbbd(tmp_path, "recruiting_players")
    assert PJ.match_version(True) == "v1" and PJ.match_version("v2") == "v2" and PJ.match_version(False) is None


# ------------------------------------------------------------------ CBBD fetch plan (synthetic, no network)
def _touch(d, *names):
    for n in names:
        (d / n).write_bytes(b"x")


def _status(d, fetched):
    (d / CF.STATUS).write_text(json.dumps({"files": {f: {"fetched": fetched} for f in
                                                     ("rosters_2027.parquet", "recruiting_players_2026.parquet")}}))


def test_fetch_plan(tmp_path):
    assert [n for n, _ in CF.plan(2027, date(2026, 11, 30), tmp_path)] == ["rosters", "recruiting_players", "teams"]
    _touch(tmp_path, "rosters_2027.parquet", "recruiting_players_2026.parquet", "teams.parquet")
    _status(tmp_path, "2026-11-28T14:20+00:00")
    assert CF.plan(2027, date(2026, 11, 30), tmp_path) == []                       # fresh
    assert [n for n, _ in CF.plan(2027, date(2026, 12, 5), tmp_path)] == ["rosters", "recruiting_players"]   # 7 days
    assert CF.plan(2027, date(2027, 1, 2), tmp_path) == []                         # window closed after Dec 31
    assert CF.plan(2027, date(2027, 2, 1), tmp_path) == []
    (tmp_path / "teams.parquet").unlink()
    assert [n for n, _ in CF.plan(2027, date(2027, 2, 1), tmp_path)] == ["teams"]  # missing files: always fetched


class FakeResp:
    def __init__(self, status, data=None):
        self.status_code, self._data = status, data

    def json(self):
        return self._data


class FakeSession:
    def __init__(self, answers):
        self.answers, self.calls, self.headers = list(answers), [], {}

    def get(self, url, params=None, timeout=None):
        self.calls.append((url.replace(CF.BASE, ""), dict(params or {})))
        return self.answers.pop(0)


def _api():
    roster = [{"teamId": 1, "teamSourceId": "100", "team": "A", "conference": "X", "season": 2027,
               "players": [{"id": 5, "sourceId": "55", "name": "P One", "startSeason": 2027, "height": 78,
                            "position": "G", "hometown": {"city": "C", "state": "S"}}]},
              {"teamId": 2, "teamSourceId": "200", "team": "B", "conference": "Y", "season": 2027, "players": []}]
    recs = [{"id": 1, "athleteId": None, "year": 2026, "name": "R One", "heightInches": 78, "stars": 4, "rating": 0.95,
             "ranking": 40, "committedTo": {"id": 1, "name": "A"}}]
    teams = [{"id": 1, "sourceId": "100", "school": "A", "logos": ["u"]}]
    return roster, recs, teams


def test_fetch_refresh_writes_files(tmp_path):
    roster, recs, teams = _api()
    s = FakeSession([FakeResp(200, roster), FakeResp(429), FakeResp(200, recs), FakeResp(200, teams)])
    run = CF.refresh(2027, date(2026, 11, 30), tmp_path, key="SECRET-KEY-123", session=s, backoff=0)
    assert run["calls"] == 4 <= CF.MAX_CALLS
    assert [c[0] for c in s.calls] == ["/teams/roster", "/recruiting/players", "/recruiting/players", "/teams"]
    assert s.calls[0][1] == {"season": 2027} and s.calls[1][1] == {"year": 2026}
    assert s.headers["Authorization"] == "Bearer SECRET-KEY-123"
    ro = pd.read_parquet(tmp_path / "rosters_2027.parquet")
    assert ro.team_season.tolist() == [2027] and ro.teamSourceId.tolist() == ["100"] and "hometown_city" in ro
    rc = pd.read_parquet(tmp_path / "recruiting_players_2026.parquet")
    assert rc.committedTo_id.tolist() == [1] and rc.query_year.tolist() == [2026]
    assert "logos" not in pd.read_parquet(tmp_path / "teams.parquet")
    st = json.loads((tmp_path / CF.STATUS).read_text())
    assert set(st["files"]) == {"rosters_2027.parquet", "recruiting_players_2026.parquet", "teams.parquet"}
    assert "SECRET" not in (tmp_path / CF.STATUS).read_text() and "SECRET" not in json.dumps(run)   # key never written
    # the CBBD reader and the roster check accept the result
    cb = PJ.CBBD(tmp_path)
    assert cb.roster(2027, [100]).athlete_id.tolist() == [55]


def test_fetch_failures_keep_files_and_skip_without_key(tmp_path):
    roster, recs, teams = _api()
    CF.refresh(2027, date(2026, 11, 30), tmp_path, key="k", backoff=0,
               session=FakeSession([FakeResp(200, roster), FakeResp(200, recs), FakeResp(200, teams)]))
    before = (tmp_path / "rosters_2027.parquet").read_bytes()
    s = FakeSession([FakeResp(200, []), FakeResp(500), FakeResp(500), FakeResp(500), FakeResp(500)])
    run = CF.refresh(2027, date(2026, 12, 8), tmp_path, key="k", session=s, backoff=0)
    assert run["calls"] == CF.MAX_CALLS and (tmp_path / "rosters_2027.parquet").read_bytes() == before
    assert "kept the existing file" in run["results"]["rosters_2027.parquet"]
    run = CF.refresh(2027, date(2026, 12, 20), tmp_path, key="")
    assert run["calls"] == 0 and "CBBD_API_KEY not set" in run["note"]


# ------------------------------------------------------------------ prior choice and fallback (synthetic)
def _cfg(tmp_path, **kw):
    cfg = prior.load_config()
    cfg.update({"cbbd_dir": str(tmp_path / "cbbd"), "frozen": str(tmp_path / "frozen.json"), **kw})
    return cfg


def test_config_switch_and_fallback(tmp_path):
    from backtest import load_params
    old_lam = load_params().lam_eff
    off = prior.choose(2027, _cfg(tmp_path, prior="production"))
    assert (off.name, off.fallback, off.lam_eff, off.calibration) == ("production", False, old_lam, "calibration_pre_exp010a.json")
    assert prior.params(off) == load_params() and prior.chain_start(off, 2027) == 2012
    fb = prior.choose(2027, _cfg(tmp_path))                     # projection configured, nothing on disk
    assert fb.name == "production" and fb.fallback and fb.lam_eff == old_lam and "frozen" in fb.reason
    assert fb.calibration == "calibration_pre_exp010a.json" and prior.make_roster(fb, None, 2027) is None
    info = fb.info()
    assert info["fallback"] and info["reason"] and prior.from_info(info).name == "production"
    on = prior.Choice("projection", 8.0, "calibration.json")
    assert prior.params(on).lam_eff == 8 and prior.chain_start(on, 2027) == 2010
    assert prior.load_params().lam_eff == old_lam                # best_params.json itself is not changed


def test_fallback_reasons(tmp_path, monkeypatch):
    if not (DATA / "projection_frozen.json").exists():
        pytest.skip("needs data/projection_frozen.json")
    (tmp_path / "cbbd").mkdir()
    cfg = _cfg(tmp_path, frozen=str(DATA / "projection_frozen.json"))
    assert "teams.parquet" in prior.choose(2027, cfg, tmp_path).reason
    pd.DataFrame({"id": [1], "sourceId": ["100"]}).to_parquet(tmp_path / "cbbd" / "teams.parquet")
    assert "CBBD files missing" in prior.choose(2027, cfg, tmp_path).reason
    pd.DataFrame({"team_season": [2026], "teamSourceId": ["100"]}).to_parquet(tmp_path / "cbbd" / "rosters_2026.parquet")
    pd.DataFrame({"year": [2026]}).to_parquet(tmp_path / "cbbd" / "recruiting_players_2026.parquet")
    assert "no CBBD roster for season 2027" in prior.choose(2027, cfg, tmp_path).reason
    pd.DataFrame({"team_season": [2027], "teamSourceId": ["100"]}).to_parquet(tmp_path / "cbbd" / "rosters_2027.parquet")
    pd.DataFrame({"year": [2026]}).to_parquet(tmp_path / "cbbd" / "recruiting_players_2026.parquet")
    r = prior.choose(2027, cfg, tmp_path)                          # tmp data dir: no schedule, no player box
    assert r.fallback and "player box scores missing for 2025, 2026" in r.reason
    assert "lacks season" in prior.choose(2028, cfg, tmp_path).reason      # 2027 not frozen / saved


def test_active_calibration_follows_the_meta(tmp_path):
    old = json.loads((DATA / "calibration_pre_exp010a.json").read_text())
    new = json.loads((DATA / "calibration.json").read_text())
    (tmp_path / "meta_2026-11-30.json").write_text(json.dumps({"asof": "2026-11-30"}))      # pre-EXP-010a build
    assert prior.active_calibration(date(2026, 11, 30), tmp_path) == old
    (tmp_path / "meta_2026-12-01.json").write_text(json.dumps({"prior": {"calibration": "calibration.json"}}))
    assert prior.active_calibration(date(2026, 12, 1), tmp_path) == new
    fb = {"prior": {"calibration": "calibration_pre_exp010a.json", "fallback": True}}
    (tmp_path / "meta_2026-12-02.json").write_text(json.dumps(fb))
    assert prior.active_calibration(date(2026, 12, 2), tmp_path) == old


def test_notes():
    on = prior.Choice("projection", 8.0, "calibration.json", since="2026-11-30")
    assert "preseason roster prior since Nov 30, 2026" in results.record_note(on)
    fb = prior.Choice("production", 4.0, "calibration_pre_exp010a.json", True, "no CBBD roster for season 2027")
    assert "no CBBD roster" in results.record_note(fb)
    assert webpage.model_note({"prior": on.info()}) == ""
    assert "no CBBD roster for season 2027" in webpage.model_note({"prior": fb.info()})


# ------------------------------------------------------------------ data tests
def _need(*files):
    missing = [str(f) for f in files if not Path(f).exists()]
    if missing:
        pytest.skip(f"needs data files ({len(missing)} missing, e.g. {missing[0]})")


@pytest.fixture(scope="module")
def games27():
    _need(DATA / "games.parquet", *[DATA / f"{k}_{y}.parquet" for y in range(2010, 2028) for k in ("team_box", "sched")],
          *[DATA / f"player_box_{y}.parquet" for y in range(2012, 2027)],
          *[CBBD_FULL / f"{f}.parquet" for f in ("rosters", "recruiting_players", "teams")],
          DATA / "projection_frozen.json", DATA / "cbbd_live" / "rosters_2027.parquet")
    import prep
    return prep.load_all(range(2010, 2028))


def test_conf_map_complete_on_opening_day(games27):
    """prior_at uses the schedule's conference map: a frame without any season-s game gives the same centers."""
    from model import season_teams
    from backtest import load_params
    from dataclasses import replace
    games = games27[games27.season <= 2018]
    p = replace(load_params(), lam_eff=8)
    teams = season_teams(games[(games.season == 2018) & games.d1])
    last = PJ.RatingChain(games, p)._final(2017)
    full = PJ.ProjPrior(p, CBBD_FULL, PJ.COEFS, games=games).prior_at(2018, None, last, teams)
    opening = PJ.ProjPrior(p, CBBD_FULL, PJ.COEFS, games=games[games.season < 2018]).prior_at(2018, None, last, teams)
    old = PJ.ProjPrior(p, CBBD_FULL, PJ.COEFS, games=games[games.season < 2018],
                       conf=lambda s: PJ.season_conf(games27.head(0))).prior_at(2018, None, last, teams)
    for k in "OD":
        pd.testing.assert_series_equal(full[k], opening[k])
        assert (old[k] - full[k]).abs().max() > 0.1               # the old games-based map was empty on day 0


def test_frozen_history_equals_fresh_projection(games27):
    """data/projection_frozen.json == ProjPrior on the full CBBD pull (as the holdout computed it), every season."""
    from model import season_teams
    meta, frozen = PJ.load_frozen(DATA / "projection_frozen.json")
    assert sorted(frozen) == list(range(2014, 2027)) and meta["coefs_sha"] == PJ.sha(PJ.COEFS)
    rp = PJ.ProjPrior(prior.params(prior.Choice("projection", 8.0, "calibration.json")), CBBD_FULL, PJ.COEFS,
                      games=games27[games27.season <= 2026])
    for s, ser in frozen.items():
        fresh = rp.projection(s, season_teams(games27[(games27.season == s) & games27.d1]))
        assert list(fresh.index) == list(ser.index)
        np.testing.assert_array_equal(fresh.to_numpy(), ser.to_numpy())


def test_live_cbbd_dir_equals_full_pull_2027(games27):
    """The committed season files (2027 roster, 2026 class, teams) give the same 2027 projection as the full pull."""
    from model import season_teams
    teams = season_teams(games27[(games27.season == 2027) & games27.d1])
    p = prior.params(prior.Choice("projection", 8.0, "calibration.json"))
    a = PJ.ProjPrior(p, DATA / "cbbd_live", PJ.COEFS, games=games27, name_match="v2", live_from=2027).projection(2027, teams)
    b = PJ.ProjPrior(p, CBBD_FULL, PJ.COEFS, games=games27, name_match="v2", live_from=2027).projection(2027, teams)
    pd.testing.assert_series_equal(a, b)
    assert len(a) >= 360


@pytest.fixture(scope="module")
def replay27(games27):
    """replay_2027.py's candidate path, with the production name matching for the live season."""
    from model import walk_forward
    from backtest import apply_calibration
    from run_holdout import candidate_params
    cfg = dict(prior.load_config(), luck_w=0)                     # the EXP-010a path itself (luck has its own parity tests)
    ch = prior.choose(2027, cfg=cfg)
    assert ch.projection, ch.reason
    p = candidate_params()
    assert p == prior.params(ch)                                  # best_params + experiments/exp010a/params.json
    rp = PJ.ProjPrior(p, CBBD_FULL, PJ.COEFS, games=games27, name_match=cfg["name_match_live"], live_from=2027)
    ref, _ = walk_forward(games27, [2027], p, start=2010, roster=rp)
    return dict(ref=apply_calibration(ref, prior.calibration(ch)).set_index("game_id"), choice=ch)


def test_results_replay_equals_candidate(games27, replay27):
    got, roster = results.replay(2027, games27, replay27["choice"])
    got = got.set_index("game_id")
    ref = replay27["ref"].loc[got.index]
    assert len(got) == len(replay27["ref"])
    for c in ("raw_margin", "raw_total", "pred_margin", "pred_total", "p_home"):
        np.testing.assert_allclose(got[c], ref[c], rtol=0, atol=1e-9)
    assert roster.source[2027] == "computed" and roster.source[2026] == "frozen"


@pytest.mark.parametrize("day", (0, 3, 7, 14, 21))
def test_daily_equals_candidate(games27, replay27, day):
    gs = games27[(games27.season == 2027) & games27.d1]
    asof = gs.date.min() + pd.Timedelta(days=day)
    up = gs[gs.date == asof]
    assert len(up)
    ch = replay27["choice"]
    r, sm, now, roster = daily.rate(games27, 2027, asof.date(), up, ch)
    assert (now.date < asof).all()
    c = daily.calibrated(up, r, sm, prior.calibration(ch), games27[games27.season == 2027].date.min())
    want = replay27["ref"].loc[up.game_id.to_numpy()]
    for k in ("pred_margin", "pred_total", "p_home"):
        np.testing.assert_allclose(c[k].to_numpy(), want[k].to_numpy(), rtol=0, atol=1e-9)


def test_fallback_is_the_old_model(games27):
    """Old prior = exactly the pre-EXP-010a daily / results paths (chain start, lam_eff 4, no override)."""
    from model import walk_forward
    from backtest import load_params, apply_calibration
    fb = prior.fallback(prior.load_config(), "test")
    p = load_params()
    gs = games27[(games27.season == 2027) & games27.d1]
    asof = gs.date.min() + pd.Timedelta(days=10)
    up = gs[gs.date == asof]
    r, sm, _, roster = daily.rate(games27, 2027, asof.date(), up, fb)
    assert roster is None
    g12 = games27[games27.season >= 2012]                          # old daily.main: seasons from cur - 15
    _, finals = walk_forward(g12[g12.season < 2027], [2026], p, start=2012)
    import prep
    _, sm0 = daily.season_model(g12, 2027, asof.date(), up, finals[2026], p, prep.conf_map(2027))
    r0 = sm0.solve(asof)
    np.testing.assert_array_equal(r.O, r0.O)
    np.testing.assert_array_equal(r.D, r0.D)
    pred, _ = results.replay(2027, games27, fb)
    old, _ = walk_forward(games27, [2027], p, start=2010)          # old results.main
    old = apply_calibration(old, json.loads((DATA / "calibration_pre_exp010a.json").read_text()))
    np.testing.assert_array_equal(pred.pred_margin.to_numpy(), old.pred_margin.to_numpy())


def test_name_matching_validation_2013_2019():
    """v2 against true athleteId links (classes 2013-2019, seasons <= 2020): high recall, ~no wrong matches."""
    _need(DATA / "games.parquet", *[CBBD_FULL / f"{f}.parquet" for f in ("rosters", "recruiting_players", "teams")])
    from validate_names import validate
    games = pd.read_parquet(DATA / "games.parquet", columns=["season", "home_id", "away_id", "d1"])
    d, _ = validate(PJ.CBBD(CBBD_FULL), games, range(2013, 2020))
    t = d.sum()
    assert t.v2_ok / t.linked >= 0.98 and t.v2_ok > t.v1_ok
    assert t.v2_wrong <= 2 and t.v2_absent_wrong / t.linked <= 0.01
    assert t.v1_wrong == 0


def test_fetch_guards_shrink_and_daily_retry(tmp_path):
    """Lead's fixes from the wiring review: a much smaller response never replaces a good file, and a day's
    failed attempt is not repeated by later hourly runs the same day."""
    _, recs, teams = _api()
    roster = [{"teamId": t, "teamSourceId": str(100 + t), "team": f"T{t}", "conference": "X", "season": 2027,
               "players": [{"id": 1000 + t, "sourceId": str(5000 + t), "name": f"P {t}", "startSeason": 2027,
                            "height": 78, "position": "G", "hometown": {"city": "C", "state": "S"}}]} for t in range(20)]
    CF.refresh(2027, date(2026, 11, 30), tmp_path, key="k", backoff=0,
               session=FakeSession([FakeResp(200, roster), FakeResp(200, recs), FakeResp(200, teams)]))
    before = (tmp_path / "rosters_2027.parquet").read_bytes()
    half = roster[:10]
    run = CF.refresh(2027, date(2026, 12, 8), tmp_path, key="k", backoff=0,
                     session=FakeSession([FakeResp(200, half), FakeResp(200, recs)]))
    assert "suspicious shrink" in run["results"]["rosters_2027.parquet"]
    assert (tmp_path / "rosters_2027.parquet").read_bytes() == before
    again = CF.refresh(2027, date(2026, 12, 8), tmp_path, key="k", backoff=0, session=FakeSession([]))
    assert again["calls"] == 0 and "already attempted today" in again["note"]
