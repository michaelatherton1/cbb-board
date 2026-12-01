"""Which preseason prior the live model uses (EXP-010a production wiring).

data/prior_config.json (kept out of the shared data/best_params.json, which other scripts use):
  prior                 "projection": player-based roster projection (projection.ProjPrior) on the whole prior chain
                        AND for the current season, with lam_eff below and the calibration fitted on that model's own
                        backtest (exactly the EXP-010a candidate);
                        "production": the old prior (last season's ratings + conference average), lam_eff from
                        best_params.json (4) and fallback_calibration. One-line switch back: "prior": "production".
  lam_eff               prior strength used with the projection (8)
  calibration           data/<file> used with the projection
  fallback_calibration  data/<file> used with the old prior (the calibration production ran before EXP-010a)
  frozen                projections for past seasons (frozen; python cbb/prior.py freeze), so the daily run only
                        computes the current season
  cbbd_dir              CBBD files for the current season (cbb/cbbd_fetch.py; committed by the workflow)
  name_match_live       freshman name matching for the season computed live ("v2"; the frozen seasons use the
                        pre-registered v1 rule, as in the holdout)
  since                 date the projection prior went live (Record-tab note)
  luck_w                EXP-011 in-model shooting-luck adjustment (model.Params.luck_w): 0 = off (the EXP-010a model,
                        bit-identical); 0.5 = the pre-registered design. Applies only with the projection prior and
                        only together with luck_calibration (fitted on that model's own backtest); if that file is
                        missing or was fitted with another luck_w, the build runs EXP-010a without luck and says so
                        (meta["prior"]["luck_note"]). The old-prior fallback never uses it.
  luck_calibration      data/<file> used when luck_w > 0 (python cbb/prior.py calibrate --luck)

If the projection is configured but anything it needs is missing (CBBD files for the season, frozen history,
player box scores of the two previous seasons) or it raises, the WHOLE model falls back to the old prior with the
old lam_eff and the old calibration (never a half switch); the reason goes into meta / the model stamp and the
dashboard shows a note. Teams without a projection keep the production prior inside the projection model.

    python cbb/prior.py status [--season 2027]       # which prior today's build would use, and why
    python cbb/prior.py freeze 2014 2026             # rebuild data/projection_frozen.json (needs the full CBBD pull)
    python cbb/prior.py calibrate                    # refit data/<config calibration> (calibration_projection.json) on the candidate backtest 2012-2026
    python cbb/prior.py calibrate --luck [0.5]       # fit data/<luck_calibration> (calibration_projection_luck.json) on the luck-on candidate's backtest
"""
import json, sys
from dataclasses import asdict, dataclass, field, replace
from datetime import date, datetime, timezone
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import projection  # noqa: E402
from backtest import load_params  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data"
ROOT = DATA.parent
CONFIG = DATA / "prior_config.json"
CHAIN_START = projection.CHAIN_START          # 2010, as backtest.run / results.py / replay_2027
MIN_ROSTER_SHARE = 0.9                        # share of the season's D-I teams that must have a CBBD roster
DEFAULTS = dict(prior="production", lam_eff=None, calibration="calibration.json",
                fallback_calibration="calibration.json", frozen="data/projection_frozen.json",
                cbbd_dir="data/cbbd_live", name_match_live="v1", since=None,
                luck_w=0.0, luck_calibration="calibration_projection_luck.json")
LUCK_W = 0.5                                  # EXP-011 pre-registered weight (calibrate --luck default)


def load_config(path=CONFIG):
    cfg = dict(DEFAULTS)
    if Path(path).exists():
        cfg.update({k: v for k, v in json.loads(Path(path).read_text()).items() if not k.startswith("_")})
    return cfg


def _path(p):
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


@dataclass
class Choice:
    """The prior one build uses. name: 'projection' or 'production'; fallback: True when the projection was
    configured but could not be used (reason says why)."""
    name: str
    lam_eff: float
    calibration: str
    fallback: bool = False
    reason: str | None = None
    since: str | None = None
    cfg: dict = field(default_factory=dict, repr=False)
    detail: dict = field(default_factory=dict)
    luck_w: float = 0.0                       # EXP-011 shooting-luck weight in use (0 = off)
    luck_note: str | None = None              # why a configured luck_w is not in use

    @property
    def projection(self):
        return self.name == "projection"

    def info(self):
        """For meta_<date>.json / the model stamp / the dashboard (luck keys only when luck is on or configured)."""
        luck = {k: v for k, v in (("luck_w", self.luck_w), ("luck_note", self.luck_note)) if v}
        return dict(name=self.name, lam_eff=self.lam_eff, calibration=self.calibration, fallback=self.fallback,
                    reason=self.reason, since=self.since, **self.detail, **luck)


