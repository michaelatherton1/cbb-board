"""Side-by-side (shadow) run of the two college packages that passed the 2026-12-22 improvement round.

Nothing here changes the published projections, the dashboard or any price comparison. It writes
data/out/shadow/shadow_<date>.csv next to the production numbers, and data/out/shadow/scoreboard.json once games
are played. The pre-registered live check starts with games on 2026-12-21 (that day is replayed from data before
it, flagged replayed=True; every later day is logged before tip-off by the first run of the day).

  M1 margins  production margin + walk-forward fit on: this team's extra home edge, the opponent's extra road
              edge (both from earlier misses, shrunk with 25 games of zero), rest days, short rest, recent form
              (last 5 misses this season). No intercept.
  T2 totals   from day 31 of the season, a total from ratings with recency weighting (half-life 60 days),
              else the production total; plus a fit on venue scoring, true-home, postseason, first 30 days,
              conference game (with intercept).
Fits use completed seasons 2013..last season. Same-day games never see each other. Win chance for M1 uses the
production spread (sigma).

Improvement-round result on 2020-21..2025-26 (32,367 games; production calibration fitted on 2012-20):
  margin miss 8.94 -> M1 8.92 (better in 6 of 6 seasons); total miss 13.21 -> T2 13.16 (6 of 6).
Gains this small need ~7,400 games (M1) to confirm; the rest of this season has ~3,800.
"""
from __future__ import annotations

import json
import time
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from scipy.stats import norm

import prep
import prior
from backtest import apply_calibration, fit_calibration
from model import predict, walk_forward

OUT = prep.DATA / "out" / "shadow"
START = date(2026, 12, 21)
FIRST_FIT = 2013
K = 25.0
M1_COLS = ["hca_team", "rest_diff", "short_h", "short_a", "form"]
T2_COLS = ["venue60", "nn", "post", "early", "conf"]


def _season_start(games, s):
    return games.loc[games.season == s, "date"].min()


def _walk(games, cur, asof, up, choice, p):
    """Walk-forward pre-game raw projections for every completed D-I game 2012..cur, plus `up` as of `asof`."""
    start = prior.chain_start(choice, cur)
    g = games[(games.season >= start) & ((games.season < cur) | (games.date < pd.Timestamp(asof)))]
    extra = {cur: np.union1d(np.r_[up.home_id.to_numpy(), up.away_id.to_numpy()], prep.conf_map(cur).index.to_numpy())}
    roster = prior.make_roster(choice, g, cur)
    pred, finals = walk_forward(g, list(range(2012, cur + 1)), p, extra_teams=extra, keep_final=True,
                                roster=roster, start=start)
    _, sm = finals[cur]
    last = finals[cur - 1][0]
    ov = roster.prior_at(cur, pd.Timestamp(asof), last, sm.teams) if roster is not None else None
    r = sm.solve(pd.Timestamp(asof), ov)
    poss, ph, pa = predict(r, sm.idx, up.home_id, up.away_id, up.neutral, up.conf_game)
    u = up.assign(raw_poss=poss, raw_home=ph, raw_away=pa, raw_margin=ph - pa, raw_total=ph + pa,
                  margin=np.nan, total=np.nan, upcoming=True)
    return pd.concat([pred.assign(upcoming=False), u], ignore_index=True)


def _rest(games, frame):
    """Days since each side's previous game this season (any opponent), using played games and the slate."""
    allg = pd.concat([games[["game_id", "season", "date", "home_id", "away_id"]],
                      frame.loc[frame.upcoming, ["game_id", "season", "date", "home_id", "away_id"]]]).drop_duplicates("game_id")
    L = pd.concat([allg[["game_id", "season", "date", "home_id"]].rename(columns={"home_id": "t"}),
                   allg[["game_id", "season", "date", "away_id"]].rename(columns={"away_id": "t"})])
    L = L.sort_values(["t", "date", "game_id"])
    L["rest"] = (L.date - L.groupby(["t", "season"]).date.shift()).dt.days
    out = frame
    for s, col in (("h", "home_id"), ("a", "away_id")):
        out = out.merge(L[["game_id", "t", "rest"]].rename(columns={"t": col, "rest": f"rest_{s}"}),
                        on=["game_id", col], how="left")
    return out


