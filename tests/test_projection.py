"""EXP-010a player-based preseason projection (cbb/projection.py). Synthetic data or seasons <= 2020 only.

The data tests need data/games.parquet, data/player_box_2012..2020.parquet and the CBBD files ($CBBD_DIR or data/cbbd);
they are skipped without them. sklearn is only needed to fit (not to predict).
"""
import sys
from dataclasses import fields, replace
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cbb"))
import projection as PJ  # noqa: E402
from model import Params, SeasonModel, make_prior, season_conf, season_teams, walk_forward  # noqa: E402

CBBD_DIR = PJ.default_cbbd_dir()
NEEDED = ([PJ.DATA / "games.parquet"] + [PJ.DATA / f"player_box_{y}.parquet" for y in range(2012, 2021)]
          + [CBBD_DIR / f"{f}.parquet" for f in ("rosters", "recruiting_players", "teams")])
RESEARCH = dict(base=9.376, cand=9.203)      # research: 2018-20 days 0-30 margin MAE, fit 2014-2017 (LOG EXP-010a)


def need_data():
    missing = [f.name for f in NEEDED if not f.exists()]
    if missing:
        pytest.skip(f"needs downloaded data / CBBD files ({len(missing)} missing, e.g. {missing[0]})")


def frozen_params(coefs):
    return Params(**{k: v for k, v in coefs["rating_params"].items() if k in {f.name for f in fields(Params)}})


# ------------------------------------------------------------------ synthetic: names, portal rule, JSON trees
def test_norm_name():
    assert PJ.norm_name("A.J. Smith-Jones Jr.") == PJ.norm_name("AJ Smith Jones") == "ajsmithjones"
    assert PJ.norm_name("José Pérez III") == "joseperez"
    assert PJ.norm_name("D'Angelo O'Neal") == "dangelooneal"
    assert PJ.norm_name(None) == "" and PJ.norm_name(np.nan) == ""


def test_name_match_fixture():
    # CBBD team 10 -> ESPN 100, 20 -> 200; season 2027 roster, class 2026 has no athleteId links
    ro = pd.DataFrame({
        "team_season": [2027, 2027, 2027, 2027, 2027, 2027, 2026],
        "tid": [100.0, 100.0, 200.0, 200.0, 200.0, 100.0, 100.0],
        "aid": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0],
        "name": ["A.J. Smith Jr.", "Jose Perez", "Jose Perez", "Chris Lee", "Chris Lee", "Tom Old", "Ann Prev"]})
    rec = pd.DataFrame({
        "year": [2026, 2026, 2026, 2026, 2026, 2025, 2026],
        "name": ["AJ Smith", "José Pérez", "Chris Lee", "Nobody Here", "Tom Old", "Ann Prev", "Linked Guy"],
        "committedTo_id": [10, 10, 20, 10, np.nan, 10, 20],
        "aid": [np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, 99.0]})
    stats = {}
    out = PJ.name_match(rec, ro, {10: 100.0, 20: 200.0}, 2027, stats)
    assert out.aid.tolist()[:2] == [1.0, 2.0]              # punctuation / suffix / accents; committed team only
    assert np.isnan(out.aid.iloc[2])                       # two Chris Lees on team 200: ambiguous -> no match
    assert np.isnan(out.aid.iloc[3])                       # not on the roster
    assert np.isnan(out.aid.iloc[4])                       # no committed team
    assert np.isnan(out.aid.iloc[5])                       # class 2025 is not matched against the 2027 roster
    assert out.aid.iloc[6] == 99.0                         # existing link kept
    assert stats[2027] == dict(cls=6, linked=1, unlinked=5, matched=2)


def _synthetic_rows(season):
    R = pd.DataFrame({"team_id": [1, 1, 1, 2], "athlete_id": [11, 12, 13, 14], "startSeason": [season] * 3 + [season - 1],
                      "height": 78.0, "position": "G", "season": season, "rec_year": np.nan, "stars": np.nan,
                      "rating": np.nan, "ranking": np.nan, "fresh_rec": False})
    # history: 11 played s-1 for team 2 (transfer), 12 played s-1 for team 1 (returning), 13 played s-2 only (sat),
    #          14 nothing (other)
    H = pd.DataFrame({"season": [season - 1, season - 1, season - 2], "athlete_id": [11, 12, 13], "team": [2, 1, 3],
                      "min": [500.0, 600.0, 400.0], "gp": [30, 30, 25], "v": [3.0, 1.0, -2.0], "ms": [0.6, 0.7, 0.5],
                      "mpg": [17.0, 20.0, 16.0], "tnet": [5.0, 2.0, -4.0]})
    return R, H