def production_choice(cfg, reason=None, fallback=False):
    return Choice("production", float(load_params().lam_eff), cfg["fallback_calibration"], fallback, reason,
                  cfg.get("since"), cfg)


def fallback(cfg, reason):
    return production_choice(cfg, reason, fallback=True)


def from_info(info, cfg=None):
    """Rebuild the Choice another step of the same build made (results.py follows daily.py)."""
    cfg = cfg or load_config()
    if info.get("name") == "projection":
        return Choice("projection", float(info["lam_eff"]), info["calibration"], False, None, info.get("since"), cfg,
                      luck_w=float(info.get("luck_w") or 0.0), luck_note=info.get("luck_note"))
    return production_choice(cfg, info.get("reason"), bool(info.get("fallback")))


def with_luck(choice, cfg):
    """EXP-011: turn the shooting-luck adjustment on for a projection choice when cfg luck_w > 0 and its own
    calibration (cfg luck_calibration, fitted with that luck_w) exists; otherwise leave the choice as is (EXP-010a),
    with a luck_note when luck was configured."""
    w = float(cfg.get("luck_w") or 0.0)
    if w <= 0 or not choice.projection:
        return choice
    name = cfg.get("luck_calibration")
    if not _luck_file_ok(name, cfg):
        choice.luck_note = f"luck adjustment off: luck_calibration must be its own file (got {name})"
        return choice
    f = DATA / name
    if f is None or not f.is_file():
        choice.luck_note = f"luck adjustment off: calibration file {name} missing"
        return choice
    try:
        fitted = json.loads(f.read_text()).get("luck_w")
    except Exception as e:
        choice.luck_note = f"luck adjustment off: {name} unreadable ({type(e).__name__})"
        return choice
    if fitted is None or float(fitted) != w:
        choice.luck_note = f"luck adjustment off: {name} was fitted with luck_w={fitted}, config has {w}"
        return choice
    choice.luck_w, choice.calibration = w, name
    return choice


SHOT_KEYS = [f"{side}_{k}" for side in ("home", "away") for k in ("tpm", "tpa", "ftm", "fta")]


def luck_guard(choice, games, cur, asof, min_share=0.99, min_games=20):
    """EXP-011 skeptic note 4c: with luck on, missing shooting data silently turns luck into ~0 while the steeper
    luck calibration is still applied (tested on 2020: +0.050 margin MAE vs no luck at all). So require >= 99% of
    D-I games to carry all four shooting stats in every chain season and in the current season before `asof`;
    otherwise run EXP-010a (no luck) with the projection's own calibration and say why in luck_note."""
    if not getattr(choice, "luck_w", 0):
        return choice
    reason = None
    miss = [c for c in SHOT_KEYS if c not in games]
    if miss:
        reason = f"shooting columns missing from the games data ({', '.join(miss)})"
    else:
        g = games[games.d1] if "d1" in games else games
        for s in sorted(set(g.season)):
            if s < chain_start(choice, cur) or s > cur:
                continue
            x = g[g.season == s]
            if s == cur:
                x = x[x.date < pd.Timestamp(asof)]
            if len(x) < min_games:
                continue
            share = float(x[SHOT_KEYS].notna().all(axis=1).mean())
            if share < min_share:
                reason = f"shooting stats cover {share:.1%} of {s} D-I games (need {min_share:.0%})"
                break
    if reason:
        choice.luck_w, choice.calibration = 0.0, choice.cfg.get("calibration", choice.calibration)
        choice.luck_note = f"luck adjustment off: {reason}"
    return choice


def _luck_file_ok(name, cfg):
    """The luck-on calibration is its own file: never data/calibration.json (the old model's, rewritten by
    backtest.py) nor the projection's or the fallback's calibration."""
    return bool(name) and name not in {"calibration.json", cfg.get("calibration"), cfg.get("fallback_calibration")}