def _team_inputs(d):
    """hca_team, form (from production misses) and venue60 (from recency-weighted total misses), pre-game."""
    d = d.sort_values(["date", "game_id"]).reset_index(drop=True)
    hs, hn, as_, an, ts, tn, form = {}, {}, {}, {}, {}, {}, {}
    n = len(d)
    xh, xa, v, fh, fa = (np.zeros(n) for _ in range(5))
    H, A, S = d.home_id.to_numpy(), d.away_id.to_numpy(), d.season.to_numpy()
    NE, R, RT, UP = d.neutral.to_numpy().astype(bool), d.r.to_numpy(), d.rt60.to_numpy(), d.upcoming.to_numpy()
    for _, idx in d.groupby("date", sort=True).indices.items():
        for j in idx:
            h, a, s = H[j], A[j], S[j]
            if not NE[j]:
                xh[j] = hs.get(h, 0) / (hn.get(h, 0) + K)
                xa[j] = as_.get(a, 0) / (an.get(a, 0) + K)
                v[j] = ts.get(h, 0) / (tn.get(h, 0) + K)
            q = form.get((h, s)); fh[j] = np.mean(q[-5:]) if q else 0.0
            q = form.get((a, s)); fa[j] = np.mean(q[-5:]) if q else 0.0
        for j in idx:
            if UP[j] or np.isnan(R[j]):
                continue
            h, a, s = H[j], A[j], S[j]
            if not NE[j]:
                hs[h] = hs.get(h, 0) + R[j]; hn[h] = hn.get(h, 0) + 1
                as_[a] = as_.get(a, 0) - R[j]; an[a] = an.get(a, 0) + 1
                ts[h] = ts.get(h, 0) + RT[j]; tn[h] = tn.get(h, 0) + 1
            form.setdefault((h, s), []).append(R[j]); form.setdefault((a, s), []).append(-R[j])
    return d.assign(hca_team=xh - xa, venue60=v, form=fh - fa)


def _fit(tr, target, cols, intercept):
    X = tr[cols].fillna(0).to_numpy()
    if intercept:
        X = np.c_[np.ones(len(X)), X]
    return np.linalg.lstsq(X, tr[target].to_numpy(), rcond=None)[0]


def _apply(te, b, cols, intercept):
    X = te[cols].fillna(0).to_numpy()
    if intercept:
        X = np.c_[np.ones(len(X)), X]
    return X @ b


def frame(asof: date, days: int, games=None, choice=None, replay=False):
    """All completed games 2012.. plus the slate, with production and shadow projections.
    replay=True: the slate is that day's played D-I games (projected from earlier games only)."""
    cur = asof.year + 1 if asof.month >= 7 else asof.year
    if games is None:
        games = prep.load_all(list(range(prior.CHAIN_START, cur + 1)))
    if choice is None:
        meta = json.loads((prep.DATA / "out" / f"meta_{asof}.json").read_text())
        choice = prior.from_info(meta["prior"])
    up = prep.upcoming(cur, asof, asof + timedelta(days=days - 1))
    up = up[up.d1]
    if replay:
        end = pd.Timestamp(asof + timedelta(days=days - 1))
        played = games[(games.season == cur) & games.d1 & games.date.between(pd.Timestamp(asof), end)]
        up = pd.concat([up, played[[c for c in up.columns if c in played.columns]]]).drop_duplicates("game_id")
    p = prior.params(choice)
    cal = prior.calibration(choice)
    base = _walk(games, cur, asof, up, choice, p)
    rec = _walk(games, cur, asof, up, choice, replace(p, half_life=60.0))
    starts = {s: _season_start(pd.concat([games, up]), s) for s in base.season.unique()}
    for x in (base, rec):
        x["day"] = (x.date - x.season.map(starts)).dt.days.clip(lower=0)
    base = apply_calibration(base, cal)
    done = rec[~rec.upcoming & (rec.season < cur)]
    rec = apply_calibration(rec, fit_calibration(done))
    d = base.merge(rec[["game_id", "pred_total"]].rename(columns={"pred_total": "pt60"}), on="game_id", how="left")
    d["r"] = d.margin - d.pred_margin
    d["rt60"] = d.total - d.pt60
    d = _rest(games, d)
    d = _team_inputs(d)
    cr = lambda x: x.fillna(4).clip(1, 7)
    d["rest_diff"] = cr(d.rest_h) - cr(d.rest_a)
    d["short_h"] = (cr(d.rest_h) <= 1).astype(float)
    d["short_a"] = (cr(d.rest_a) <= 1).astype(float)
    d["nn"] = (~d.neutral.astype(bool)).astype(float)
    d["post"] = (d.season_type == 3).astype(float)
    d["early"] = (d.day <= 30).astype(float)
    d["conf"] = d.conf_game.astype(float)
    d["pt_mix"] = np.where(d.day > 30, d.pt60, d.pred_total)
    d["rtm"] = d.total - d.pt_mix
    d["sigma"] = cal["sigma"]
    return d, cur


