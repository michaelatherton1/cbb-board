"""Fetch pre-game market lines (ESPN pickcenter) and ESPN BPI predictor from the sportsdataverse raw-JSON mirrors.
Usage: python fetch_raw.py <nba|mbb> <season> [<season> ...]  -> lines_<league>_<season>.parquet here."""
import sys, time, json
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd, requests
sys.path.insert(0, '/home/claude/cbb-board/cbb')
from fetch_lines import parse, _f
URLS = {"nba": "https://raw.githubusercontent.com/sportsdataverse/hoopR-nba-raw/main/nba/json/final/{}.json",
        "mbb": "https://raw.githubusercontent.com/sportsdataverse/hoopR-mbb-raw/main/mbb/json/final/{}.json"}
SCHED = {"nba": "/home/claude/work/nba/data/cache/sched_{}.parquet", "mbb": "/home/claude/work/cbb/data/sched_{}.parquet"}
sess = requests.Session(); sess.headers["Accept-Encoding"] = "gzip"

def one(league, gid):
    for a in range(3):
        try:
            r = sess.get(URLS[league].format(gid), timeout=60)
            if r.status_code == 404: return None
            r.raise_for_status(); j = r.json(); break
        except Exception:
            time.sleep(2 + 2 * a)
    else:
        return "ERR"
    row = parse(gid, j) or {"game_id": int(gid)}
    pc = sorted(j.get("pickcenter") or [], key=lambda p: (p.get("provider") or {}).get("priority", 99))
    if pc:
        h, a_ = pc[0].get("homeTeamOdds") or {}, pc[0].get("awayTeamOdds") or {}
        ml = pc[0].get("moneyline") or {}
        row["ml_home_open"] = _f(((ml.get("home") or {}).get("open") or {}).get("odds"))
        row["ml_away_open"] = _f(((ml.get("away") or {}).get("open") or {}).get("odds"))
        row["n_providers"] = len(pc)
    pr = j.get("predictor") or {}
    ht, at = pr.get("homeTeam") or {}, pr.get("awayTeam") or {}
    row["bpi_home"] = _f(ht.get("gameProjection")); row["bpi_home_team_id"] = ht.get("id")
    row["bpi_away"] = _f(at.get("gameProjection"))
    wp = j.get("winprobability") or []
    row["espn_wp_first"] = wp[0].get("homeWinPercentage") if wp else None
    return row

if __name__ == "__main__":
    lg = sys.argv[1]
    for s in map(int, sys.argv[2:]):
        sc = pd.read_parquet(SCHED[lg].format(s)); sc = sc[sc.status_type_completed == True]
        gids = sc.game_id.astype(int).tolist(); out, err, t0 = [], 0, time.time()
        with ThreadPoolExecutor(16) as ex:
            fs = [ex.submit(one, lg, g) for g in gids]
            for i, f in enumerate(as_completed(fs), 1):
                r = f.result()
                if r == "ERR": err += 1
                elif r: out.append(r)
        pd.DataFrame(out).to_parquet(f"lines_{lg}_{s}.parquet")
        print(f"{lg} {s}: {len(gids)} games, {len(out)} rows, {err} errors, {time.time()-t0:.0f}s", flush=True)
