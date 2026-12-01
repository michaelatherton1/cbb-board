"""Match OddsPapi NCAA fixtures to ESPN game ids (data/out/results_games.csv) by ET date (+/- 1 day) and team names.

    python experiments/pinnacle/match_fixtures.py <fixtures.json.gz> <results_games.csv> <out.csv>

Checked on 2026-27 through Nov 30: 1,302 of 1,302 graded games matched, no fixture used twice; OddsPapi lists the home
team first in 99.9% of non-neutral games, but orientation is taken per game from the names (p1_is_home).
"""
import difflib, gzip, json, re, sys
import pandas as pd

ALIAS = {"uconn": "connecticut", "ole miss": "mississippi", "umass": "massachusetts", "unlv": "nevada las vegas",
         "smu": "southern methodist", "tcu": "texas christian", "byu": "brigham young", "lsu": "louisiana state",
         "vcu": "virginia commonwealth", "ucf": "central florida", "utep": "texas el paso", "utsa": "texas san antonio",
         "uab": "alabama birmingham", "fiu": "florida international", "liu": "long island university",
         "njit": "new jersey institute of technology", "siue": "siu edwardsville", "umbc": "maryland baltimore county",
         "unc": "north carolina", "usc": "southern california", "ut martin": "tennessee martin",
         "pitt": "pittsburgh", "penn": "pennsylvania", "uic": "illinois chicago",
         "ul monroe": "louisiana monroe", "app state": "appalachian state", "queens university": "queens",
         "south carolina upstate": "usc upstate", "little rock": "arkansas little rock", "iu indianapolis": "iu indy",
         "ut rio grande valley": "utrgv", "ualbany": "university at albany", "american university": "american",
         "charleston": "college of charleston", "se louisiana": "southeastern louisiana"}


def norm(s):
    s = str(s).lower().replace("&", " and ").replace("'", "").replace("’", "")
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\bst\b", "state", s)
    s = re.sub(r"\bsaint\b", "state", s)
    s = " ".join(s.split())
    return ALIAS.get(s, s)


def _sim(a, f, side):
    s, full = f[f"participant{side}ShortName_n"], f[f"participant{side}Name_n"]
    if a == s:
        return 1.0
    if full.startswith(a + " ") or a == full:
        return 0.97
    return max(difflib.SequenceMatcher(None, a, s).ratio(), difflib.SequenceMatcher(None, a, full[:len(a) + 3]).ratio())


def match(fixtures, results, season=2027, min_score=0.85):
    """fixtures: list of OddsPapi fixture dicts (finished games used); results: results_games.csv frame.
    Returns one row per matched ESPN game_id, dropping any fixture matched to two games."""
    fx = pd.DataFrame(fixtures)
    if fx.empty:
        return pd.DataFrame()
    fx = fx[fx.statusId.isin([2]) | fx.statusId.isna()].copy()
    fx["et_date"] = pd.to_datetime(fx.startTime).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    for c in ("participant1ShortName", "participant2ShortName", "participant1Name", "participant2Name"):
        fx[c + "_n"] = fx[c].map(norm)
    r = results[results.season == season].copy() if "season" in results else results.copy()
    r["h"], r["w"] = r.home_name.map(norm), r.away_name.map(norm)
    by_date = {d: g for d, g in fx.groupby("et_date")}
    rows = []
    for g in r.itertuples():
        best = None
        day = pd.Timestamp(g.date_s)
        for d in (g.date_s, (day - pd.Timedelta(days=1)).strftime("%Y-%m-%d"), (day + pd.Timedelta(days=1)).strftime("%Y-%m-%d")):
            for f in (by_date[d].to_dict("records") if d in by_date else []):
                s1 = min(_sim(g.h, f, 1), _sim(g.w, f, 2))       # participant1 = ESPN home
                s2 = min(_sim(g.h, f, 2), _sim(g.w, f, 1))       # participant1 = ESPN away
                s, p1home = (s1, True) if s1 >= s2 else (s2, False)
                s -= 0.02 * (d != g.date_s)
                if best is None or s > best[0]:
                    best = (s, f, p1home)
        if best and best[0] >= min_score:
            s, f, p1home = best
            rows.append(dict(fixtureId=f["fixtureId"], startTime=f["startTime"], game_id=g.game_id, date_s=g.date_s,
                             home=g.home_name, away=g.away_name, neutral=g.neutral, p1_is_home=p1home,
                             p1=f["participant1Name"], p2=f["participant2Name"], score=round(s, 3)))
    m = pd.DataFrame(rows)
    if len(m):
        m = m[~m.fixtureId.duplicated(keep=False)]
    return m


if __name__ == "__main__":
    fx_path, res_path, out = sys.argv[1:4]
    res = pd.read_csv(res_path)
    m = match(json.load(gzip.open(fx_path, "rt")), res)
    print(f"matched {len(m)} of {int((res.season == 2027).sum())} graded games; score < 0.95: {int((m.score < 0.95).sum())}")
    m.to_csv(out, index=False)