def shadow_projections(d, cur, seasons=None):
    """M1 and T2 for each season in `seasons` (default: this one), each fitted on FIRST_FIT..season-1."""
    out = []
    for s in seasons or [cur]:
        tr = d[(d.season >= FIRST_FIT) & (d.season < s) & ~d.upcoming & d.margin.notna()]
        te = d[d.season == s].copy()
        bm = _fit(tr, "r", M1_COLS, False)
        bt = _fit(tr, "rtm", T2_COLS, True)
        te["m1_margin"] = te.pred_margin + _apply(te, bm, M1_COLS, False)
        te["m1_p_home"] = norm.cdf(te.m1_margin / te.sigma)
        te["t2_total"] = te.pt_mix + _apply(te, bt, T2_COLS, True)
        out.append(te)
    return pd.concat(out, ignore_index=True)


ESPN_SUMMARY = "https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary"


def bpi_chances(summ: dict) -> dict:
    """ESPN Matchup Predictor (BPI) pre-game win chance by ESPN team id, 0-1. Empty if absent."""
    out = {}
    for side in ("homeTeam", "awayTeam"):
        t = (summ.get("predictor") or {}).get(side) or {}
        try:
            v = float(t.get("gameProjection"))
        except (TypeError, ValueError):
            continue
        if t.get("id") is not None and 0 <= v <= 100:
            out[int(t["id"])] = v / 100
    return out


def bpi_for(slate: pd.DataFrame) -> pd.Series:
    """BPI's chance for the logged home team, matched by team id. An outside benchmark only, never an input."""
    vals = {}
    for r in slate.itertuples(index=False):
        try:
            resp = requests.get(ESPN_SUMMARY, params={"event": int(r.game_id)}, timeout=20,
                                headers={"User-Agent": "cbb-dashboard (github actions)"})
            resp.raise_for_status()
            ch = bpi_chances(resp.json())
        except Exception:
            continue
        if int(r.home_id) in ch:
            vals[r.game_id] = round(ch[int(r.home_id)], 4)
        elif int(r.away_id) in ch:
            vals[r.game_id] = round(1 - ch[int(r.away_id)], 4)
    return slate.game_id.map(vals)


COLS = ["date", "game_id", "home_id", "away_id", "home_name", "away_name", "neutral", "pred_margin", "p_home",
        "pred_total", "m1_margin", "m1_p_home", "t2_total", "hca_team", "rest_h", "rest_a", "form", "pt60",
        "venue60", "day"]


