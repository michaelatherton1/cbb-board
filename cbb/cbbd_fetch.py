"""CollegeBasketballData.com (CBBD) files for the preseason roster prior (cbb/prior.py, EXP-010a).

For season S it needs three small files in data/cbbd_live/ (kept in the Actions cache, not committed: CBBD's
terms allow modeling but not republishing raw data):
    rosters_<S>.parquet               /teams/roster?season=S        (one call)
    recruiting_players_<S-1>.parquet  /recruiting/players?year=S-1  (one call)
    teams.parquet                     /teams                        (one call, only when missing)
Each is fetched when missing; the roster and recruit class are re-fetched at most once every REFRESH_DAYS days
and only until Dec 31 of the season's first calendar year (rosters settle after that). At most MAX_CALLS HTTP
calls per run (normally 0; 2-3 on a refresh). The key comes from $CBBD_API_KEY (Authorization: Bearer) and is
never printed or written. A failed or empty response never overwrites an existing file.

    python cbb/cbbd_fetch.py [--season 2027] [--date 2026-11-30] [--force]
"""
import argparse, json, os, sys, time
from datetime import date, datetime, timezone
from pathlib import Path
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"
LIVE = DATA / "cbbd_live"
BASE = "https://api.collegebasketballdata.com"
STATUS = "fetch_status.json"
SHRINK_MIN = 0.95         # refuse a new file with < 95% of the old file's teams (rosters) or rows
REFRESH_DAYS = 7
MAX_CALLS = 5
NEEDED_COLS = {
    "rosters": ["teamId", "teamSourceId", "team_season", "id", "sourceId", "name", "startSeason", "height", "position"],
    "recruiting_players": ["id", "athleteId", "year", "name", "heightInches", "stars", "rating", "ranking",
                           "committedTo_id"],
    "teams": ["id", "sourceId"],
}


def files_for(season):
    """name -> (file name, API path, params) for season S."""
    return {"rosters": (f"rosters_{season}.parquet", "/teams/roster", {"season": season}),
            "recruiting_players": (f"recruiting_players_{season - 1}.parquet", "/recruiting/players", {"year": season - 1}),
            "teams": ("teams.parquet", "/teams", {})}


def refresh_window_open(season, today):
    """Rosters and recruit classes are refreshed only until Dec 31 of the year the season starts."""
    return today <= date(season - 1, 12, 31)


def read_status(d=LIVE):
    p = Path(d) / STATUS
    return json.loads(p.read_text()) if p.exists() else {"files": {}}


def plan(season, today, d=LIVE, status=None, force=False):
    """List of (name, reason) to fetch now: missing files, then weekly refreshes inside the window."""
    d = Path(d)
    status = status if status is not None else read_status(d)
    out = []
    for name, (fname, _, _) in files_for(season).items():
        if not (d / fname).exists():
            out.append((name, "missing"))
            continue
        if name == "teams":
            continue
        if force:
            out.append((name, "forced"))
            continue
        got = status.get("files", {}).get(fname, {}).get("fetched")
        age = (today - date.fromisoformat(got[:10])).days if got else None
        if refresh_window_open(season, today) and (age is None or age >= REFRESH_DAYS):
            out.append((name, f"refresh ({'never logged' if age is None else f'{age} days old'})"))
    return out


def flatten(name, data, query_year=None):
    """API JSON -> frame, exactly as the EXP-010 history pull (experiments/exp010/cbbd_pull.py) built it."""
    if name == "rosters":
        rows = []
        for t in data or []:
            base = {k: v for k, v in t.items() if k != "players"}
            for p in t.get("players") or []:
                rows.append({**{f"team_{k}" if not k.startswith("team") else k: v for k, v in base.items()}, **p})
        df = pd.json_normalize(rows, sep="_")
    elif name == "recruiting_players":
        df = pd.json_normalize([dict(r, query_year=query_year) for r in data or []], sep="_")
    else:
        df = pd.json_normalize(data or [], sep="_")
        df = df.drop(columns=[c for c in df.columns if c.startswith("logos")])
    for c in NEEDED_COLS[name]:                  # e.g. committedTo_id is absent when no recruit has committed yet
        if c not in df:
            df[c] = None
    return df


