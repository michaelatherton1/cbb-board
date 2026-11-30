"""EXP-010: one-time historical pull from the CollegeBasketballData.com (CBBD) API.

Runs in GitHub Actions (the research workspace can't reach the API). The key comes from the
CBBD_API_KEY environment variable (a GitHub repo secret) and is never printed or written.

Pulls season-level endpoints only, so the whole history costs ~150 calls:
  lines (2013+, every provider, open + close), recruiting players/teams, transfer portal,
  rosters, NBA draft picks, CBBD's own adjusted / SRS / Elo ratings, teams, conferences.

Usage: python experiments/exp010/cbbd_pull.py --out cbbd_out [--max-calls 300] [--first 2012] [--last 2027]
Writes parquet (zstd) per dataset plus calls.json (every call: endpoint, params, status, rows, seconds).
"""
import argparse, json, os, sys, time
from datetime import date
import pandas as pd
import requests

BASE = "https://api.collegebasketballdata.com"
SPLIT_AT = 2900          # if a season-level call returns this many rows, re-pull it month by month
MONTHS = [(11, 1, 11, 30), (12, 1, 12, 31), (1, 1, 1, 31), (2, 1, 2, 29), (3, 1, 4, 15)]


class Client:
    def __init__(self, key, max_calls):
        self.s = requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {key}", "Accept": "application/json"})
        self.max_calls, self.log, self.limit_headers = max_calls, [], {}

    def get(self, path, **params):
        if len(self.log) >= self.max_calls:
            raise RuntimeError(f"call budget of {self.max_calls} reached")
        params = {k: v for k, v in params.items() if v is not None}
        for attempt in range(3):
            t = time.time()
            r = self.s.get(BASE + path, params=params, timeout=120)
            self.log.append(dict(path=path, params=params, status=r.status_code, seconds=round(time.time() - t, 2)))
            self.limit_headers = {k: v for k, v in r.headers.items() if "limit" in k.lower() or "remaining" in k.lower()}
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(5 * (attempt + 1)); continue
            break
        if r.status_code == 401:
            sys.exit("401 Unauthorized: check the CBBD_API_KEY repo secret")
        if r.status_code != 200:
            print(f"  ! {path} {params} -> HTTP {r.status_code}: {r.text[:200]}")
            return None
        data = r.json()
        self.log[-1]["rows"] = len(data) if isinstance(data, list) else 1
        time.sleep(0.3)
        return data


def season_dates(season, m):
    y = season - 1 if m[0] >= 11 else season
    last = 28 if (m[2] == 2 and y % 4) else m[3]
    return str(date(y, m[0], m[1])), str(date(y, m[2], last))


def pull_by_month(c, path, season, **kw):
    """Month-window calls (the API caps a call at 3,000 results). Query params are camelCase."""
    rows = []
    for m in MONTHS:
        a, b = season_dates(season, m)
        part = c.get(path, season=season, startDateRange=a, endDateRange=b, **kw) or []
        if len(part) >= SPLIT_AT:
            print(f"  ! {path} {season} {a}..{b} has {len(part)} rows (may be capped)")
        rows += part
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="cbbd_out")
    ap.add_argument("--max-calls", type=int, default=300)
    ap.add_argument("--first", type=int, default=2012)
    ap.add_argument("--last", type=int, default=2027)
    ap.add_argument("--only", default="", help="comma list, e.g. lines (default: everything)")
    a = ap.parse_args()
    only = set(filter(None, a.only.split(",")))
    want = lambda name: not only or name in only
    key = os.environ.get("CBBD_API_KEY", "").strip()
    if not key:
        sys.exit("CBBD_API_KEY is not set (add it as a GitHub repo secret)")
    os.makedirs(a.out, exist_ok=True)
    c = Client(key, a.max_calls)
    seasons = range(a.first, a.last + 1)
    out = {}

    def save(name, frame):
        frame = pd.json_normalize(frame, sep="_") if isinstance(frame, list) else frame
        if len(frame):
            frame.to_parquet(f"{a.out}/{name}.parquet", compression="zstd", index=False)
        out[name] = len(frame)
        print(f"{name}: {len(frame)} rows ({len(c.log)} calls so far)")

    if want("teams"):
        save("teams", c.get("/teams") or [])
        save("conferences", c.get("/conferences") or [])
        save("line_providers", c.get("/lines/providers") or [])
    if want("lines"):
        pull_lines(c, a, save)
    if not only or only - {"teams", "lines"}:
        pull_rest(c, a, save, seasons)
    json.dump(dict(rows=out, calls=len(c.log), limit_headers=c.limit_headers, log=c.log),
              open(f"{a.out}/calls_{a.only.replace(',', '_') or 'all'}.json", "w"), indent=1, default=str)
    print(f"done: {len(c.log)} calls; rate-limit headers: {c.limit_headers}")


def pull_lines(c, a, save):

    # Betting lines: one row per game x provider (open and close spread / total, moneylines).
    lines = []
    for s in range(max(a.first, 2013), a.last + 1):
        for g in pull_by_month(c, "/lines", s):
            base = {k: v for k, v in g.items() if k != "lines"}
            for ln in g.get("lines") or [{}]:
                lines.append({**base, **ln})
    lines = pd.DataFrame(lines)
    if len(lines):
        lines = lines.drop_duplicates()
    save("lines", lines)


def pull_rest(c, a, save, seasons):
    rec = [dict(r, query_year=y) for y in seasons for r in (c.get("/recruiting/players", year=y) or [])]
    save("recruiting_players", rec)
    rteams = [dict(r, query_year=y) for y in seasons for r in (c.get("/recruiting/teams", year=y) or [])]
    save("recruiting_teams", rteams)
    portal = [dict(r, query_year=y) for y in range(max(a.first, 2018), a.last + 1)
              for r in (c.get("/recruiting/portal", year=y) or [])]
    save("transfer_portal", portal)

    roster = []
    for s in seasons:
        for t in c.get("/teams/roster", season=s) or []:
            base = {k: v for k, v in t.items() if k != "players"}
            for p in t.get("players") or []:
                roster.append({**{f"team_{k}" if not k.startswith("team") else k: v for k, v in base.items()}, **p})
    save("rosters", roster)

    save("draft_picks", [dict(r, query_year=y) for y in range(a.first, a.last) for r in (c.get("/draft/picks", year=y) or [])])
    for kind in ("adjusted", "srs", "elo"):
        save(f"ratings_{kind}", [r for s in seasons for r in (c.get(f"/ratings/{kind}", season=s) or [])])


if __name__ == "__main__":
    main()