def frozen_history(season, cfg):
    """{s: Series} for seasons < season: the frozen file, plus live projections saved by daily runs of later
    seasons (data/cbbd_live/projection_<s>.json) for seasons the frozen file lacks. -> (meta, dict)."""
    f = _path(cfg["frozen"])
    meta, out = projection.load_frozen(f) if f.exists() else ({}, {})
    for g in sorted(_path(cfg["cbbd_dir"]).glob("projection_[0-9][0-9][0-9][0-9].json")):
        _, saved = projection.load_frozen(g)
        for s, ser in saved.items():
            out.setdefault(s, ser)
    return meta, {s: v for s, v in out.items() if s < season}


def _roster_check(season, d, data_dir):
    """None if CBBD files for `season` look usable, else the reason."""
    if not (d / "teams.parquet").exists():
        return f"CBBD teams.parquet missing in {d.name}"
    try:
        ro = projection.read_cbbd(d, "rosters")
        rec = projection.read_cbbd(d, "recruiting_players")
    except FileNotFoundError as e:
        return f"CBBD files missing: {e}"
    ro = ro[pd.to_numeric(ro.team_season, errors="coerce") == season]
    if ro.empty:
        return f"no CBBD roster for season {season}"
    if (pd.to_numeric(rec.year, errors="coerce") == season - 1).sum() == 0:
        return f"no CBBD recruit class {season - 1}"
    conf = projection.sched_conf(season, data_dir)
    if conf is not None and len(conf):
        share = conf.index.isin(set(pd.to_numeric(ro.teamSourceId, errors="coerce").dropna().astype(int))).mean()
        if share < MIN_ROSTER_SHARE:
            return f"CBBD roster covers only {share:.0%} of D-I teams for {season}"
    return None


def choose(season, cfg=None, data_dir=DATA):
    """Decide from the files on disk (no model fitting). Never raises."""
    cfg = cfg or load_config()
    if cfg.get("prior") != "projection":
        return production_choice(cfg, f"configured: prior={cfg.get('prior')}")
    try:
        data_dir = Path(data_dir)
        coefs = projection.COEFS
        if not coefs.exists() or not (coefs.parent / projection.load(coefs)[0]["minutes_model"]).exists():
            return fallback(cfg, "projection coefficient files missing")
        frozen_rp = projection.load(coefs)[0].get("rating_params") or {}
        cur = asdict(load_params())
        diff = [k for k, v in frozen_rp.items() if k != "lam_eff" and k in cur and cur[k] != v]
        if diff:                                 # e.g. tune.py rewrote best_params.json: the frozen blend no longer fits
            return fallback(cfg, f"best_params.json differs from the frozen projection's rating params ({', '.join(diff)})")
        meta, hist = frozen_history(season, cfg)
        if not hist:
            return fallback(cfg, f"frozen projection history missing ({cfg['frozen']})")
        if meta.get("coefs_sha") and meta["coefs_sha"] != projection.sha(coefs):
            return fallback(cfg, "frozen projection history was built from other coefficients")
        first = projection.load(coefs)[0].get("first_season", projection.FIRST_SEASON)
        gap = [s for s in range(first, season) if s not in hist]
        if gap:
            return fallback(cfg, f"frozen projection history lacks seasons {gap[0]}..{gap[-1]}" if len(gap) > 1
                            else f"frozen projection history lacks season {gap[0]}")
        why = _roster_check(season, _path(cfg["cbbd_dir"]), data_dir)
        if why:
            return fallback(cfg, why)
        miss = [y for y in (season - 2, season - 1) if not (data_dir / f"player_box_{y}.parquet").exists()]
        if miss:
            return fallback(cfg, f"player box scores missing for {', '.join(map(str, miss))}")
        if not (DATA / cfg["calibration"]).exists():
            return fallback(cfg, f"calibration file {cfg['calibration']} missing")
        choice = with_luck(Choice("projection", float(cfg["lam_eff"]), cfg["calibration"], False, None,
                                  cfg.get("since"), cfg), cfg)
    except Exception as e:                       # a broken file must not stop the build: old prior, with the reason
        return fallback(cfg, f"projection check failed: {type(e).__name__}: {e}")
    return choice


def params(choice):
    p = load_params()
    return replace(p, lam_eff=choice.lam_eff, luck_w=choice.luck_w) if choice.projection else p


def calibration(choice):
    return json.loads((DATA / choice.calibration).read_text())


