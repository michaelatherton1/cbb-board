"""Match OddsPapi NCAA fixtures to ESPN game ids (results_games.csv) by ET date and team names."""
import json, gzip, re, sys, difflib
import pandas as pd
P, RES, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
fx = pd.DataFrame(json.load(gzip.open(f"{P}/fixtures_ncaa_range.json.gz", "rt")))
fx = fx[fx.statusId.isin([2]) | fx.statusId.isna()]
fx["et"] = pd.to_datetime(fx.startTime).dt.tz_convert("America/New_York")
fx["et_date"] = fx.et.dt.strftime("%Y-%m-%d")
r = pd.read_csv(RES); r = r[r.season == 2027].copy()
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
    s = re.sub(r"\(.*?\)", " ", s); s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\bst\b", "state", s); s = re.sub(r"\bsaint\b", "state", s)
    s = " ".join(s.split())
    return ALIAS.get(s, s)
for c in ("participant1ShortName", "participant2ShortName", "participant1Name", "participant2Name"):
    fx[c + "_n"] = fx[c].map(norm)
r["h"], r["w"] = r.home_name.map(norm), r.away_name.map(norm)
def sim(a, row, side):
    s, f = row[f"participant{side}ShortName_n"], row[f"participant{side}Name_n"]
    if a == s: return 1.0
    if f.startswith(a + " ") or a == f: return 0.97
    return max(difflib.SequenceMatcher(None, a, s).ratio(), difflib.SequenceMatcher(None, a, f[:len(a) + 3]).ratio())
by_date = {d: g for d, g in fx.groupby("et_date")}
rows, used = [], set()
for g in r.itertuples():
    best = None
    for d in {g.date_s, (pd.Timestamp(g.date_s) - pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
              (pd.Timestamp(g.date_s) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")}:
        if d not in by_date: continue
        for f in by_date[d].itertuples(index=False):
            f = f._asdict()
            s_home1 = min(sim(g.h, f, 1), sim(g.w, f, 2))     # participant1 = ESPN home
            s_home2 = min(sim(g.h, f, 2), sim(g.w, f, 1))     # participant1 = ESPN away
            s, p1home = (s_home1, True) if s_home1 >= s_home2 else (s_home2, False)
            s -= 0.02 * (d != g.date_s)
            if best is None or s > best[0]:
                best = (s, f["fixtureId"], p1home, f["startTime"], f["participant1Name"], f["participant2Name"])
    if best and best[0] >= 0.85:
        rows.append(dict(game_id=g.game_id, date_s=g.date_s, home=g.home_name, away=g.away_name, neutral=g.neutral,
                         fixtureId=best[1], p1_is_home=best[2], startTime=best[3], p1=best[4], p2=best[5],
                         score=round(best[0], 3)))
m = pd.DataFrame(rows)
dup = m.fixtureId.duplicated(keep=False)
print("matched", len(m), "of", len(r), "| duplicate fixtureIds:", int(dup.sum()))
m = m[~dup]
print("kept", len(m), "| score<0.95:", int((m.score < 0.95).sum()), "| p1=home (non-neutral):",
      round(m[~m.neutral].p1_is_home.mean(), 3))
print(m[m.score < 0.95].sort_values("score")[["date_s", "home", "away", "p1", "p2", "score"]].head(25).to_string())
miss = r[~r.game_id.isin(m.game_id)]
print("unmatched sample:"); print(miss[["date_s", "home_name", "away_name"]].head(15).to_string())
m.to_csv(OUT, index=False)