@pytest.mark.parametrize("season,portal_code", [(2020, 1), (2021, 1), (2022, 2), (2026, 2)])
def test_portal_rule_switches_at_2022(season, portal_code):
    R, H = _synthetic_rows(season)
    out = PJ.categorize(R, H).set_index("athlete_id")
    assert out.cat.to_dict() == {11: "trn", 12: "ret", 13: "sat", 14: "oth"}
    assert out.catc[11] == portal_code                       # transfer: 'trn' code before 2022, eligible ('sat') after
    assert (out.catc[12], out.catc[13], out.catc[14]) == (0, 2, 4)
    co = dict(dev={"ret": {"1": 5.0}, "trn": {"1": 0.5}, "sat": {"1": 8.0}}, fr=[100.0, -90.0], v_oth=-12.0)
    v = pd.Series(PJ.v_hat(out.reset_index(), co), index=out.index)
    assert v[11] == 3.0 + 0.5                                # value keeps the transfer bump (no 'sat' bump) either way
    assert v[13] == -2.0 + 8.0 and v[14] == -12.0
    off = PJ.categorize(R, H, portal_from=None).set_index("athlete_id")
    assert off.catc[11] == 1                                 # switch off -> research coding


def test_json_trees_match_sklearn():
    sk = pytest.importorskip("sklearn.ensemble")
    rng = np.random.default_rng(1)
    n = 3000
    X = pd.DataFrame({"c": rng.integers(0, 5, n), "a": rng.normal(size=n), "b": rng.normal(size=n)})
    X.loc[rng.random(n) < 0.2, "a"] = np.nan
    y = np.where(X.c == 2, 1.0, 0.0) + np.nan_to_num(X.a) * 0.5 - X.b ** 2 + rng.normal(scale=0.1, size=n)
    m = sk.HistGradientBoostingRegressor(max_iter=50, max_leaf_nodes=15, categorical_features=[0], random_state=0).fit(X, y)
    js = PJ.export_gbm(m, list(X.columns))
    Xt = X.copy()
    Xt.loc[:5, "c"] = 7                                      # unseen category -> treated as missing, as sklearn does
    np.testing.assert_array_equal(PJ.predict_trees(js, Xt), m.predict(Xt))


# ------------------------------------------------------------------ data: fit, freeze, reproduction, prior_at
@pytest.fixture(scope="module")
def games():
    need_data()
    return pd.read_parquet(PJ.DATA / "games.parquet")


class Spy:
    """Records the seasons of every games frame handed to SeasonModel and every player_box file read."""

    def __init__(self, monkeypatch):
        self.games_seasons, self.box_years = set(), set()
        real_sm, real_read = PJ.SeasonModel, pd.read_parquet

        def sm(g, *a, **k):
            self.games_seasons |= set(int(s) for s in g.season.unique())
            return real_sm(g, *a, **k)

        def read(path, *a, **k):
            name = Path(path).name
            if name.startswith("player_box_"):
                self.box_years.add(int(name[11:15]))
            return real_read(path, *a, **k)

        monkeypatch.setattr(PJ, "SeasonModel", sm)
        monkeypatch.setattr(PJ.pd, "read_parquet", read)


@pytest.fixture(scope="module")
def fit17(games):
    pytest.importorskip("sklearn")
    mp = pytest.MonkeyPatch()
    spy = Spy(mp)
    try:
        coefs, minutes = PJ.fit(range(2014, 2018), games=games, cbbd_dir=CBBD_DIR, verbose=False)   # full frame in
    finally:
        mp.undo()
    return coefs, minutes, spy


def test_fit_slices_games_before_anything(fit17):
    coefs, _, spy = fit17
    assert spy.games_seasons and max(spy.games_seasons) <= 2017       # never 2018+ (so never 2021+)
    assert spy.box_years == set(range(2012, 2018))
    assert coefs["fit_seasons"] == [2014, 2015, 2016, 2017]


def test_frozen_files_refit_2014_2020(games, monkeypatch):
    """The committed projection is exactly fit(2014..2020) and that fit never touches 2021+ data."""
    pytest.importorskip("sklearn")
    want, want_min = PJ.load(PJ.COEFS)
    spy = Spy(monkeypatch)
    coefs, minutes = PJ.fit(range(2014, 2021), games=games, cbbd_dir=CBBD_DIR, p=frozen_params(want), verbose=False)
    monkeypatch.undo()
    assert max(spy.games_seasons) == 2020 and max(spy.box_years) == 2020
    assert coefs["fit_seasons"] == want["fit_seasons"] == list(range(2014, 2021))
    for k in ("bench", "k", "v_oth"):
        assert coefs[k] == pytest.approx(want[k], abs=1e-9)
    for c in "OD":
        np.testing.assert_allclose(coefs["blend"][c], want["blend"][c], atol=1e-9)
    np.testing.assert_allclose(coefs["fr"], want["fr"], atol=1e-9)
    assert coefs["dev"].keys() == want["dev"].keys()
    for c in coefs["dev"]:
        assert coefs["dev"][c].keys() == want["dev"][c].keys()
        np.testing.assert_allclose(list(coefs["dev"][c].values()), list(want["dev"][c].values()), atol=1e-9)
    assert minutes["n_iter"] == want_min["n_iter"] and minutes["baseline"] == pytest.approx(want_min["baseline"], abs=1e-12)
    X = np.random.default_rng(0).normal(size=(500, len(PJ.FEATURES))) * 50
    X[:, 0] = np.arange(500) % 5
    np.testing.assert_allclose(PJ.predict_trees(minutes, X), PJ.predict_trees(want_min, X), atol=1e-12)