def log(asof: date, days: int = 2, games=None, choice=None):
    """Write today's shadow file (and Dec 21's, replayed, if it is missing). Returns the slate rows."""
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    todo = [asof]
    if not (OUT / f"shadow_{START}.csv").exists() and asof > START:
        todo.insert(0, START)
    for day_ in todo:
        d, cur = frame(day_, days if day_ == asof else 1, games, choice, replay=day_ != asof)
        x = shadow_projections(d, cur)
        x = x[x.upcoming & (x.date.dt.date >= day_)]
        x = x.assign(date=x.date.dt.date, replayed=day_ != asof, logged_on=str(asof))
        x["bpi_p_home"] = bpi_for(x) if day_ == asof else np.nan     # live days only; a replay can't see pre-game BPI
        print(f"shadow: ESPN BPI found for {int(x.bpi_p_home.notna().sum())} of {len(x)} games", flush=True)
        x[COLS + ["bpi_p_home", "replayed", "logged_on"]].round(3).to_csv(OUT / f"shadow_{day_}.csv", index=False)
        rows.append(x)
    print(f"shadow: {sum(len(r) for r in rows)} games logged ({time.time() - t0:.0f}s)", flush=True)
    return pd.concat(rows) if rows else pd.DataFrame()


def _vs_bpi(x, flip):
    """Win-chance scores on games where BPI was logged (BPI publishes no margin)."""
    if "bpi_p_home" not in x:
        return None
    y = x[x.bpi_p_home.notna()]
    if not len(y):
        return dict(games=0)
    w = (y.margin > 0).astype(float)
    b = lambda p: round(float(((p - w) ** 2).mean()), 4)
    h = lambda p: round(100 * float(((p > 0.5) == (w == 1)).mean()), 1)
    return dict(games=int(len(y)), brier=dict(production=b(y.p_home), m1=b(y.m1_p_home), bpi=b(y.bpi_p_home)),
                winners=dict(production=h(y.p_home), m1=h(y.m1_p_home), bpi=h(y.bpi_p_home)))


def score(games=None):
    """Production vs M1 / T2 on games played since START, matched by game id and scored from the logged home
    team's side (ESPN sometimes swaps home and away on neutral floors after the game). First log of a game wins."""
    files = sorted(OUT.glob("shadow_*.csv"))
    if not files:
        return None
    allg = pd.concat([pd.read_csv(f) for f in files])
    logs = allg.drop_duplicates("game_id", keep="first")
    if "bpi_p_home" in allg:   # a game first logged the day before can pick up BPI from its game-day (pre-tip) log
        bpi = allg.dropna(subset=["bpi_p_home"]).drop_duplicates("game_id", keep="last").set_index("game_id").bpi_p_home
        logs = logs.assign(bpi_p_home=logs.game_id.map(bpi))
    if games is None:
        cur = date.today().year + 1 if date.today().month >= 7 else date.today().year
        games = prep.load_season(cur)
    g = games[games.home_pts.notna()][["game_id", "home_id", "home_pts", "away_pts"]].rename(columns={"home_id": "res_home"})
    x = logs.merge(g, on="game_id")
    flip = x.res_home != x.home_id
    x["margin"] = np.where(flip, x.away_pts - x.home_pts, x.home_pts - x.away_pts)
    x["total"] = x.home_pts + x.away_pts
    if not len(x):
        return dict(games=0)
    w = (x.margin > 0).astype(float)
    res = dict(games=int(len(x)), through=str(pd.to_datetime(x.date).max().date()), swapped_sides=int(flip.sum()),
               margin_miss=dict(production=round(float((x.margin - x.pred_margin).abs().mean()), 3),
                                m1=round(float((x.margin - x.m1_margin).abs().mean()), 3)),
               brier=dict(production=round(float(((x.p_home - w) ** 2).mean()), 4),
                          m1=round(float(((x.m1_p_home - w) ** 2).mean()), 4)),
               total_miss=dict(production=round(float((x.total - x.pred_total).abs().mean()), 3),
                               t2=round(float((x.total - x.t2_total).abs().mean()), 3)),
               vs_espn_bpi=_vs_bpi(x, flip),
               note="Forward check only. ~7,400 games are needed to confirm a gain this size for M1; "
                    "this season has ~3,800 left, so a lead here is not yet proof.")
    (OUT / "scoreboard.json").write_text(json.dumps(res, indent=1))
    return res
