"""EXP-011 in-model shooting-luck adjustment (model.Params.luck_w; prior_config luck_w).

Synthetic tests run anywhere. Data tests use only seasons <= 2020 (games are sliced before any walk_forward) and skip
without the downloaded data/*.parquet files:
  * luck_w = 0 is bit-identical to the model before EXP-011 (model.py of the pinned commit below, from git),
    on the production prior and on the EXP-010a projection prior path;
  * the implementation reproduces the research's 2017-20 result on the production base (-0.0441 margin MAE;
    calibration fit 2012-16, scored 2017-20) within 0.003, and every season 2012-2020 improves;
  * no box score from the cutoff day or later is read (spy on the only shooting read) or matters (perturbation);
  * daily.py's live path equals walk_forward with luck on;
  * the experiment runners work end to end on a <= 2020 slice (TRAIN/TEST patched, outputs in a temp dir).
"""
import importlib.util, json, subprocess, sys, types
from dataclasses import fields, replace
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cbb"))
sys.path.insert(0, str(ROOT / "experiments"))
import model as M  # noqa: E402
import prep  # noqa: E402
import prior  # noqa: E402
import backtest  # noqa: E402

REF_COMMIT = "60221a00ab2e4b72a157565f246b27757fe04bf5"   # exp-011 branch after the EXP-010a merge, before the luck code
DATA = prep.DATA
LAST = 2020                                                 # data tests never go past this season
RESEARCH_2017_20 = -0.0441                                  # experiments/exp011/research (b, w = 0.5) on production