def _mae_2018_20(games20, p, roster=None):
    from backtest import fit_calibration, apply_calibration
    kw = {} if roster is None else dict(roster=roster)
    pred, _ = walk_forward(games20, list(range(2012, 2021)), p, **kw)
    pred = apply_calibration(pred, fit_calibration(pred))      # as the research (s5_mae.py)
    x = pred[pred.season.between(2018, 2020) & (pred.day <= 30)]
    e = (x.margin - x.pred_margin).abs()
    return e.mean(), e.groupby(x.season).mean()


def test_reproduces_research_2018_2020(games, fit17, tmp_path):
    """Sub-models fit on 2014-2017 -> 2018-2020 days 0-30 margin MAE 9.376 -> 9.203 (research), within 0.005."""
    from backtest import load_params
    coefs, minutes, _ = fit17
    path, _ = PJ.save(coefs, minutes, tmp_path / "coefs17.json")
    games20 = games[games.season <= 2020].copy()          # never predict 2021+
    p = load_params()
    p8 = replace(p, lam_eff=8)
    base, base_s = _mae_2018_20(games20, p)
    cand, cand_s = _mae_2018_20(games20, p8, PJ.ProjPrior(p8, CBBD_DIR, path, games=games20))
    assert base == pytest.approx(RESEARCH["base"], abs=0.005)
    assert cand == pytest.approx(RESEARCH["cand"], abs=0.005)
    assert (cand_s < base_s).all()                        # every season better, as in the research


@pytest.fixture(scope="module")
def season18(games):
    from backtest import load_params
    coefs, _ = PJ.load(PJ.COEFS)
    games20 = games[games.season <= 2020].copy()
    last = PJ.RatingChain(games20, frozen_params(coefs))._final(2017)
    gs = games20[(games20.season == 2018) & games20.d1]
    p = replace(load_params(), lam_eff=8)
    return dict(games20=games20, gs=gs, last=last, p=p, teams=np.r_[season_teams(gs), 999999])


def test_prior_at_none_and_unprojected_teams(season18):
    d = season18
    rp = PJ.ProjPrior(d["p"], CBBD_DIR, PJ.COEFS, games=d["games20"])
    d0 = d["gs"].date.min()
    assert rp.prior_at(2013, d0, d["last"], d["teams"]) is None          # before the first projected season
    assert rp.prior_at(2018, d0, None, d["teams"]) is None              # no last season -> production prior
    ov = rp.prior_at(2018, d0, d["last"], d["teams"])
    assert set(ov) == {"O", "D"}                                         # tempo untouched
    for k in "OD":
        assert np.isfinite(ov[k]).all() and set(ov[k].index) <= set(d["teams"])
        assert 999999 not in ov[k].index and len(ov[k]) == len(d["teams"]) - 1
    assert rp.prior_at(2018, d0 + pd.Timedelta(days=9), d["last"], d["teams"]) is ov    # fixed for the season
    # with no games yet the ratings are the prior centers: projected teams take the override, the rest production
    pr = make_prior(d["last"], d["teams"], d["p"], conf=season_conf(d["gs"]))
    sm = SeasonModel(d["gs"], d["teams"], pr, d["p"])
    r = sm.solve(d0, ov)
    j = sm.idx[999999]
    assert r.O[j] == pr["O"][j] and r.D[j] == pr["D"][j]
    t = ov["O"].index[0]
    assert r.O[sm.idx[t]] == pytest.approx(ov["O"][t]) and r.D[sm.idx[t]] == pytest.approx(ov["D"][t])
    np.testing.assert_array_equal(r.T, pr["T"])


def test_projection_uses_only_earlier_seasons(season18, monkeypatch):
    d = season18
    spy = Spy(monkeypatch)
    rp = PJ.ProjPrior(d["p"], CBBD_DIR, PJ.COEFS, games=d["games20"])
    proj = rp.projection(2018, d["teams"])
    assert spy.box_years == {2016, 2017} and max(spy.games_seasons) == 2017
    rows = rp.proj.rows[2018]
    assert (rows.season == 2018).all() and rows.cat.isin(PJ.CATS).all()
    assert abs(proj.mean()) < 1e-9 and proj.index.isin(d["teams"]).all()