def chain_start(choice, season):
    """First season of the rating chain: 2010 for the projection model (as its backtest / replay); the old daily
    chain (max(2010, season - 15)) otherwise."""
    return CHAIN_START if choice.projection else max(CHAIN_START, season - 15)


def make_roster(choice, games, season, data_dir=DATA):
    """ProjPrior for the production build of `season` (None for the old prior): frozen seasons < season, the
    current one computed from cbbd_dir with name_match_live."""
    if not choice.projection:
        return None
    cfg = choice.cfg or load_config()
    _, hist = frozen_history(season, cfg)
    return projection.ProjPrior(params(choice), _path(cfg["cbbd_dir"]), projection.COEFS, games=games,
                                data_dir=data_dir, frozen=hist, name_match=cfg.get("name_match_live"), live_from=season)


def projection_detail(roster, season):
    """Meta about the current season's projection (teams projected, freshman matching, roster fetch date)."""
    if roster is None or season not in roster.cache:
        return {}
    out = roster.cache[season]
    d = dict(teams_projected=0 if out is None else int(len(out["O"])), source=roster.source.get(season))
    if roster._proj is not None:
        st = roster._proj.cbbd.match_stats.get(season)
        if st:
            d["freshmen_matched"] = f"{st['linked'] + st['matched']}/{st['cls']}"
    cfg = load_config()
    fs = _path(cfg["cbbd_dir"]) / "fetch_status.json"
    if fs.exists():
        got = json.loads(fs.read_text()).get("files", {}).get(f"rosters_{season}.parquet", {}).get("fetched")
        if got:
            d["roster_fetched"] = got[:10]
    return d


def save_live(roster, season, cfg=None):
    """Store the current season's projection (as used today) so next season's chain can use it frozen."""
    cfg = cfg or load_config()
    if roster is None or season not in roster.projections:
        return None
    ser = roster.projections[season]
    f = _path(cfg["cbbd_dir"]) / f"projection_{season}.json"
    meta = dict(season=season, saved=datetime.now(timezone.utc).isoformat(timespec="minutes"),
                coefs_sha=projection.sha(projection.COEFS), name_match=cfg.get("name_match_live"),
                note="live projection as used by daily.py; next season's prior chain uses it for this season")
    f.write_text(json.dumps(projection.frozen_payload({season: ser}, meta), indent=0))
    return f


def prepare(season, today, cfg=None, data_dir=DATA):
    """Once-a-day data step for the projection prior: CBBD fetch (cbbd_fetch.refresh) and player box downloads for
    seasons s-2 and s-1. Never raises; returns a status dict."""
    cfg = cfg or load_config()
    if cfg.get("prior") != "projection":
        return {"note": "projection prior not configured"}
    st = {}
    try:
        import cbbd_fetch
        r = cbbd_fetch.refresh(season, today, _path(cfg["cbbd_dir"]))
        st["cbbd"] = {k: v for k, v in r.items() if k != "log"}
    except Exception as e:
        st["cbbd"] = f"failed: {type(e).__name__}: {e}"
    try:
        import prep
        st["player_box_downloaded"] = prep.download_player_box([season - 2, season - 1], data_dir)
    except Exception as e:
        st["player_box"] = f"failed: {type(e).__name__}: {e}"
    return st


def active_calibration(asof, out_dir=DATA / "out"):
    """Calibration of the model that produced asof's projections (its meta file; a meta without "prior" was written
    by the pre-EXP-010a code -> the old calibration), else what choose() would pick."""
    m = Path(out_dir) / f"meta_{asof}.json"
    if m.exists():
        info = json.loads(m.read_text()).get("prior")
        name = info.get("calibration", "") if info else load_config()["fallback_calibration"]
        if (DATA / name).is_file():
            return json.loads((DATA / name).read_text())
    season = asof.year + 1 if asof.month >= 7 else asof.year
    return calibration(choose(season))