# ------------------------------------------------------------------ helpers
def exp011(name):
    """experiments/exp011/<name>.py by path (experiments/exp010a has modules with the same names, and
    test_prior_live imports them as plain 'run_holdout' / 'replay_2027')."""
    spec = importlib.util.spec_from_file_location(f"exp011_{name}_t", ROOT / "experiments" / "exp011" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def synth_games(seasons=(2018, 2019), n_teams=20, n_days=70, seed=0, shots=True):
    """D-I-only synthetic seasons; points depend on team quality and on that game's shooting."""
    rng = np.random.default_rng(seed)
    rows, gid = [], 1
    for s in seasons:
        q = rng.normal(0, 6, n_teams)
        p3 = 0.34 + rng.normal(0, 0.02, n_teams)
        d0 = pd.Timestamp(f"{s - 1}-11-06")
        for day in range(0, n_days, 2):
            perm = rng.permutation(n_teams)
            for k in range(0, n_teams - 1, 2):
                h, a = perm[k], perm[k + 1]
                poss = float(rng.normal(68, 4))
                tpa = rng.integers(14, 32, 2)
                tpm = rng.binomial(tpa, p3[[h, a]])
                fta = rng.integers(8, 30, 2)
                ftm = rng.binomial(fta, 0.7)
                base = poss * (1.0 + np.array([q[h] - q[a], q[a] - q[h]]) / 200) + np.array([1.5, -1.5])
                pts = np.round(base + 3 * (tpm - 0.34 * tpa) + (ftm - 0.7 * fta) + rng.normal(0, 6, 2))
                r = dict(game_id=gid, season=s, date=d0 + pd.Timedelta(days=day), home_id=100 + h, away_id=100 + a,
                         home_pts=float(max(pts[0], 25)), away_pts=float(max(pts[1], 25)), poss=poss,
                         neutral=bool(rng.random() < 0.1), conf_game=bool(rng.random() < 0.5),
                         home_conf=1 + h % 3, away_conf=1 + a % 3, d1=True)
                if shots:
                    for i, side in enumerate(("home", "away")):
                        r.update({f"{side}_tpm": float(tpm[i]), f"{side}_tpa": float(tpa[i]),
                                  f"{side}_ftm": float(ftm[i]), f"{side}_fta": float(fta[i])})
                rows.append(r)
                gid += 1
    return pd.DataFrame(rows)


def ref_model():
    """model.py as it was before EXP-011 (pinned commit), as a separate module."""
    try:
        src = subprocess.run(["git", "-C", str(ROOT), "show", f"{REF_COMMIT}:cbb/model.py"], capture_output=True,
                             text=True, check=True).stdout
    except Exception:
        pytest.skip("pre-EXP-011 model.py not available from git (shallow clone?)")
    mod = types.ModuleType("model_pre_exp011")
    exec(compile(src, "model_pre_exp011.py", "exec"), mod.__dict__)
    assert "luck_w" not in {f.name for f in fields(mod.Params)}
    return mod


def ref_params(ref, p):
    return ref.Params(**{f.name: getattr(p, f.name) for f in fields(ref.Params)})


def assert_same_pred(a, b):
    a, b = a.sort_values("game_id").reset_index(drop=True), b.sort_values("game_id").reset_index(drop=True)
    assert np.array_equal(a.game_id, b.game_id)
    for c in ("raw_home", "raw_away", "raw_poss"):
        assert np.array_equal(a[c].to_numpy(), b[c].to_numpy()), c


def need_data(seasons):
    files = [DATA / f"{k}_{y}.parquet" for y in seasons for k in ("team_box", "sched")]
    missing = [f.name for f in files if not f.exists()]
    if missing:
        pytest.skip(f"needs downloaded data ({len(missing)} files missing, e.g. {missing[0]})")


def luck_reference(g, cut, n_idx):
    """Straightforward per-row luck (pandas), from the formula in the pre-registration: rows before `cut` with a box
    score; league averages and shrunk skills from those rows only."""
    g = g.sort_values("date").reset_index(drop=True)
    day = (g.date - g.date.min()).dt.days
    rows = []
    for side, other in (("home", "away"), ("away", "home")):
        rows.append(pd.DataFrame({"off": g[f"{side}_id"].map(n_idx), "dfn": g[f"{other}_id"].map(n_idx), "day": day,
                                  **{k: g[f"{side}_{k}"] for k in M.SHOT}}))
    R = pd.concat(rows, ignore_index=True)
    use = (R.day < cut) & R[list(M.SHOT)].notna().all(axis=1)
    if not use.any():
        return np.zeros(len(R))
    U = R[use]
    lg3, lgft = U.tpm.sum() / U.tpa.sum(), U.ftm.sum() / U.fta.sum()
    o = U.groupby("off")[["tpm", "tpa", "ftm", "fta"]].sum()
    d = U.groupby("dfn")[["tpm", "tpa"]].sum()
    e3o = (o.tpa / (o.tpa + 539.0) * (o.tpm / o.tpa - lg3))
    e3d = (d.tpa / (d.tpa + 1089.0) * (d.tpm / d.tpa - lg3))
    efo = (o.fta / (o.fta + 244.0) * (o.ftm / o.fta - lgft))
    p3 = lg3 + U.off.map(e3o).fillna(0) + U.dfn.map(e3d).fillna(0)
    pf = lgft + U.off.map(efo).fillna(0)
    out = np.zeros(len(R))
    out[use.to_numpy()] = (3 * (U.tpm - U.tpa * p3) + (U.ftm - U.fta * pf)).to_numpy()
    return out


def season_model(g, p):
    teams = M.season_teams(g)
    return M.SeasonModel(g, teams, M.make_prior(None, teams, p), p)


# ------------------------------------------------------------------ synthetic
def test_luck_off_bit_identical_synthetic():
    ref = ref_model()
    g = synth_games()
    p = replace(M.Params(lam_style=12.0), luck_w=0.0)
    new, fn = M.walk_forward(g, [2019], p, start=2018)
    old, fo = ref.walk_forward(g, [2019], ref_params(ref, p), start=2018)
    assert_same_pred(new, old)
    for k in ("O", "D", "T"):
        assert np.array_equal(getattr(fn[2019], k), getattr(fo[2019], k))
    # luck off never needs the shooting columns
    g0 = synth_games(shots=False)
    new0, _ = M.walk_forward(g0, [2019], p, start=2018)
    old0, _ = ref.walk_forward(g0, [2019], ref_params(ref, p), start=2018)
    assert_same_pred(new0, old0)


def test_luck_on_needs_shooting_columns():
    g = synth_games(seasons=(2019,), shots=False)
    with pytest.raises(ValueError, match="shooting columns"):
        season_model(g, M.Params(luck_w=0.5))


@pytest.mark.parametrize("day", [0, 1, 10, 30, 69])
def test_luck_matches_formula(day):
    g = synth_games(seasons=(2019,))
    g.loc[g.index[5:9], ["home_tpm", "home_fta"]] = np.nan       # rows without a box score
    p = M.Params(luck_w=0.5)
    sm = season_model(g, p)
    got = sm.luck(day)
    want = luck_reference(g, day, sm.idx)
    np.testing.assert_allclose(got, want, rtol=0, atol=1e-10)
    m = len(sm.g)
    for i in sm.g.index[sm.g.home_tpm.isna() | sm.g.home_fta.isna()]:
        assert got[i] == 0.0                                       # home offense row: unadjusted
    # targets: y - w * 100 * luck / poss on adjusted rows, y itself elsewhere; tempo targets untouched
    y = sm.targets(day)
    np.testing.assert_allclose(y, sm.y - 0.5 * 100 * want / np.r_[sm.g.poss, sm.g.poss], rtol=0, atol=1e-10)
    assert np.array_equal(y[got == 0], sm.y[got == 0]) and len(y) == 2 * m


def test_luck_changes_ratings_not_tempo():
    g = synth_games(seasons=(2019,))
    d = g.date.min() + pd.Timedelta(days=40)
    r0 = season_model(g, M.Params()).solve(d)
    r1 = season_model(g, M.Params(luck_w=0.5)).solve(d)
    assert np.abs(r1.O - r0.O).max() > 0.05
    assert np.array_equal(r1.T, r0.T) and r1.mu_t == r0.mu_t


def _spy(monkeypatch):
    """Record every read of box-score shooting: (cutoff day, days of the rows read)."""
    calls = []
    orig = M.SeasonModel._shots

    def spy(self, cut):
        sel, sh = orig(self, cut)
        calls.append((cut, self.row_day[sel]))
        return sel, sh
    monkeypatch.setattr(M.SeasonModel, "_shots", spy)
    return calls


def test_no_future_box_scores_synthetic(monkeypatch):
    g = synth_games()
    calls = _spy(monkeypatch)
    M.walk_forward(g, [2019], M.Params(luck_w=0.5), start=2018)
    assert len(calls) > 30
    for cut, days in calls:
        assert (days < cut).all()
    # the shooting arrays are only reached through _shots
    src = Path(M.__file__).read_text()
    assert src.count("self._shot[") == 0 and src.count("self._shot.items()") == 1


def test_with_luck_choice(tmp_path, monkeypatch):
    monkeypatch.setattr(prior, "DATA", tmp_path)
    cfg = dict(prior.DEFAULTS, prior="projection", lam_eff=8, luck_w=0.5)
    cfg["calibration"] = "calibration_projection.json"
    mk = lambda: prior.Choice("projection", 8.0, "calibration_projection.json", cfg=cfg)
    # luck_w 0: unchanged, and nothing about luck in the meta (outputs as before EXP-011)
    off = prior.with_luck(mk(), dict(cfg, luck_w=0))
    assert off.luck_w == 0 and off.calibration == "calibration_projection.json" and "luck_w" not in off.info()
    assert prior.params(off) == replace(backtest.load_params(), lam_eff=8.0)
    # configured, calibration missing -> EXP-010a without luck, with a note
    ch = prior.with_luck(mk(), cfg)
    assert ch.luck_w == 0 and ch.calibration == "calibration_projection.json" and "missing" in ch.info()["luck_note"]
    # calibration fitted with another luck_w -> off
    (tmp_path / "calibration_projection_luck.json").write_text(json.dumps(dict(bm=[1, 0], luck_w=0.3)))
    ch = prior.with_luck(mk(), cfg)
    assert ch.luck_w == 0 and "0.3" in ch.luck_note
    # matching calibration -> on, with its calibration; round trip through meta (results.py follows daily.py)
    (tmp_path / "calibration_projection_luck.json").write_text(json.dumps(dict(bm=[1, 0], luck_w=0.5)))
    ch = prior.with_luck(mk(), cfg)
    assert ch.luck_w == 0.5 and ch.calibration == "calibration_projection_luck.json" and prior.params(ch).luck_w == 0.5
    back = prior.from_info(json.loads(json.dumps(ch.info())), cfg)
    assert back.luck_w == 0.5 and back.calibration == "calibration_projection_luck.json" and prior.params(back) == prior.params(ch)
    # never the old model's / the projection's calibration file
    for bad in ("calibration.json", "calibration_projection.json"):
        (tmp_path / bad).write_text(json.dumps(dict(bm=[1, 0], luck_w=0.5)))
        ch = prior.with_luck(mk(), dict(cfg, luck_calibration=bad))
        assert ch.luck_w == 0 and ch.calibration == "calibration_projection.json" and "own file" in ch.luck_note
    # the old-prior fallback never uses luck
    fb = prior.with_luck(prior.production_choice(cfg, "x", True), cfg)
    assert fb.luck_w == 0 and prior.params(fb).luck_w == 0


def test_committed_config_luck_is_consistent():
    """Luck went live on 2026-12-01 (Michael's approval after the EXP-011 holdout + skeptic). The committed config must
    either have luck off, or have it on with its own calibration file fitted with the same luck_w and a luck_since date."""
    import json
    cfg = prior.load_config()
    w = float(cfg.get("luck_w") or 0)
    if w == 0:
        return
    assert w == 0.5 and cfg.get("luck_since")
    f = prior.DATA / cfg["luck_calibration"]
    assert f.is_file() and float(json.loads(f.read_text())["luck_w"]) == w
    ch = prior.choose(2027)
    assert ch.projection and ch.luck_w == w and ch.calibration == cfg["luck_calibration"], ch.info()

def test_prep_keeps_shooting():
    box = pd.DataFrame({"three_point_field_goals_made": [5, 9, 3], "three_point_field_goals_attempted": [20, 8, 10],
                        "free_throws_made": [10, 4, -1], "free_throws_attempted": [14, 6, 3]})
    s = prep.shooting(box)
    assert s.loc[0].tolist() == [5.0, 20.0, 10.0, 14.0]
    assert s.loc[1].isna().all() and s.loc[2].isna().all()        # makes > attempts, negative -> no box score
    assert prep.shooting(box.drop(columns=["free_throws_made"])).isna().all().all()


# ------------------------------------------------------------------ data (seasons <= 2020 only)
@pytest.fixture(scope="module")
def games_le_2020():
    need_data(range(2010, LAST + 1))
    g = prep.load_all(range(2010, LAST + 1))
    g = g[g.season <= LAST].copy()                                # slice BEFORE any walk_forward
    assert g.season.max() <= LAST
    return g


@pytest.fixture(scope="module")
def runs(games_le_2020):
    """Production base, walk-forward 2012-2020, luck_w 0 and 0.5 (as the research's b_inmodel.py)."""
    p = backtest.load_params()
    out = {}
    for w in (0.0, 0.5):
        out[w] = M.walk_forward(games_le_2020, list(range(2012, LAST + 1)), replace(p, luck_w=w))
    return out


def test_prep_shooting_columns(games_le_2020):
    g = games_le_2020[games_le_2020.d1]
    cols = [f"{s}_{k}" for s in ("home", "away") for k in M.SHOT]
    assert set(cols) <= set(g.columns)
    assert g[cols].notna().all(axis=1).mean() > 0.999


def test_luck_off_bit_identical_production(games_le_2020, runs):
    ref = ref_model()
    p = backtest.load_params()
    old, _ = ref.walk_forward(games_le_2020, list(range(2012, LAST + 1)), ref_params(ref, p))
    assert_same_pred(runs[0.0][0], old)


def test_luck_off_bit_identical_exp010a_path(games_le_2020):
    """The EXP-010a production path (frozen projection history, lam_eff 8) with prior_config luck_w 0."""
    if not (ROOT / prior.load_config()["frozen"]).exists():
        pytest.skip("frozen projection history missing")
    ref = ref_model()
    ch = prior.Choice("projection", 8.0, "calibration_projection.json", cfg=prior.load_config())
    p = prior.params(ch)
    assert p.luck_w == 0
    g = games_le_2020[games_le_2020.season >= 2015]
    new, _ = M.walk_forward(g, [2019, 2020], p, roster=prior.make_roster(ch, g, LAST + 1))     # frozen seasons <= 2020
    old, _ = ref.walk_forward(g, [2019, 2020], ref_params(ref, p), roster=prior.make_roster(ch, g, LAST + 1))
    assert_same_pred(new, old)


def test_reproduces_research_2017_20(runs):
    cal = {}
    for w, (pred, _) in runs.items():
        cal[w] = backtest.apply_calibration(pred, backtest.fit_calibration(pred[pred.season.between(2012, 2016)]))
    m = cal[0.0][["game_id", "season", "margin", "pred_margin"]].merge(
        cal[0.5][["game_id", "pred_margin"]], on="game_id", suffixes=("_0", "_1"))
    e = m[m.season.between(2017, 2020)]
    delta = (e.margin - e.pred_margin_1).abs().mean() - (e.margin - e.pred_margin_0).abs().mean()
    assert abs(delta - RESEARCH_2017_20) <= 0.003, delta
    by = m.groupby("season").apply(lambda x: (x.margin - x.pred_margin_1).abs().mean()
                                   - (x.margin - x.pred_margin_0).abs().mean(), include_groups=False)
    assert (by < 0).all(), by.round(4).to_dict()                  # every season 2012-2020 improves (research)


def test_finals_luck_adjusted(runs):
    """The prior chain's season-end ratings are fitted with the adjustment too."""
    f0, f1 = runs[0.0][1], runs[0.5][1]
    assert np.abs(f1[2019].O - f0[2019].O).max() > 0.1
    assert np.array_equal(f1[2019].T, f0[2019].T)


def test_no_future_box_scores_data(games_le_2020, monkeypatch):
    g = games_le_2020[games_le_2020.season.between(2019, 2020)].copy()
    p = replace(backtest.load_params(), luck_w=0.5)
    calls = _spy(monkeypatch)
    base, _ = M.walk_forward(g, [2020], p, start=2019)
    assert len(calls) > 100 and all((days < cut).all() for cut, days in calls)
    # perturb every box score from day D on: predictions for games up to day D must not move, later ones must
    s20 = g.season == 2020
    D = g[s20].date.min() + pd.Timedelta(days=45)
    late = s20 & (g.date >= D)
    rng = np.random.default_rng(1)
    for side in ("home", "away"):
        g.loc[late, f"{side}_tpm"] = rng.binomial(g.loc[late, f"{side}_tpa"].astype(int), 0.9).astype(float)
        g.loc[late, f"{side}_ftm"] = 0.0
    pert, _ = M.walk_forward(g, [2020], p, start=2019)
    a = base.set_index("game_id").sort_index()
    b = pert.set_index("game_id").loc[a.index]
    early = (a.date <= D).to_numpy()
    assert np.array_equal(a.raw_margin.to_numpy()[early], b.raw_margin.to_numpy()[early])
    assert np.abs(a.raw_margin.to_numpy()[~early] - b.raw_margin.to_numpy()[~early]).max() > 0.5


@pytest.mark.parametrize("day", [0, 3, 7, 30])
def test_daily_matches_walk_forward_with_luck(games_le_2020, runs, day):
    import daily
    pred, finals = runs[0.5]
    p = replace(backtest.load_params(), luck_w=0.5)
    gs = games_le_2020[(games_le_2020.season == LAST) & games_le_2020.d1]
    asof = gs.date.min() + pd.Timedelta(days=day)
    up = gs[gs.date == asof]
    assert len(up)
    now, sm = daily.season_model(games_le_2020, LAST, asof.date(), up, finals[LAST - 1], p, prep.conf_map(LAST))
    assert (now.date < asof).all()
    r = sm.solve(asof)
    _, ph, pa = M.predict(r, sm.idx, up.home_id, up.away_id, up.neutral, up.conf_game)
    want = pred.set_index("game_id").loc[up.game_id.to_numpy()]
    np.testing.assert_allclose(ph - pa, want.raw_margin.to_numpy(), rtol=0, atol=1e-9)
    np.testing.assert_allclose(ph + pa, want.raw_total.to_numpy(), rtol=0, atol=1e-9)


def test_runners_end_to_end_le_2020(games_le_2020, tmp_path, monkeypatch):
    """run_holdout.main and the replay functions on a <= 2020 slice: TRAIN 2016-18, 'TEST' 2019-20, data and
    results in a temp dir. Never touches 2021+ (the games file it reads ends in 2020)."""
    if not (ROOT / prior.load_config()["frozen"]).exists():
        pytest.skip("frozen projection history missing")
    import scoreboard
    RH, RP = exp011("run_holdout"), exp011("replay_2027")
    g = games_le_2020[games_le_2020.season >= 2014]
    g.to_parquet(tmp_path / "games.parquet")
    for y in range(2016, LAST + 1):
        if (DATA / f"lines_{y}.parquet").exists():
            (tmp_path / f"lines_{y}.parquet").symlink_to(DATA / f"lines_{y}.parquet")
    monkeypatch.setattr(backtest, "DATA", tmp_path)
    monkeypatch.setattr(backtest, "TRAIN", [2016, 2017, 2018])
    monkeypatch.setattr(backtest, "TEST", [2019, 2020])
    monkeypatch.setattr(scoreboard, "OUT", tmp_path / "results")
    monkeypatch.setattr(RP, "OUT", tmp_path / "results")
    c = RH.main(["smoke"])
    res = json.loads((tmp_path / "results" / "smoke.json").read_text())
    crit = json.loads((tmp_path / "results" / "smoke_criteria.json").read_text())
    assert res["params"]["luck_w"] == 0.5 and res["params"]["lam_eff"] == 8
    assert crit["n"] == res["holdout"]["n"] == c["n"] and crit["n_seasons"] == 2 and crit["vs_production"] is None
    assert set(crit["calibration"]) == {"candidate", "baseline"} and crit["delta_all"] < 0
    base = pd.read_parquet(tmp_path / "backtest_smoke_base.parquet")
    cand = pd.read_parquet(tmp_path / "backtest_smoke.parquet")
    assert base.season.max() == cand.season.max() == LAST
    # the baseline is the EXP-010a path: same predictions as a fresh luck-off run
    ch = RH.choice(0.0)
    again, _ = M.walk_forward(g, [2016, 2017, 2018, 2019, 2020], prior.params(ch), roster=prior.make_roster(ch, g, 2021))
    assert_same_pred(base[["game_id", "raw_home", "raw_away", "raw_poss"]], again)
    # replay functions (2020 stands in for the live season; projection history frozen through 2020)
    cal_b, cal_c = RP.own_calibration("smoke_base", 2021, tmp_path), RP.own_calibration("smoke", 2021, tmp_path)
    rb = RP.replay(g, LAST, 0.0, cal_b, roster_season=2021)
    rc = RP.replay(g, LAST, RH.LUCK_W, cal_c, roster_season=2021)
    r = RP.compare(rb, rc, LAST, start=f"{LAST - 1}-11-20")
    assert r["all"]["n"] == len(rb) and 0 < r["from_start"]["n"] < r["all"]["n"] and r["vs_close"] is None
    assert np.array_equal(rb.raw_margin.to_numpy(), base[base.season == LAST].set_index("game_id")
                          .loc[rb.game_id, "raw_margin"].to_numpy())


def test_criteria_logic():
    RH = exp011("run_holdout")
    rng = np.random.default_rng(0)
    n = 600
    base = pd.DataFrame({"game_id": np.arange(n), "season": np.repeat(np.arange(2021, 2027), n // 6),
                         "date": pd.Timestamp("2020-11-25") + pd.to_timedelta(np.tile(np.arange(100), 6), "D"),
                         "margin": rng.normal(0, 12, n), "total": rng.normal(140, 15, n)})
    base["date"] += pd.to_timedelta((base.season - 2021) * 365, "D")
    base["pred_margin"], base["pred_total"] = base.margin + rng.normal(0, 9, n), base.total + rng.normal(0, 13, n)
    base["spread_close"] = np.where(rng.random(n) < 0.5, -base.margin + rng.normal(0, 8, n), np.nan)
    cand = base[["game_id"]].assign(pred_margin=base.margin + (base.pred_margin - base.margin) * 0.99,
                                    pred_total=base.pred_total)
    c = RH.criteria(cand, base, seasons=list(range(2021, 2027)))
    assert c["delta_all"] < -0.015 and c["seasons_improved"] == 6 and c["days0_30"]["delta"] <= 0
    assert c["total_delta"] == 0 and c["KEEP"] and c["vs_close"]["n"] == int(base.spread_close.notna().sum())
    worse_total = cand.assign(pred_total=base.pred_total + 3.0)
    assert not RH.criteria(worse_total, base, seasons=list(range(2021, 2027)))["KEEP"]


def test_luck_guard_turns_luck_off_when_shooting_data_is_missing():
    """Skeptic note 4c: luck on + missing shooting stats must fall back to EXP-010a with its own calibration."""
    import numpy as np, pandas as pd, prior
    cfg = dict(prior.load_config(), luck_w=0.5)
    def mk():
        return prior.Choice("projection", 8.0, cfg["luck_calibration"], cfg=cfg, luck_w=0.5)
    start = prior.chain_start(mk(), 2027)
    rows = []
    for s in range(start, 2028):
        for i in range(40):
            rows.append(dict(season=s, date=pd.Timestamp(f"{s - 1}-11-{1 + i % 28:02d}"), d1=True,
                             **{k: 5.0 for k in prior.SHOT_KEYS}))
    games = pd.DataFrame(rows)
    ok = prior.luck_guard(mk(), games, 2027, pd.Timestamp("2026-12-01"))
    assert ok.luck_w == 0.5 and ok.calibration == cfg["luck_calibration"] and ok.luck_note is None
    bad = games.copy(); bad.loc[bad.season == 2027, "home_tpa"] = np.nan
    off = prior.luck_guard(mk(), bad, 2027, pd.Timestamp("2026-12-01"))
    assert off.luck_w == 0.0 and off.calibration == cfg["calibration"] and "2027" in off.luck_note
    gone = prior.luck_guard(mk(), games.drop(columns=["away_fta"]), 2027, pd.Timestamp("2026-12-01"))
    assert gone.luck_w == 0.0 and "missing" in gone.luck_note
    plain = prior.Choice("projection", 8.0, cfg["calibration"], cfg=cfg)          # luck not configured: untouched
    assert prior.luck_guard(plain, bad, 2027, pd.Timestamp("2026-12-01")) is plain and plain.luck_note is None
