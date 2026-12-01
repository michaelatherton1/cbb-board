"""EXP-007: Pinnacle lines for NCAA men's basketball from OddsPapi (v4). Runs in GitHub Actions on the
agents/exp-007-blend-recheck branch only (.github/workflows/exp007-pinnacle.yml), because the cloud workspace
can't reach api.oddspapi.io. Research data only: nothing here touches main or the dashboard.

    python experiments/pinnacle/oddspapi.py experiments/pinnacle/request.json

request.json: {"mode": "probe" | "pull" | "update", ...}
  probe: sizes up the API (account, NCAA tournaments, basketball markets, fixtures, one Pinnacle price history)
         -> experiments/pinnacle/out/probe/
  pull:  price history for a fixture list (see pull()).
  update: monthly refresh for the EXP-007 scheduled task: new fixtures -> match -> pull -> lines_<season>.csv.

The API key comes from the repo secret (ODDSPAPI_API_KEY, or one of the fallback names below). It is sent as the
apiKey query parameter, as OddsPapi requires, and is redacted from everything this script prints or writes.
"""
import gzip, json, os, subprocess, sys, time
from pathlib import Path
import requests

BASE = "https://api.oddspapi.io/v4"
HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
SPORT = 11                       # basketball
NCAAM = 648                      # "NCAA, Regular Season" (men's D-I)
KEY_NAMES = ["ODDSPAPI_API_KEY", "ODDSPAPI_KEY", "ODDS_PAPI_API_KEY", "ODDSPAPI"]
KEY, KEY_FROM = next(((os.environ[k].strip(), k) for k in KEY_NAMES if os.environ.get(k, "").strip()), (None, None))
COOLDOWN = {"historical-odds": 5.3, "fixtures": 2.3}   # documented minimums: 5 s and 2 s per key
_last = {}


def redact(s):
    s = str(s)
    return s.replace(KEY, "***") if KEY else s


def log(*a):
    print(redact(" ".join(str(x) for x in a)), flush=True)


def get(path, **params):
    """GET /v4/<path>. Returns (status, json body). Never prints the URL (it carries the key)."""
    for attempt in range(6):
        wait = COOLDOWN.get(path, 1.5) - (time.time() - _last.get(path, 0))
        if wait > 0:
            time.sleep(wait)
        try:
            r = requests.get(f"{BASE}/{path}", params={**params, "apiKey": KEY}, timeout=90)
        except requests.RequestException as e:
            _last[path] = time.time()
            log(f"  {path}: network error {type(e).__name__}, attempt {attempt + 1}")
            time.sleep(5 * (attempt + 1))
            continue
        _last[path] = time.time()
        if r.status_code == 429:
            try:
                ms = float((r.json().get("error") or {}).get("retryMs", 5000))
            except Exception:
                ms = 5000
            log(f"  {path}: 429, waiting {ms / 1000:.1f}s")
            time.sleep(ms / 1000 + 0.5)
            continue
        if r.status_code == 304:
            return 304, None
        try:
            body = r.json()
        except ValueError:
            body = {"_text": r.text[:500]}
        return r.status_code, body
    return None, None