# ---------------------------------------------------------------- one-off builders (run by hand, results committed)
def freeze(first, last, cbbd_dir=None, out=None, games=None):
    """Projections for seasons first..last exactly as the EXP-010a holdout computed them (ProjPrior on the full
    CBBD pull, pre-registered v1 name matching, team set = D-I teams that played in the season)."""
    import prep
    from model import season_teams
    cfg = load_config()
    cbbd_dir = Path(cbbd_dir) if cbbd_dir else projection.default_cbbd_dir()
    if games is None:
        games = prep.load_all(range(CHAIN_START, last + 1))
    games = games[games.season <= last]
    rp = projection.ProjPrior(params(Choice("projection", float(cfg["lam_eff"] or 8), cfg["calibration"])),
                              cbbd_dir, projection.COEFS, games=games)
    proj = {}
    for s in range(first, last + 1):
        teams = season_teams(games[(games.season == s) & games.d1])
        proj[s] = rp.projection(s, teams)
    meta = dict(seasons=[first, last], coefs_sha=projection.sha(projection.COEFS),
                minutes_sha=projection.sha(projection.COEFS.with_name("projection_coefs_minutes.json")),
                cbbd_sha={f: projection.sha(cbbd_dir / f"{f}.parquet") for f in ("rosters", "recruiting_players", "teams")
                          if (cbbd_dir / f"{f}.parquet").exists()},
                name_match="v1 (pre-registered)", teams="D-I teams with a D-I game that season",
                built=datetime.now(timezone.utc).isoformat(timespec="minutes"),
                match_stats={str(k): v for k, v in rp.proj.cbbd.match_stats.items()})
    path = Path(out) if out else _path(cfg["frozen"])
    path.write_text(json.dumps(projection.frozen_payload(proj, meta), indent=0))
    return path, proj


def calibrate(label=None, keep_old="calibration_pre_exp010a.json", luck_w=0.0):
    """fit_calibration on ALL seasons (2012-2026) of the candidate backtest (backtest.run with the production
    ProjPrior: frozen history, lam_eff 8), as replay_2027 --cal own did and as backtest.py's __main__ does for the
    old model. The previous data/calibration.json is kept as keep_old (once).

    luck_w > 0 (EXP-011): the same backtest with the shooting-luck adjustment on (label exp011_prodcal), written to
    data/<luck_calibration> (calibration_projection_luck.json) together with the luck_w it was fitted with (with_luck
    checks it); no other calibration file is touched. Needs data/games.parquet with the shooting columns
    (python cbb/prep.py)."""
    import backtest
    cfg = load_config()
    ch = Choice("projection", float(cfg["lam_eff"]), cfg["calibration"], cfg=cfg, luck_w=float(luck_w or 0.0))
    if ch.luck_w and not _luck_file_ok(cfg.get("luck_calibration"), cfg):
        raise ValueError(f"luck_calibration must be its own file, not {cfg.get('luck_calibration')}")
    label = label or ("exp011_prodcal" if ch.luck_w else "exp010a_prodcal")
    games = pd.read_parquet(DATA / "games.parquet")
    season = max(backtest.TEST) + 1
    roster = make_roster(ch, games, season)
    pred, _ = backtest.run(params(ch), roster=roster, label=label)
    cal = backtest.fit_calibration(pred)
    if ch.luck_w:
        (DATA / cfg["luck_calibration"]).write_text(json.dumps(dict(cal, luck_w=ch.luck_w), indent=1))
        return cal, pred, roster
    target = DATA / cfg["calibration"]
    if keep_old and target.exists() and not (DATA / keep_old).exists():
        (DATA / keep_old).write_text(target.read_text())
    target.write_text(json.dumps(cal, indent=1))
    return cal, pred, roster


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a1 = sub.add_parser("status")
    a1.add_argument("--season", type=int, default=None)
    a2 = sub.add_parser("freeze")
    a2.add_argument("first", type=int)
    a2.add_argument("last", type=int)
    a2.add_argument("--cbbd", default=None)
    a2.add_argument("--out", default=None)
    a3 = sub.add_parser("calibrate")
    a3.add_argument("--luck", type=float, nargs="?", const=LUCK_W, default=0.0,
                    help=f"fit the luck-on (EXP-011) calibration instead, luck_w default {LUCK_W}")
    a = ap.parse_args()
    if a.cmd == "status":
        t = date.today()
        s = a.season or (t.year + 1 if t.month >= 7 else t.year)
        print(json.dumps(choose(s).info(), indent=1))
    elif a.cmd == "freeze":
        p, proj = freeze(a.first, a.last, a.cbbd, a.out)
        print("wrote", p, {s: len(v) for s, v in proj.items()})
    else:
        cal, _, _ = calibrate(luck_w=a.luck)
        print(json.dumps(cal, indent=1))