class Client:
    def __init__(self, key, max_calls=MAX_CALLS, session=None, backoff=5.0):
        import requests
        self.s = session or requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {key}", "Accept": "application/json"})
        self.max_calls, self.log, self.backoff = max_calls, [], backoff

    def get(self, path, **params):
        """JSON list, or None on any failure (logged). Retries 429/5xx while the call budget lasts."""
        while len(self.log) < self.max_calls:
            try:
                r = self.s.get(BASE + path, params=params, timeout=120)
                status = r.status_code
            except Exception as e:                # network error: log the type only (no URL / headers)
                self.log.append(dict(path=path, params=params, status=f"error {type(e).__name__}"))
                return None
            self.log.append(dict(path=path, params=params, status=status))
            if status == 429 or status >= 500:
                time.sleep(self.backoff)
                continue
            if status != 200:
                return None
            try:
                data = r.json()
            except ValueError:
                self.log[-1]["status"] = "bad json"
                return None
            self.log[-1]["rows"] = len(data) if isinstance(data, list) else 1
            return data if isinstance(data, list) else None
        return None


def refresh(season, today=None, d=LIVE, key=None, force=False, session=None, max_calls=MAX_CALLS, backoff=5.0):
    """Fetch what plan() asks for. Never raises for HTTP / data problems; returns a status dict (also written to
    <d>/fetch_status.json when anything was attempted)."""
    today = today or date.today()
    d = Path(d)
    key = (key if key is not None else os.environ.get("CBBD_API_KEY", "")).strip()
    status = read_status(d)
    todo = plan(season, today, d, status, force)
    run = dict(at=datetime.now(timezone.utc).isoformat(timespec="minutes"), season=season, today=str(today),
               todo=[f"{n}: {why}" for n, why in todo], calls=0, results={})
    if not todo:
        run["note"] = "nothing to fetch"
        return run
    if status.get("last_attempt_day") == str(today) and not force:
        run["note"] = "skipped: already attempted today (a failed or partial fetch is retried the next day)"
        return run
    if not key:
        run["note"] = "skipped: CBBD_API_KEY not set"
        status["last_run"] = run
        _write_status(d, status)
        return run
    d.mkdir(parents=True, exist_ok=True)
    status["last_attempt_day"] = str(today)
    c = Client(key, max_calls, session, backoff)
    spec = files_for(season)
    for name, why in todo:
        fname, path, params = spec[name]
        data = c.get(path, **params)
        if not data:
            run["results"][fname] = "failed or empty: kept the existing file" if (d / fname).exists() else "failed or empty"
            continue
        df = flatten(name, data, params.get("year"))
        if name == "rosters":
            df = df[pd.to_numeric(df.team_season, errors="coerce") == season]
        if df.empty:
            run["results"][fname] = "no rows for this season: not written"
            continue
        why_not = _shrunk(name, df, d / fname)
        if why_not:                              # a partial 200 response must not replace a good file
            run["results"][fname] = f"{why_not}: kept the existing file"
            continue
        tmp = d / (fname + ".tmp")
        df.to_parquet(tmp, compression="zstd", index=False)
        tmp.replace(d / fname)
        status.setdefault("files", {})[fname] = dict(fetched=str(today), at=run["at"], rows=int(len(df)), reason=why)
        run["results"][fname] = f"ok: {len(df)} rows"
    run["calls"] = len(c.log)
    run["log"] = c.log
    status["last_run"] = run
    _write_status(d, status)
    return run


def _shrunk(name, new, path, min_share=SHRINK_MIN):
    """Reason to refuse a fetched file that is much smaller than the one it would replace, else None."""
    if not Path(path).exists():
        return None
    old = pd.read_parquet(path)
    if name == "rosters" and "teamId" in new and "teamId" in old:
        n_new, n_old, what = new.teamId.nunique(), old.teamId.nunique(), "teams"
    else:
        n_new, n_old, what = len(new), len(old), "rows"
    if n_old and n_new < min_share * n_old:
        return f"suspicious shrink ({n_new} vs {n_old} {what})"
    return None


def _write_status(d, status):
    Path(d).mkdir(parents=True, exist_ok=True)
    (Path(d) / STATUS).write_text(json.dumps(status, indent=1, default=str))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    today = date.today()
    ap.add_argument("--season", type=int, default=today.year + 1 if today.month >= 7 else today.year)
    ap.add_argument("--date", default=str(today))
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    out = refresh(a.season, date.fromisoformat(a.date), force=a.force)
    print(json.dumps({k: v for k, v in out.items() if k != "log"}, indent=1))
    sys.exit(0)
