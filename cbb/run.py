"""One command for the scheduled job.

    python cbb/run.py                 # refresh data + model once a day, then prices -> dashboard
    python cbb/run.py --prices-only   # just re-pull prices and rebuild the dashboard
    python cbb/run.py --quotes FILE   # use saved quotes instead of live prices (testing)

Writes data/out/* (CSV/JSON) and docs/cbb/index.html (the dashboard).
"""
import argparse, json, sys, time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import prep, daily, results, board, webpage, prior

DATA, OUT = prep.DATA, prep.DATA / "out"


def season_of(d):
    return d.year + 1 if d.month >= 7 else d.year


def team_records(season):
    """Win-loss so far this season for every team (all games, D-I or not)."""
    try:
        g = prep.load_season(season)
    except Exception:
        return {}
    w = pd.concat([g.home_id.where(g.home_pts > g.away_pts), g.away_id.where(g.away_pts > g.home_pts)]).dropna().astype(int)
    l = pd.concat([g.home_id.where(g.home_pts < g.away_pts), g.away_id.where(g.away_pts < g.home_pts)]).dropna().astype(int)
    wc, lc = w.value_counts(), l.value_counts()
    return {int(t): f"{int(wc.get(t, 0))}-{int(lc.get(t, 0))}" for t in set(wc.index) | set(lc.index)}


def main(asof, days=2, prices_only=False, quotes=None, venues_only=None):
    t0 = time.time()
    cur = season_of(asof)
    stamp = OUT / f"model_{asof}.json"
    if not prices_only and not stamp.exists():
        # 1) teams + schedule: re-download this season's box scores and schedule; CBBD rosters / recruits for the
        #    preseason roster prior (weekly until Dec 31) and last two seasons' player box scores; re-rate, project
        prep.download(range(min(prior.CHAIN_START, cur - 17), cur + 1), force_current=cur)
        data_status = prior.prepare(cur, asof)
        proj, rat, meta = daily.main(asof, days, refresh=False)
        # 2) how the model has done so far (pre-game lines vs DraftKings closes), replayed with the same model
        res = results.main(cur, prior_info=meta["prior"])
        # 2b) side-by-side run of the improvement-round packages (M1 margins, T2 totals). Logged only; never
        #     changes the published numbers, and a failure here never stops the run.
        try:
            import shadow
            shadow.log(asof, days)
            shadow.score(prep.load_season(cur))
        except Exception as e:
            print(f"shadow run failed (published projections unaffected): {type(e).__name__}: {e}", flush=True)
        stamp.write_text(json.dumps(dict(meta, built=datetime.now(ZoneInfo("America/Chicago")).isoformat(timespec="minutes"),
                                         results_through=res["through"], data_status=data_status), default=str))
        print(f"model: {meta}  ({time.time() - t0:.0f}s)", flush=True)
    meta = json.loads(stamp.read_text()) if stamp.exists() else {}
    # 3) prices from every venue with a feed, matched to games and scored against the model
    b, edges, arbs, status = board.main(asof, days, quotes, venues_only)
    print(f"prices: {status}  arbs={len(arbs)} edges={len(edges)}  ({time.time() - t0:.0f}s)", flush=True)
    # 4) dashboard
    proj = board.load_projections(asof, days)
    # step 10 paper trading of the frozen rules on Kalshi moneylines: logs only, never places an order
    try:
        import time as _time
        import paper
        k = b[(b.venue == "Kalshi") & (b.market == "ml")] if len(b) else b
        if len(k):
            asks = (k.pivot_table(index="game_id", columns="side", values="ask", aggfunc="min")
                    .rename(columns={"home": "ask_home", "away": "ask_away"}).reset_index())
            rows = proj[["game_id", "home_id", "tipoff", "home_win_prob", "away", "home"]].merge(asks, on="game_id")
            rows = rows.assign(tip_ts=(pd.to_datetime(rows.tipoff, utc=True) - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta("1s"),
                               p_home=rows.home_win_prob, label=rows.away + " @ " + rows.home)
            # which Kalshi market's YES is each team: a row with an ask size is that market's own YES side; a row
            # without one was built from the other team's market (its NO side)
            tick = {}
            for x in k.itertuples(index=False):
                yes_side = x.side if pd.notna(x.ask_size) else ("away" if x.side == "home" else "home")
                if isinstance(x.market_id, str) and x.market_id:
                    tick.setdefault((x.game_id, yes_side), x.market_id)
            rows["home_ticker"] = [tick.get((g, "home"), "") for g in rows.game_id]
            rows["away_ticker"] = [tick.get((g, "away"), "") for g in rows.game_id]
            print(f"paper: {paper.record(rows, _time.time(), OUT / 'paper')} new paper bets", flush=True)
        print(f"paper: {paper.fetch_closes(OUT / 'paper', _time.time())} Kalshi closing prices fetched", flush=True)
        g = prep.load_season(cur)
        g = g[g.home_pts.notna()]
        paper.score(OUT / "paper", pd.DataFrame(dict(game_id=g.game_id, home_won=(g.home_pts > g.away_pts).astype(int),
                                                      res_home_id=g.home_id)))
    except Exception as e:
        print(f"paper trading skipped: {type(e).__name__}: {e}", flush=True)
    rat = pd.read_csv(OUT / f"ratings_{asof}.csv") if (OUT / f"ratings_{asof}.csv").exists() else None
    res = json.loads((OUT / "results.json").read_text()) if (OUT / "results.json").exists() else None
    cal = prior.active_calibration(asof)
    payload = webpage.build(proj, b, status, res, rat, cal, asof,
                         model_asof=(res or {}).get("through"), records=team_records(cur), model=meta)
    path = webpage.render(payload)
    print(f"dashboard: {path}  ({time.time() - t0:.0f}s)")
    return payload


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=str(datetime.now(ZoneInfo("America/New_York")).date()))
    ap.add_argument("--days", type=int, default=2)
    ap.add_argument("--prices-only", action="store_true")
    ap.add_argument("--quotes")
    ap.add_argument("--venues", nargs="*")
    a = ap.parse_args()
    main(date.fromisoformat(a.date), a.days, a.prices_only, a.quotes, a.venues)