def save(path, obj, gz=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = redact(json.dumps(obj, indent=1, default=str))
    if gz:
        with gzip.open(str(path) + ".gz", "wt") as f:
            f.write(text)
    else:
        path.write_text(text)


def as_list(body):
    if isinstance(body, list):
        return body
    if isinstance(body, dict):
        for k in ("data", "fixtures", "tournaments", "markets", "bookmakers", "items"):
            if isinstance(body.get(k), list):
                return body[k]
    return None


def fixture_row(f):
    keep = ("fixtureId", "startTime", "trueStartTime", "statusId", "hasOdds", "tournamentId", "tournamentName",
            "categoryName", "participant1Id", "participant2Id", "participant1Name", "participant2Name",
            "participant1ShortName", "participant2ShortName", "participant1Abbr", "participant2Abbr", "seasonId")
    row = {k: f.get(k) for k in keep}
    row["externalProviders"] = json.dumps(f.get("externalProviders"))
    return row


def _plan_fields(obj, prefix=""):
    """Flatten an /account body to plan / quota / usage numbers only (the repo is public)."""
    words = ("plan", "tier", "quota", "limit", "remaining", "used", "usage", "request", "historical", "reset")
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            name = f"{prefix}{k}"
            if isinstance(v, (dict, list)):
                out.update(_plan_fields(v, name + "."))
            elif any(w in str(k).lower() for w in words) and "mail" not in str(k).lower() \
                    and (isinstance(v, (int, float, bool)) or v is None or (isinstance(v, str) and "@" not in v and len(v) < 40)):
                out[name] = v
    elif isinstance(obj, list):
        for i, v in enumerate(obj[:5]):
            out.update(_plan_fields(v, f"{prefix}{i}."))
    return out


def history_summary(hist, fixture_id):
    """marketId -> {outcomes: {outcomeId: [n snapshots, first createdAt, first price, first active, limit]}}."""
    fx = (hist or {}).get(fixture_id) or hist or {}
    books = fx.get("bookmakers") or {}
    out = {}
    for slug, b in books.items():
        for mid, m in (b.get("markets") or {}).items():
            for oid, o in (m.get("outcomes") or {}).items():
                for pid, snaps in (o.get("players") or {}).items():
                    snaps = sorted(snaps or [], key=lambda s: s.get("createdAt") or "")
                    if snaps:
                        s0, s1 = snaps[0], snaps[-1]
                        out.setdefault(f"{slug}/{mid}", {})[f"{oid}/{pid}"] = dict(
                            n=len(snaps), first=s0.get("createdAt"), first_price=s0.get("price"),
                            first_active=s0.get("active"), last=s1.get("createdAt"), last_price=s1.get("price"),
                            limit=s0.get("limit"), keys=sorted(s0))
    return out


def probe(req):
    P = OUT / "probe"
    s = {"key_secret_name": KEY_FROM, "ran_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}

    st, acc = get("account")
    s["account_status"] = st
    # the repo is public: keep only plan / quota fields, never e-mail or other account details
    s["account_plan_quota"] = _plan_fields(acc)
    log("account", st)

    st, tours = get("tournaments", sportId=SPORT)
    s["tournaments_status"] = st
    tl = as_list(tours)
    if tl is not None:
        s["tournaments_total"] = len(tl)
        save(P / "tournaments_basketball.json", tl, gz=True)
        save(P / "tournaments_ncaa_usa.json",
             [t for t in tl if any(w in json.dumps(t).lower() for w in ("ncaa", "usa", "college"))])
    else:
        save(P / "tournaments_raw.json", tours)
    log("tournaments", st, s.get("tournaments_total"))

    st, books = get("bookmakers")
    s["bookmakers_status"] = st
    bl = as_list(books)
    if bl is not None:
        s["bookmakers_total"] = len(bl)
        save(P / "bookmakers_pinnacle.json", [b for b in bl if "pinn" in json.dumps(b).lower()])
    else:
        save(P / "bookmakers_raw.json", books)
    log("bookmakers", st)

    st, mk = get("markets", sportId=SPORT)
    s["markets_status"] = st
    if st != 200:
        st, mk = get("markets")
        s["markets_status_no_sport"] = st
    save(P / "markets_basketball.json", mk, gz=True)
    ml = as_list(mk)
    s["markets_count"] = len(ml) if ml is not None else (len(mk) if isinstance(mk, dict) else None)
    log("markets", st, s["markets_count"])

    # fixtures: NCAA tournament over the whole range, and all basketball over a 2-day window (to see MTE tournaments)
    st, fx = get("fixtures", tournamentId=NCAAM, **{"from": req["from"], "to": req["to"]})
    s["fixtures_ncaa_range_status"] = st
    fl = as_list(fx) or []
    s["fixtures_ncaa_range_n"] = len(fl)
    if fl:
        save(P / "fixtures_ncaa_range.json", [fixture_row(f) for f in fl], gz=True)
        s["fixtures_ncaa_range_status_ids"] = {str(k): sum(1 for f in fl if f.get("statusId") == k) for k in (0, 1, 2, 3)}
        s["fixtures_ncaa_range_hasOdds"] = sum(1 for f in fl if f.get("hasOdds"))
        st_ = sorted(f.get("startTime") or "" for f in fl)
        s["fixtures_ncaa_range_first_last"] = [st_[0], st_[-1]]
        save(P / "fixture_full_example.json", fl[:3])
    else:
        save(P / "fixtures_ncaa_range_raw.json", fx)
    log("fixtures ncaa range", st, len(fl))

    st, fx2 = get("fixtures", sportId=SPORT, **{"from": "2026-11-25T00:00:00Z", "to": "2026-11-27T00:00:00Z"})
    s["fixtures_sport_2day_status"] = st
    f2 = as_list(fx2) or []
    tn = {}
    for f in f2:
        k = f"{f.get('tournamentId')} | {f.get('tournamentName')} | {f.get('categoryName')}"
        tn[k] = tn.get(k, 0) + 1
    s["fixtures_sport_2day_by_tournament"] = dict(sorted(tn.items(), key=lambda kv: -kv[1]))
    log("fixtures sport 2-day", st, len(f2))

    # one Pinnacle price history: a finished NCAA game with odds, near Nov 22-23, and one from opening week
    done = [f for f in fl if f.get("statusId") == 2 and f.get("hasOdds")]
    picks = [f for f in done if (f.get("startTime") or "").startswith("2026-11-22")][:1] + \
            [f for f in done if (f.get("startTime") or "") < "2026-11-06"][:1]
    s["history"] = []
    for f in picks:
        fid = f["fixtureId"]
        st, h = get("historical-odds", fixtureId=fid, bookmakers="pinnacle")
        summ = history_summary(h, fid) if st == 200 else None
        s["history"].append(dict(fixtureId=fid, startTime=f.get("startTime"), p1=f.get("participant1Name"),
                                 p2=f.get("participant2Name"), status=st,
                                 n_markets=len(summ) if summ else None))
        save(P / f"history_{fid}_summary.json", summ if summ is not None else h)
        if st == 200:
            save(P / f"history_{fid}_raw.json", h, gz=True)
        log("history", fid, st, len(summ) if summ else None)

    save(P / "summary.json", s)
    log(json.dumps(s, indent=1, default=str))


def git_checkpoint(msg, paths):
    """Commit and push partial pull output so a long run that times out keeps what it has."""
    try:
        subprocess.run(["git", "add", *map(str, paths)], check=True)
        if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
            return
        subprocess.run(["git", "commit", "-q", "-m", msg], check=True)
        for _ in range(3):
            if subprocess.run(["git", "pull", "-q", "--rebase", "--autostash", "origin", "agents/exp-007-blend-recheck"]).returncode == 0 \
                    and subprocess.run(["git", "push", "-q", "origin", "HEAD:agents/exp-007-blend-recheck"]).returncode == 0:
                return
            time.sleep(5)
        log("checkpoint push failed (will retry at the end)")
    except Exception as e:
        log("checkpoint error", type(e).__name__)


def market_meta():
    """Full-game spread / total / moneyline markets (one marketId per line) from the probe's /markets dump."""
    mk = json.load(gzip.open(OUT / "probe" / "markets_basketball.json.gz", "rt"))
    meta = {}
    for m in mk:
        if m.get("period") == "result" and m.get("marketType") in ("spreads", "totals", "moneyline"):
            for o in m.get("outcomes") or []:
                meta[(str(m["marketId"]), str(o["outcomeId"]))] = (m["marketType"], m.get("handicap"), o.get("outcomeName"))
    return meta


def compact(hist, fid, start, meta, early_h):
    """Rows for kept markets: each outcome's first snapshot, every snapshot within early_h hours of the book's first
    quote for the game (to read the opening main line), and the last active snapshot before the scheduled start."""
    fx = (hist or {}).get(fid) or hist or {}
    rows, info = [], {}
    for slug, b in (fx.get("bookmakers") or {}).items():
        series = []
        for mid, m in (b.get("markets") or {}).items():
            for oid, o in (m.get("outcomes") or {}).items():
                key = (str(mid), str(oid))
                if key not in meta:
                    continue
                for pid, snaps in (o.get("players") or {}).items():
                    snaps = sorted((s for s in snaps or [] if s.get("createdAt")), key=lambda s: s["createdAt"])
                    if snaps:
                        series.append((key, snaps))
        if not series:
            info[slug] = dict(first=None, n=0)
            continue
        t0 = min(s[0]["createdAt"] for _, s in series)
        cut = (pd_ts(t0) + early_h * 3600)
        info[slug] = dict(first=t0, n=sum(len(s) for _, s in series), outcomes=len(series))
        for (mid, oid), snaps in series:
            mtype, hcap, oname = meta[(mid, oid)]
            pre = [s for s in snaps if pd_ts(s["createdAt"]) < pd_ts(start) and s.get("active")]
            keep = {0: "first"}
            for i, s in enumerate(snaps):
                if pd_ts(s["createdAt"]) <= cut:
                    keep.setdefault(i, "early")
            if pre:
                keep[snaps.index(pre[-1])] = "close"
            for i, kind in sorted(keep.items()):
                s = snaps[i]
                rows.append(dict(fixtureId=fid, book=slug, marketId=mid, outcomeId=oid, mtype=mtype, handicap=hcap,
                                 outcome=oname, kind=kind, createdAt=s["createdAt"], price=s.get("price"),
                                 active=s.get("active"), limit=s.get("limit"), n_snaps=len(snaps)))
    return rows, info


def pd_ts(iso):
    from datetime import datetime
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


def pull(req):
    """Pinnacle (+ comparison books) price history for the fixtures in req["fixtures"] (CSV with fixtureId, startTime),
    reduced by compact(). Writes parquet parts to out/<tag>/ and pushes a checkpoint every req["checkpoint"] games;
    a re-run skips fixtures already in the parts."""
    import pandas as pd
    tag, books = req["tag"], req.get("bookmakers", "pinnacle")
    D = OUT / tag
    D.mkdir(parents=True, exist_ok=True)
    fx = pd.read_csv(HERE / req["fixtures"])
    if req.get("limit"):
        fx = fx.head(int(req["limit"]))
    done = set()
    for p in D.glob("status_*.csv"):
        done |= set(pd.read_csv(p).fixtureId)
    todo = fx[~fx.fixtureId.isin(done)]
    log(f"pull {tag}: {len(fx)} fixtures, {len(done)} already done, {len(todo)} to go, books={books}")
    meta = market_meta()
    rows, stat, part = [], [], len(list(D.glob("status_*.csv")))
    every = int(req.get("checkpoint", 150))
    t_start = time.time()

    def flush():
        nonlocal rows, stat, part
        if not stat:
            return
        if rows:
            pd.DataFrame(rows).to_parquet(D / f"snaps_{part:03d}.parquet", index=False)
        pd.DataFrame(stat).to_csv(D / f"status_{part:03d}.csv", index=False)
        part += 1
        rows, stat = [], []
        git_checkpoint(f"EXP-007: OddsPapi {tag} checkpoint (part {part})", [D])

    for i, f in enumerate(todo.itertuples(index=False), 1):
        st, h = get("historical-odds", fixtureId=f.fixtureId, bookmakers=books)
        rec = dict(fixtureId=f.fixtureId, status=st)
        if st == 200:
            try:
                r, info = compact(h, f.fixtureId, f.startTime, meta, float(req.get("early_hours", 2)))
                rows += r
                for slug, v in info.items():
                    rec[f"{slug}_first"], rec[f"{slug}_n"] = v.get("first"), v.get("n")
                rec["rows"] = len(r)
            except Exception as e:
                rec["error"] = f"{type(e).__name__}: {redact(e)}"[:200]
            if req.get("save_raw"):
                save(D / "raw" / f"{f.fixtureId}.json", h, gz=True)
        else:
            rec["error"] = redact(json.dumps(h))[:200] if h else None
        stat.append(rec)
        if i % 25 == 0:
            log(f"  {i}/{len(todo)}  {time.time() - t_start:.0f}s  last status {st}")
        if len(stat) >= every:
            flush()
    flush()
    log(f"pull {tag} done in {time.time() - t_start:.0f}s")


def update(req):
    """Monthly refresh: new finished NCAA fixtures since the last mapped game (1 /fixtures call of the free plan's
    250/month), matched to main's results_games.csv, appended to fixtures_<season>.csv; then pull() for the new games
    (resumes, so finished games are skipped) and rebuild lines_<season>.csv with openers.py."""
    import pandas as pd
    sys.path.insert(0, str(HERE))
    import match_fixtures, openers
    season = int(req.get("season", 2027))
    fpath = HERE / req.get("fixtures", f"fixtures_{season}.csv")
    fm = pd.read_csv(fpath)
    frm = req.get("from") or (pd.to_datetime(fm.startTime).max() - pd.Timedelta(days=2)).strftime("%Y-%m-%dT00:00:00Z")
    to = req.get("to") or (pd.Timestamp.now(tz="UTC").normalize() + pd.Timedelta(days=1)).strftime("%Y-%m-%dT00:00:00Z")
    st, fx = get("fixtures", tournamentId=NCAAM, **{"from": frm, "to": to})
    fl = as_list(fx) or []
    log(f"update: fixtures {frm} -> {to}: status {st}, {len(fl)} fixtures")
    if st != 200:
        raise SystemExit(f"fixtures call failed: {st} {redact(json.dumps(fx))[:300]}")
    save(OUT / "probe" / f"fixtures_ncaa_{frm[:10]}_{to[:10]}.json", [fixture_row(f) for f in fl], gz=True)
    subprocess.run(["git", "fetch", "-q", "--depth=5", "origin", "+refs/heads/main:refs/remotes/origin/main"], check=True)
    res = subprocess.run(["git", "show", "origin/main:data/out/results_games.csv"], check=True, capture_output=True, text=True).stdout
    results = pd.read_csv(__import__("io").StringIO(res))
    results = results[~results.game_id.isin(fm.game_id)]
    new = match_fixtures.match(fl, results, season=season)
    if len(new):
        new = new[~new.fixtureId.isin(fm.fixtureId)]
    left = int((results.season == season).sum()) - len(new) if "season" in results else None
    log(f"update: {len(new)} new games matched; {left} graded games not yet matched (unplayed in OddsPapi's list or name mismatch)")
    fm = pd.concat([fm, new[fm.columns.intersection(new.columns)]], ignore_index=True) if len(new) else fm
    fm.to_csv(fpath, index=False)
    pull(dict(req, tag=req.get("tag", f"s{season}"), fixtures=fpath.name))
    lines = openers.build(OUT / req.get("tag", f"s{season}"), fpath)
    lines.to_csv(HERE / f"lines_{season}.csv", index=False)
    log(f"update: lines_{season}.csv rebuilt, {len(lines)} games, {int(lines.pin_spread_open.notna().sum())} with a Pinnacle spread opener")


def main():
    req = json.loads(Path(sys.argv[1]).read_text())
    OUT.mkdir(parents=True, exist_ok=True)
    if not KEY:
        (OUT / "ERROR.txt").write_text(f"No OddsPapi key in the environment (looked for {', '.join(KEY_NAMES)}).\n")
        raise SystemExit("no OddsPapi key in the environment")
    log(f"mode={req['mode']} key from secret {KEY_FROM}")
    {"probe": probe, "pull": pull, "update": update}[req["mode"]](req)


if __name__ == "__main__":
    main()
