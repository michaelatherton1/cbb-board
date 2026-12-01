"""Player-based preseason projection (EXP-010a): who is on the roster, how good they were, how much they will play.

For a season s, everything comes from before s:
  * player value  = team pure net rating in s-1 + k * (shrunk Game Score per 100 poss - team mean), from s-1 box
                    scores (s-2 for players who sat out s-1). Transfers keep their old team's rating.
  * roster for s  = CollegeBasketballData.com (CBBD) roster, each player coded returning / transfer / sat / rated
                    freshman (recruit class s-1) / other.
  * minutes       = gradient-boosted expected floor share (team sums to 5), frozen as JSON trees.
  * development   = average change in value by category and years since the player started.
  * freshmen      = value from recruit rating; unrated newcomers get the average newcomer value.
  team projection = sum(minutes share / 5 * value), centered by season.

ProjPrior plugs it into model.walk_forward through the roster= hook: the O/D prior center becomes
    O0 = a_O + b_O * pri_O + c_O * proj,   D0 = a_D + b_D * pri_D + c_D * (-proj)
where pri is the production prior (make_prior). Tempo is unchanged; teams without CBBD roster rows keep the
production prior.

Pre-registered rules (experiments/LOG.md, EXP-010a):
  * portal era: from season 2022, last-season transfers (minutes in s-1 for another team) are coded for the minutes
    model as eligible transfers who play (the code of transfers who sat out a year and are now eligible); their
    value uses the transfer development bump, not the sit-out one. 2021 and earlier unchanged.
  * freshmen without an athleteId link are matched to season-s rosters by normalized name + committed team.

    python cbb/projection.py fit 2014 2020      # refit every sub-model on 2014-2020, write the frozen files
"""
import json, os, re, sys, unicodedata
from dataclasses import fields, replace
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from model import Params, SeasonModel, make_prior, season_conf, season_teams  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data"
COEFS = DATA / "projection_coefs.json"
CHAIN_START = 2010          # first season of the rating chain (as walk_forward(start=2010) / backtest.run)
FIRST_SEASON = 2014         # first season that gets a projection (needs s-1 and s-2 box scores + rosters)
PORTAL_FROM = 2022
M0 = 250.0                  # minutes of shrinkage toward the bench average Game Score
MIN_HIST = 40               # minutes in a past season to count as history
CATS = ("ret", "trn", "sat", "fr", "oth")
CAT_CODE = {c: i for i, c in enumerate(CATS)}
FEATURES = ["catc", "h_min", "h_gp", "h_v", "h_ms", "h_mpg", "h_same", "exp", "rating", "height", "tm_hist_ms"]
GBM_KW = dict(max_iter=200, learning_rate=0.05, max_leaf_nodes=15, categorical_features=[0], random_state=0)
BOX_COLS = ["athlete_id", "team_id", "game_id", "minutes", "points", "field_goals_made", "field_goals_attempted",
            "three_point_field_goals_made", "free_throws_made", "free_throws_attempted", "offensive_rebounds",
            "defensive_rebounds", "assists", "steals", "blocks", "turnovers", "fouls"]


def default_cbbd_dir():
    return Path(os.environ.get("CBBD_DIR", DATA / "cbbd"))


def params_dict(p):
    return {f.name: getattr(p, f.name) for f in fields(Params)}


# ---------------------------------------------------------------- team ratings (production chain + pure in-season)
class RatingChain:
    """Production end-of-season ratings, chained from CHAIN_START exactly as walk_forward does without a roster
    override, plus a 'pure' in-season rating (prior at zero, strength 1). Season y only ever uses games of
    seasons <= y."""

    def __init__(self, games, p: Params):
        self.games, self.p = games, p
        self.seasons = sorted(s for s in games.season.unique() if s >= CHAIN_START)
        self.final, self.prior, self.tables = {}, {}, {}

    def _final(self, y):
        if y in self.final:
            return self.final[y]
        prev = [s for s in self.seasons if s < y]
        last = self._final(prev[-1]) if prev else None
        gs = self.games[(self.games.season == y) & self.games.d1]
        teams = season_teams(gs)
        pr = make_prior(last, teams, self.p, conf=season_conf(gs))
        sm = SeasonModel(gs, teams, pr, self.p)
        self.final[y] = sm.solve(gs.date.max() + pd.Timedelta(days=1))
        self.prior[y] = (pr, last is not None)
        return self.final[y]

    def table(self, y):
        """season, team_id, pure_O, pure_D, pure_net, adj_t (production final tempo), pri_O, pri_D (production prior)."""
        if y in self.tables:
            return self.tables[y]
        if y not in self.seasons:
            raise KeyError(f"no games for season {y}")
        fin = self._final(y)
        gs = self.games[(self.games.season == y) & self.games.d1]
        teams = fin.teams
        n = len(teams)
        zero = dict(mu=fin.mu, hca=fin.hca, hca_nc=fin.hca_nc, O=np.zeros(n), D=np.zeros(n), mu_t=fin.mu_t,
                    T=np.zeros(n))
        # weak prior centered on average: plain ridge of strength 1 on O and D (no separate style penalty)
        rz = SeasonModel(gs, teams, zero, replace(self.p, lam_eff=1.0, lam_style=None)).solve(
            gs.date.max() + pd.Timedelta(days=1))
        fr = fin.frame().set_index("team_id")
        d = pd.DataFrame({"season": y, "team_id": teams, "pure_O": rz.O - rz.O.mean(), "pure_D": rz.D - rz.D.mean(),
                          "adj_t": fr.adj_t.reindex(teams).to_numpy()})
        d["pure_net"] = d.pure_O - d.pure_D
        pr, has = self.prior[y]
        d["pri_O"] = pr["O"] if has else np.nan
        d["pri_D"] = pr["D"] if has else np.nan
        self.tables[y] = d
        return d


# ---------------------------------------------------------------- player seasons and values
def player_seasons(years, tt, data_dir=DATA):
    """Per (season, athlete, team) box-score sums for D-I teams, with team pure net and tempo of that season."""
    ps = []
    for s in years:
        b = pd.read_parquet(Path(data_dir) / f"player_box_{s}.parquet", columns=BOX_COLS)
        b = b.dropna(subset=["athlete_id", "minutes"])
        b = b[b.minutes > 0]
        b["athlete_id"] = b.athlete_id.astype(int)
        b["team_id"] = b.team_id.astype(int)
        a = b.groupby(["athlete_id", "team_id"]).agg(gp=("game_id", "nunique"),
                                                      **{c: (c, "sum") for c in BOX_COLS[3:]}).reset_index()
        a = a.join(b.groupby("team_id").game_id.nunique().rename("team_gp"), on="team_id")
        a["season"] = s
        ps.append(a)
    P = pd.concat(ps, ignore_index=True)
    P = P.merge(tt[["season", "team_id", "pure_net", "adj_t"]], on=["season", "team_id"], how="inner")
    P["gmsc"] = (P.points + 0.4 * P.field_goals_made - 0.7 * P.field_goals_attempted
                 - 0.4 * (P.free_throws_attempted - P.free_throws_made) + 0.7 * P.offensive_rebounds
                 + 0.3 * P.defensive_rebounds + P.steals + 0.7 * P.assists + 0.7 * P.blocks - 0.4 * P.fouls
                 - P.turnovers)
    P["poss"] = P.minutes / 40 * P.adj_t
    P["tm_min"] = P.groupby(["season", "team_id"]).minutes.transform("sum")
    P["ms"] = 5 * P.minutes / P.tm_min          # share of a 5-man floor (team sums to 5)
    P["mpg"] = P.minutes / P.team_gp
    P["raw"] = 100 * P.gmsc / P.poss
    return P


def _team_wmean(P, col):
    key = [P.season, P.team_id]
    return (P.minutes * P[col]).groupby(key).transform("sum") / P.minutes.groupby(key).transform("sum")


def bench_level(P):
    small = P.minutes < 200
    return float(np.average(P.raw[small], weights=P.minutes[small]))


def fit_k(P, seasons):
    """Team pure net per unit of minutes-weighted Game Score/100, on the given team seasons."""
    T = P.assign(w_raw=_team_wmean(P, "raw")).drop_duplicates(["season", "team_id"])
    T = T[T.season.isin(seasons)]
    return float(np.polyfit(T.w_raw, T.pure_net, 1)[0])


def add_values(P, k, bench, m0=M0):
    P = P.copy()
    P["raw_sh"] = (P.minutes * P.raw + m0 * bench) / (P.minutes + m0)
    P["v"] = P.pure_net + k * (P.raw_sh - _team_wmean(P, "raw_sh"))
    return P


def history(P):
    """One row per (season, athlete): team where he played most, total minutes/games, that team's value/share."""
    return P.sort_values("minutes", kind="stable").groupby(["season", "athlete_id"]).agg(
        team=("team_id", "last"), min=("minutes", "sum"), gp=("gp", "sum"), v=("v", "last"), ms=("ms", "last"),
        mpg=("mpg", "last"), tnet=("pure_net", "last")).reset_index()


# ---------------------------------------------------------------- CBBD rosters and recruits
_SUFFIX = {"jr", "sr", "ii", "iii", "iv", "v"}


def norm_name(s):
    """'A.J. Smith-Jones Jr.' -> 'ajsmithjones' (accents, punctuation, spacing and suffixes ignored)."""
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"['`.’]", "", s)
    toks = [t for t in re.split(r"[^a-z]+", s) if t and t not in _SUFFIX]
    return "".join(toks)


def read_cbbd(d, name):
    """<name>.parquet (one file, all seasons: the research pull) or <name>_<year>.parquet files (the committed
    production pull, cbb/cbbd_fetch.py) concatenated. FileNotFoundError if neither exists."""
    d = Path(d)
    if (d / f"{name}.parquet").exists():
        return pd.read_parquet(d / f"{name}.parquet")
    parts = sorted(d.glob(f"{name}_[0-9][0-9][0-9][0-9].parquet"))
    if not parts:
        raise FileNotFoundError(f"no {name}.parquet or {name}_<year>.parquet in {d}")
    return pd.concat([pd.read_parquet(f) for f in parts], ignore_index=True)


def match_version(name_match):
    """Name-matching setting -> None (off), 'v1' (pre-registered rule; True means v1) or 'v2'."""
    if name_match in (False, None, "off", "none"):
        return None
    return "v2" if name_match in ("v2", 2) else "v1"


class CBBD:
    """Read-only CBBD files: rosters (season s), recruits (class s-1), team id map (CBBD id -> ESPN id).

    name_match: True / 'v1' (pre-registered rule), 'v2' (name_match_v2) or False (athleteId links only)."""

    def __init__(self, cbbd_dir=None, name_match=True):
        d = Path(cbbd_dir) if cbbd_dir is not None else default_cbbd_dir()
        ro = read_cbbd(d, "rosters")
        ro["aid"] = pd.to_numeric(ro.sourceId, errors="coerce")
        ro["tid"] = pd.to_numeric(ro.teamSourceId, errors="coerce")
        self.ro = ro
        self.rec = read_cbbd(d, "recruiting_players")
        teams = pd.read_parquet(d / "teams.parquet")
        self.cb2espn = dict(zip(teams.id, pd.to_numeric(teams.sourceId, errors="coerce")))
        self.idmap = ro.dropna(subset=["aid"]).drop_duplicates("id").set_index("id").aid
        self.name_match = name_match
        self.match_stats = {}

    def roster(self, s, teams):
        r = self.ro[(self.ro.team_season == s) & self.ro.tid.isin(teams)]
        r = r[["tid", "aid", "startSeason", "height", "position"]].dropna(subset=["aid", "tid"])
        r = r.drop_duplicates(["tid", "aid"]).rename(columns={"tid": "team_id", "aid": "athlete_id"})
        r["athlete_id"] = r.athlete_id.astype(int)
        r["team_id"] = r.team_id.astype(int)
        r["season"] = s
        return r

    def recruits(self, s, teams=None, match=None):
        """Recruits known before season s (classes <= s-1) with an ESPN athlete id, deduped by athlete (best rating).

        athleteId links come first; class s-1 recruits without one are matched by name + committed team on the
        season-s roster (pre-registered rule; v2 also falls back to any roster of `teams`).
        match: name-matching setting for this call (None = the instance setting)."""
        rec = self.rec[self.rec.year <= s - 1].copy()
        rec["aid"] = rec.athleteId.map(self.idmap)
        ver = match_version(self.name_match if match is None else match)
        if ver:
            rec = name_match(rec, self.ro, self.cb2espn, s, self.match_stats, version=ver, teams=teams)
        rec = rec.dropna(subset=["aid"]).sort_values("rating", ascending=False).drop_duplicates("aid")
        return rec[["aid", "year", "stars", "rating", "ranking"]].rename(columns={"aid": "athlete_id", "year": "rec_year"})


def name_match(rec, ro, cb2espn, s, stats=None, version="v1", teams=None):
    """Fill aid for class s-1 recruits without a link: unique normalized-name match on the committed team's
    season-s roster (v1, the pre-registered rule). version="v2": name_match_v2 (nicknames, initials, spelling,
    hyphenated / middle names, committed-team fallback restricted to `teams`)."""
    if version in ("v2", 2):
        return name_match_v2(rec, ro, cb2espn, s, stats, teams=teams)
    rec = rec.copy()
    need = (rec.year == s - 1) & rec.aid.isna()
    cls = rec[rec.year == s - 1]
    if not need.any():
        if stats is not None:
            stats[s] = dict(cls=int(len(cls)), linked=int(cls.aid.notna().sum()), unlinked=0, matched=0)
        return rec
    r = ro[(ro.team_season == s)].dropna(subset=["aid", "tid"])
    r = r.assign(key=r.name.map(norm_name), tid=r.tid.astype(int))
    r = r.drop_duplicates(["tid", "aid"])
    cnt = r.groupby(["tid", "key"]).aid.transform("size")
    lookup = r[cnt == 1].set_index(["tid", "key"]).aid
    team = rec.loc[need, "committedTo_id"].map(cb2espn)
    keys = rec.loc[need, "name"].map(norm_name)
    hit = [lookup.get((int(t), k), np.nan) if pd.notna(t) and k else np.nan for t, k in zip(team, keys)]
    rec.loc[need, "aid"] = hit
    if stats is not None:
        stats[s] = dict(cls=int(len(cls)), linked=int(cls.aid.notna().sum()), unlinked=int(need.sum()),
                        matched=int(pd.notna(hit).sum()))
    return rec


# ---- v2 matching: same idea, looser names, guarded by "first-year on the season-s roster" and uniqueness
# Linked recruits (athleteId) of classes 2013-2025 are first-year players (roster startSeason == s) in 100% of cases
# and on the committed team in > 99%; validation against those links is in tests/test_projection.py and the LOG.
NICK = {  # first-name forms that are not prefixes of each other -> one canonical form
    "mike": "michael", "mikey": "michael", "joe": "joseph", "joey": "joseph", "nate": "nathan", "nathaniel": "nathan",
    "nick": "nicholas", "nicolas": "nicholas", "nic": "nicholas", "nico": "nicholas", "jake": "jacob",
    "dave": "david", "luke": "lucas", "drew": "andrew", "andy": "andrew", "tony": "anthony", "ant": "anthony",
    "bob": "robert", "bobby": "robert", "rob": "robert", "robbie": "robert", "bill": "william", "billy": "william",
    "will": "william", "willie": "william", "jim": "james", "jimmy": "james",
    "chris": "christopher", "cam": "cameron", "camron": "cameron",
    "matt": "matthew", "mathew": "matthew", "josh": "joshua", "zach": "zachary", "zack": "zachary", "zac": "zachary",
    "sam": "samuel", "sammy": "samuel", "dan": "daniel", "danny": "daniel", "alex": "alexander", "ben": "benjamin",
    "benji": "benjamin", "tom": "thomas", "tommy": "thomas", "steve": "steven", "stephen": "steven",
    "jon": "jonathan", "johnathan": "jonathan", "jonathon": "jonathan", "johnny": "john",
    "ed": "edward", "eddie": "edward", "greg": "gregory", "jeff": "jeffrey", "geoff": "jeffrey",
    "pat": "patrick", "rick": "richard", "ricky": "richard", "rich": "richard",
    "ron": "ronald", "ronnie": "ronald", "don": "donald", "donnie": "donald", "ken": "kenneth", "kenny": "kenneth",
    "larry": "lawrence", "terry": "terrence", "terence": "terrence", "fred": "frederick", "freddie": "frederick",
    "vince": "vincent", "mitch": "mitchell", "phil": "philip", "phillip": "philip", "doug": "douglas",
    "wes": "wesley", "dom": "dominic", "dominick": "dominic", "dominique": "dominic", "mo": "mohamed",
    "mohammed": "mohamed", "muhammad": "mohamed", "mohammad": "mohamed", "mouhamed": "mohamed",
    "tre": "trey", "trae": "trey", "jj": "j", "aj": "a", "cj": "c", "dj": "d", "ej": "e", "rj": "r", "tj": "t",
    "kj": "k", "pj": "p", "bj": "b", "jt": "j", "jd": "j",
}
_INITIALS = {k for k, v in NICK.items() if len(v) == 1}


def name_tokens(s):
    """'A.J. Smith-Jones Jr.' -> ['aj', 'smith', 'jones'] (accents, punctuation and suffixes dropped)."""
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return []
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"['`.’]", "", s)
    return [t for t in re.split(r"[^a-z]+", s) if t and t not in _SUFFIX]


def _canon_first(t):
    return NICK.get(t, t)


def canon_key(tokens):
    """Canonical full-name key: canonical first name + the rest ('Cam Johnson' == 'Cameron Johnson')."""
    return (_canon_first(tokens[0]) + "".join(tokens[1:])) if tokens else ""


def _edit1(a, b):
    """True if a and b differ by at most one insertion, deletion or substitution."""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la > lb:
        a, b, la, lb = b, a, lb, la
    i = 0
    while i < la and a[i] == b[i]:
        i += 1
    return a[i + (la == lb):] == b[i + 1:]


def first_compatible(a, b):
    """Two first-name tokens that can be the same person (given the same last name on the same roster)."""
    if not a or not b:
        return False
    ca, cb = _canon_first(a), _canon_first(b)
    if ca == cb:
        return True
    if a in _INITIALS or b in _INITIALS:              # 'TJ Maston' ~ 'Terry Maston': first letters agree
        return a[0] == b[0]
    short, long_ = sorted((a, b), key=len)
    if len(short) >= 3 and long_.startswith(short):  # Lat/Lattimore, Santi/Santiago, Kordel/Kordelius
        return True
    return min(len(a), len(b)) >= 4 and _edit1(a, b)  # Rakeem/Rahkeem, Ahmed/Ahmad, Denzel/Denzell


def last_compatible(ta, tb):
    """Last names agree: the last token of one is among the other's non-first tokens (hyphenated or middle
    names), or the last tokens differ by one letter (min length 5)."""
    if len(ta) < 2 or len(tb) < 2:
        return False
    la, lb = ta[-1], tb[-1]
    if la in tb[1:] or lb in ta[1:]:
        return True
    return min(len(la), len(lb)) >= 5 and _edit1(la, lb)


def name_match_v2(rec, ro, cb2espn, s, stats=None, teams=None, height_tol=3.0):
    """v2: fill aid for class s-1 recruits without an athleteId link, in three passes; each pass assigns only
    unique candidates and never a player who is already linked or matched:
      A  exact normalized name on the committed team's season-s roster (the v1 rule);
      B  committed team, first-year players (startSeason == s): compatible first and last names
         (nicknames Cam/Cameron, Ant/Anthony, initials TJ/Terry, one-letter spellings, hyphenated/middle names);
      C  committed-team fallback (decommits / no committed team): a first-year player on any season-s roster of
         `teams` (the D-I teams being projected; all rosters if None) with the same canonical full name, where that
         name is unique among ALL season-s roster players and among the class's recruits, and heights agree within
         height_tol inches when both are known.
    stats[s] gets cls / linked / unlinked / matched plus matched_A / _B / _C."""
    rec = rec.copy()
    need = (rec.year == s - 1) & rec.aid.isna()
    cls = rec[rec.year == s - 1]
    st = dict(cls=int(len(cls)), linked=int(cls.aid.notna().sum()), unlinked=int(need.sum()), matched=0,
              matched_A=0, matched_B=0, matched_C=0)
    if not need.any():
        if stats is not None:
            stats[s] = st
        return rec
    r = ro[(ro.team_season == s)].dropna(subset=["aid", "tid"])
    r = r.assign(tid=r.tid.astype(int)).drop_duplicates(["tid", "aid"])
    r = r.assign(tok=r.name.map(name_tokens))
    r = r.assign(key=r.tok.map(lambda t: "".join(t)), ckey=r.tok.map(canon_key),
                 first_year=(pd.to_numeric(r.startSeason, errors="coerce") == s) if "startSeason" in r else True)
    taken = set(rec.loc[rec.aid.notna() & rec.year.isin([s - 1]), "aid"].astype(float))
    by_team = {t: g for t, g in r.groupby("tid")}
    n_all = r.drop_duplicates("aid").ckey.value_counts()                 # every season-s roster player, any team
    fy = r[r.first_year]
    if teams is not None:
        fy = fy[fy.tid.isin(set(int(t) for t in teams))]
    fy_by_ckey = fy.groupby("ckey")
    idx = rec.index[need]
    team = rec.loc[idx, "committedTo_id"].map(cb2espn)
    toks = rec.loc[idx, "name"].map(name_tokens)
    n_rec = cls.name.map(lambda x: canon_key(name_tokens(x))).value_counts()
    hgt = pd.to_numeric(rec.loc[idx, "heightInches"], errors="coerce") if "heightInches" in rec else pd.Series(np.nan, idx)
    found = {}

    def assign(i, aid, tag):
        found[i] = (float(aid), tag)

    # pass A then B (committed team)
    for i in idx:
        t, tk = team[i], toks[i]
        if pd.isna(t) or not tk or int(t) not in by_team:
            continue
        g = by_team[int(t)]
        a = g[g.key == "".join(tk)]
        if len(a) == 1:
            assign(i, a.aid.iloc[0], "A")
            continue
        if len(a) > 1:
            continue
        b = g[g.first_year & g.tok.map(lambda x: len(x) >= 2 and last_compatible(tk, x) and first_compatible(tk[0], x[0]))]
        if len(b) == 1:
            assign(i, b.aid.iloc[0], "B")
    # pass C (any roster, strict name)
    for i in idx:
        if i in found or len(toks[i]) < 2:
            continue
        ck = canon_key(toks[i])
        if ck not in fy_by_ckey.groups or n_all.get(ck, 0) != 1 or n_rec.get(ck, 0) != 1:
            continue
        c = fy_by_ckey.get_group(ck)
        if len(c) != 1:
            continue
        h = c.height.iloc[0] if "height" in c else np.nan
        if pd.notna(hgt[i]) and pd.notna(h) and abs(float(hgt[i]) - float(h)) > height_tol:
            continue
        assign(i, c.aid.iloc[0], "C")
    # an aid claimed twice, or already linked, is dropped
    claims = pd.Series([a for a, _ in found.values()]).value_counts()
    for i, (a, tag) in list(found.items()):
        if a in taken or claims.get(a, 0) > 1:
            del found[i]
    for i, (a, tag) in found.items():
        rec.loc[i, "aid"] = a
        st["matched_" + tag] += 1
    st["matched"] = len(found)
    if stats is not None:
        stats[s] = st
    return rec


# ---------------------------------------------------------------- roster rows for one season
def roster_rows(s, teams, cbbd, H, portal_from=PORTAL_FROM, match=None):
    """Season-s roster rows with category, s-1 / s-2 history and minutes-model features."""
    R = cbbd.roster(s, teams)
    R = R.merge(cbbd.recruits(s, teams, match), on="athlete_id", how="left")
    R["fresh_rec"] = R.rec_year == s - 1
    R.loc[R.rec_year.notna() & ~R.fresh_rec, ["stars", "rating", "ranking"]] = np.nan
    return categorize(R, H, portal_from)


def categorize(R, H, portal_from=PORTAL_FROM):
    """Attach s-1/s-2 history from H (output of history()) and code each player; R holds one season."""
    H1 = H.assign(season=H.season + 1).add_prefix("p1_").rename(columns={"p1_season": "season", "p1_athlete_id": "athlete_id"})
    H2 = H.assign(season=H.season + 2).add_prefix("p2_").rename(columns={"p2_season": "season", "p2_athlete_id": "athlete_id"})
    R = R.merge(H1, on=["season", "athlete_id"], how="left").merge(H2, on=["season", "athlete_id"], how="left")
    has1 = R.p1_min.fillna(0) >= MIN_HIST
    has2 = (~has1) & (R.p2_min.fillna(0) >= MIN_HIST)
    R["cat"] = np.select([has1 & (R.p1_team == R.team_id), has1, has2, R.fresh_rec.fillna(False).astype(bool)],
                         ["ret", "trn", "sat", "fr"], "oth")
    for c in ["team", "min", "gp", "v", "ms", "mpg", "tnet"]:
        R["h_" + c] = np.where(has1, R["p1_" + c], np.where(has2, R["p2_" + c], np.nan))
    R["h_same"] = (R.h_team == R.team_id).astype(float)
    R["exp"] = (R.season - R.startSeason).clip(0, 6)
    R["catc"] = R.cat.map(CAT_CODE)
    if portal_from is not None:
        # portal era: last-season transfers play right away -> minutes coded like eligible (sat-out) transfers
        R.loc[(R.season >= portal_from) & (R.cat == "trn"), "catc"] = CAT_CODE["sat"]
    R["tm_hist_ms"] = R.groupby(["season", "team_id"]).h_ms.transform(lambda x: x.fillna(0).sum())
    return R


# ---------------------------------------------------------------- minutes model as JSON trees
def export_gbm(m, features):
    """HistGradientBoostingRegressor -> plain JSON (exact predictions with predict_trees, no sklearn needed)."""
    known, f_idx_map = m._bin_mapper.make_known_categories_bitsets()

    def bits(row):
        return [int(c) for c in range(32 * len(row)) if (int(row[c // 32]) >> (c % 32)) & 1]

    cat_feats = [int(i) for i in np.nonzero(m.is_categorical_)[0]] if m.is_categorical_ is not None else []
    trees = []
    for it in m._predictors:
        (pr,) = it
        nd = pr.nodes
        cat_left = {int(i): bits(pr.raw_left_cat_bitsets[nd["bitset_idx"][i]])
                    for i in np.nonzero(nd["is_categorical"] & (nd["is_leaf"] == 0))[0]}
        trees.append(dict(feature=nd["feature_idx"].astype(int).tolist(), threshold=nd["num_threshold"].astype(float).tolist(),
                          missing_left=nd["missing_go_to_left"].astype(int).tolist(), left=nd["left"].astype(int).tolist(),
                          right=nd["right"].astype(int).tolist(), is_leaf=nd["is_leaf"].astype(int).tolist(),
                          value=nd["value"].astype(float).tolist(), cat_left={str(k): v for k, v in cat_left.items()}))
    return dict(features=list(features), baseline=float(np.ravel(m._baseline_prediction)[0]),
                known_categories={str(f): bits(known[f_idx_map[f]]) for f in cat_feats},
                n_iter=int(m.n_iter_), trees=trees)


def predict_trees(js, X):
    """Exact re-implementation of HistGradientBoostingRegressor.predict for an export_gbm() model."""
    X = np.asarray(X, dtype=np.float64)
    n = len(X)
    out = np.zeros(n) + js["baseline"]
    known = {int(f): set(v) for f, v in js["known_categories"].items()}
    for t in js["trees"]:
        feat, thr = np.asarray(t["feature"]), np.asarray(t["threshold"], dtype=np.float64)
        mleft, leaf = np.asarray(t["missing_left"], bool), np.asarray(t["is_leaf"], bool)
        left, right, value = np.asarray(t["left"]), np.asarray(t["right"]), np.asarray(t["value"], dtype=np.float64)
        cat_left = {int(k): set(v) for k, v in t["cat_left"].items()}
        idx = np.zeros(n, dtype=int)
        while True:
            act = np.nonzero(~leaf[idx])[0]
            if not len(act):
                break
            nd = idx[act]
            x = X[act, feat[nd]]
            nan = np.isnan(x)
            go_left = np.where(nan, mleft[nd], x <= thr[nd])
            for j in np.nonzero(~nan)[0]:
                k = nd[j]
                if k in cat_left:
                    v = x[j]
                    if v < 0:
                        go_left[j] = mleft[k]
                    elif int(v) in cat_left[k]:
                        go_left[j] = True
                    elif int(v) in known.get(int(feat[k]), set()):
                        go_left[j] = False
                    else:
                        go_left[j] = mleft[k]
            idx[act] = np.where(go_left, left[nd], right[nd])
        out = out + value[idx]
    return out


# ---------------------------------------------------------------- value assignment and team projection
def v_hat(R, co):
    """Expected season-s value per roster row from the frozen development bumps / freshman line / newcomer value."""
    v = np.full(len(R), co["v_oth"], dtype=float)
    expk = R.exp.clip(1, 4).to_numpy()
    for c in ("ret", "trn", "sat"):
        m = (R.cat == c).to_numpy()
        bump = pd.Series(expk[m]).map({int(a): b for a, b in co["dev"][c].items()}).fillna(0).to_numpy()
        v[m] = R.h_v.to_numpy()[m] + bump
    m = (R.cat == "fr").to_numpy()
    v[m] = np.polyval(co["fr"], R.rating.to_numpy()[m])
    return v


def team_projection(R, m_hat, v):
    """Centered team projection (pts/100 net) from per-row raw expected minutes and values; one season in R."""
    R = R[["season", "team_id"]].copy()
    R["m"] = np.clip(m_hat, 0, None)
    R["m"] = 5 * R.m / R.groupby("team_id").m.transform("sum")
    R["contrib"] = R.m / 5 * v
    g = R.groupby("team_id").contrib.sum()
    return g - g.mean()


# ---------------------------------------------------------------- fit (every sub-model) and freeze
def fit(seasons, games=None, cbbd_dir=None, p=None, data_dir=DATA, name_match=True, portal_from=PORTAL_FROM,
        verbose=True):
    """Refit player value, expected minutes, development bumps, freshman/newcomer values and the blend on `seasons`.

    games are sliced to season <= max(seasons) before anything runs; box scores, rosters and recruits are only
    read for seasons <= max(seasons). The minutes model used for the blend regression is season-out (as in the
    research); the frozen one is fit on all `seasons`. Returns (coefs dict, minutes-model dict)."""
    from sklearn.ensemble import HistGradientBoostingRegressor
    seasons = sorted(int(s) for s in seasons)
    top = max(seasons)
    if games is None:
        games = pd.read_parquet(Path(data_dir) / "games.parquet")
    games = games[games.season <= top].copy()                       # slice BEFORE anything runs
    if p is None:
        from backtest import load_params
        p = load_params()
    log = print if verbose else (lambda *a, **k: None)
    chain = RatingChain(games, p)
    years = list(range(min(seasons) - 2, top + 1))
    tt = pd.concat([chain.table(y) for y in years], ignore_index=True)
    P = player_seasons(years, tt, data_dir)
    bench = bench_level(P)
    k = fit_k(P, [s - 1 for s in seasons])
    P = add_values(P, k, bench)
    H = history(P)
    cb = CBBD(cbbd_dir, name_match=name_match)
    R = pd.concat([roster_rows(s, tt[tt.season == s].team_id, cb, H[H.season <= s - 1], portal_from) for s in seasons],
                  ignore_index=True)
    cur = P[["season", "athlete_id", "team_id", "ms", "v", "minutes"]].rename(columns={"ms": "a_ms", "v": "a_v", "minutes": "a_min"})
    R = R.merge(cur, on=["season", "athlete_id", "team_id"], how="left")
    R["a_ms"] = R.a_ms.fillna(0.0)
    log(f"k={k:.4f} bench={bench:.4f}; roster rows {len(R)}; category share of floor time "
        f"{(R.groupby('cat').a_ms.sum() / R.a_ms.sum()).round(3).to_dict()}")

    def gbm(rows):
        return HistGradientBoostingRegressor(**GBM_KW).fit(R.loc[rows, FEATURES], R.loc[rows, "a_ms"])

    # minutes: season-out predictions for the blend regression, all-season model frozen
    R["m_raw"] = np.nan
    for s in seasons:
        others = [t for t in seasons if t != s]
        R.loc[R.season == s, "m_raw"] = gbm(R.season.isin(others)).predict(R.loc[R.season == s, FEATURES])
    final = gbm(R.season.isin(seasons))
    minutes = export_gbm(final, FEATURES)
    chk = predict_trees(minutes, R[FEATURES])
    assert np.array_equal(chk, final.predict(R[FEATURES])), "JSON minutes model does not reproduce sklearn"

    # values (minutes-weighted, actual season-s value as target)
    f = R[R.a_v.notna()]
    dev = {}
    for c in ("ret", "trn", "sat"):
        d = f[f.cat == c]
        dev[c] = {str(int(a)): float(b) for a, b in d.groupby(d.exp.clip(1, 4)).apply(
            lambda g: np.average(g.a_v - g.h_v, weights=g.h_min), include_groups=False).items()}
    fr = f[f.cat == "fr"]
    b_fr = np.polyfit(fr.rating, fr.a_v, 1, w=np.sqrt(fr.a_min))
    oth = f[f.cat == "oth"]
    v_oth = float(np.average(oth.a_v, weights=oth.a_min))
    co = dict(dev=dev, fr=[float(x) for x in b_fr], v_oth=v_oth)
    R["v_hat"] = v_hat(R, co)

    # blend: pure in-season O/D ~ production prior + projection (season-out minutes)
    proj = pd.concat([team_projection(g, g.m_raw.to_numpy(), g.v_hat.to_numpy()).rename("proj").reset_index().assign(season=s)
                      for s, g in R.groupby("season")], ignore_index=True)
    d = tt[tt.season.isin(seasons)].merge(proj, on=["season", "team_id"], how="left").dropna(subset=["pri_O", "proj"])
    blend = {}
    for c, sign in (("O", 1.0), ("D", -1.0)):
        A = np.c_[np.ones(len(d)), d["pri_" + c], sign * d.proj]
        blend[c] = [float(x) for x in np.linalg.lstsq(A, d["pure_" + c], rcond=None)[0]]
    mins = R[["season", "team_id"]].assign(m=R.m_raw.clip(lower=0))
    mins = 5 * mins.m / mins.groupby(["season", "team_id"]).m.transform("sum")
    coefs = dict(
        experiment="EXP-010a", fit_seasons=seasons, first_season=FIRST_SEASON, portal_from=portal_from,
        name_match=name_match, M0=M0, min_hist=MIN_HIST, bench=bench, k=k, **co, blend=blend,
        rating_params=params_dict(p), features=FEATURES, gbm=GBM_KW,
        diagnostics=dict(n_rows=int(len(R)), n_team_seasons=int(len(d)), minutes_n_iter=int(final.n_iter_),
                         minutes_corr_season_out=float(np.corrcoef(mins, R.a_ms)[0, 1]),
                         name_match=getattr(cb, "match_stats", {})))
    log(f"dev {dev}\nfreshman v = {b_fr[1]:.3f} + {b_fr[0]:.3f}*rating; other newcomers {v_oth:.3f}\n"
        f"blend O {np.round(blend['O'], 3).tolist()} D {np.round(blend['D'], 3).tolist()}")
    return coefs, minutes


def save(coefs, minutes, path=COEFS):
    path = Path(path)
    mpath = path.with_name(path.stem + "_minutes.json")
    coefs = dict(coefs, minutes_model=mpath.name)
    path.write_text(json.dumps(coefs, indent=1))
    mpath.write_text(json.dumps(minutes, separators=(",", ":")))
    return path, mpath


def load(path=COEFS):
    path = Path(path)
    coefs = json.loads(path.read_text())
    minutes = json.loads((path.parent / coefs["minutes_model"]).read_text())
    return coefs, minutes


# ---------------------------------------------------------------- frozen projection for any season
class Projection:
    """Frozen projection: team_id -> centered projection for season s, from data before s only.

    name_match / live_from: freshman name matching for seasons >= live_from ('v1', 'v2'; default: the coefs'
    setting, i.e. the pre-registered v1 rule, for every season)."""

    def __init__(self, coefs, minutes, cbbd_dir=None, games=None, data_dir=DATA, name_match=None, live_from=None):
        self.co, self.minutes, self.data_dir = coefs, minutes, Path(data_dir)
        if games is None:
            games = pd.read_parquet(self.data_dir / "games.parquet")
        rp = coefs["rating_params"]
        self.chain = RatingChain(games, Params(**{k: v for k, v in rp.items() if k in {f.name for f in fields(Params)}}))
        self.cbbd = CBBD(cbbd_dir, name_match=coefs.get("name_match", True))
        self.portal_from = coefs.get("portal_from", PORTAL_FROM)
        self.live_match, self.live_from = name_match, live_from
        self.rows = {}

    def match_for(self, s):
        """Name-matching setting used for season s."""
        if self.live_match is not None and (self.live_from is None or s >= self.live_from):
            return self.live_match
        return self.cbbd.name_match

    def roster_rows(self, s, teams):
        """Season-s roster rows with features, m_hat (raw) and v_hat; uses seasons s-2, s-1 and the season-s roster."""
        years = [y for y in (s - 2, s - 1) if y in self.chain.seasons]
        if s - 1 not in years:
            return None
        tt = pd.concat([self.chain.table(y) for y in years], ignore_index=True)
        P = add_values(player_seasons(years, tt, self.data_dir), self.co["k"], self.co["bench"], self.co.get("M0", M0))
        R = roster_rows(s, teams, self.cbbd, history(P), self.portal_from, self.match_for(s))
        if R.empty:
            return R
        R["m_raw"] = predict_trees(self.minutes, R[self.minutes["features"]])
        R["v_hat"] = v_hat(R, self.co)
        return R

    def project(self, s, teams):
        R = self.roster_rows(s, teams)
        self.rows[s] = R
        if R is None or R.empty:
            return pd.Series(dtype=float)
        return team_projection(R, R.m_raw.to_numpy(), R.v_hat.to_numpy())


def sched_conf(s, data_dir=DATA):
    """Season-s conference map (team_id -> conference id) from that season's schedule (prep.conf_map), or None if
    the schedule file is missing. Unlike a map built from games already played, it is complete on opening day."""
    import prep
    f = Path(data_dir) / f"sched_{s}.parquet"
    if not f.exists():
        return None
    return prep.conf_map(s, pd.read_parquet(f))


class ProjPrior:
    """Duck-typed roster object for model.walk_forward (roster=): replaces the O/D prior center with
    a + b * pri + c * proj (fixed per season); tempo and teams without a projection keep the production prior.

    p must be the Params passed to walk_forward (it rebuilds the production center with make_prior), and games
    the same frame walk_forward runs on (rating chain of seasons < s).

    frozen:     {season: Series team_id -> proj} (load_frozen) used instead of computing those seasons; the CBBD
                files and box scores are then only read for seasons not in it (built lazily).
    name_match, live_from: freshman name matching for computed seasons >= live_from (see Projection).
    conf:       callable season -> conference map for the production center. Default: the season's schedule
                (sched_conf), falling back to the games of season s in `games` if the schedule file is missing."""

    def __init__(self, p, cbbd_dir=None, coefs_path=COEFS, games=None, data_dir=DATA, frozen=None, name_match=None,
                 live_from=None, conf=None):
        coefs, minutes = load(coefs_path)
        if games is None:
            games = pd.read_parquet(Path(data_dir) / "games.parquet")
        self.p, self.games, self.co, self.minutes = p, games, coefs, minutes
        self.cbbd_dir, self.data_dir = cbbd_dir, Path(data_dir)
        self.name_match, self.live_from = name_match, live_from
        self.first = coefs.get("first_season", FIRST_SEASON)
        self.frozen = dict(frozen or {})
        self.conf = conf
        self._proj = None
        self.cache, self.source, self.projections = {}, {}, {}

    @property
    def proj(self):
        if self._proj is None:
            self._proj = Projection(self.co, self.minutes, self.cbbd_dir, self.games, self.data_dir,
                                    self.name_match, self.live_from)
        return self._proj

    def fit_for(self, s):
        pass

    def add_training_season(self, s, last, final):
        pass

    def projection(self, s, teams):
        if s in self.frozen:
            self.source[s] = "frozen"
            ser = self.frozen[s]
        else:
            self.source[s] = "computed"
            ser = self.proj.project(s, teams)
        self.projections[s] = ser
        return ser

    def conf_map(self, s):
        if self.conf is not None:
            return self.conf(s)
        c = sched_conf(s, self.data_dir)
        if c is None:
            c = season_conf(self.games[(self.games.season == s) & self.games.d1])
        return c

    def prior_at(self, s, dt, last, teams):
        if s < self.first or last is None:
            return None
        if s not in self.cache:
            proj = self.projection(s, teams)
            if proj.empty:
                self.cache[s] = None
                return None
            mp = make_prior(last, teams, self.p, conf=self.conf_map(s))   # production center from the actual last
            proj = proj[proj.index.isin(teams)]
            out = {}
            for k, sign in (("O", 1.0), ("D", -1.0)):
                pri = pd.Series(mp[k], index=teams).reindex(proj.index)
                a, b, c = self.co["blend"][k]
                out[k] = a + b * pri + c * sign * proj
            self.cache[s] = out
        return self.cache[s]


# ---------------------------------------------------------------- frozen projections (production)
def sha(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def frozen_payload(proj_by_season, meta):
    """JSON-ready {meta, seasons: {season: {team_id: proj}}}; floats keep full precision (repr round trip)."""
    return dict(meta=meta, seasons={str(int(s)): {str(int(t)): float(v) for t, v in ser.items()}
                                    for s, ser in sorted(proj_by_season.items())})


def load_frozen(path):
    """-> (meta, {season: Series team_id -> proj})."""
    d = json.loads(Path(path).read_text())
    out = {int(s): pd.Series({int(t): float(v) for t, v in m.items()}, dtype=float) for s, m in d["seasons"].items()}
    for ser in out.values():
        ser.index = ser.index.astype(int)
    return d.get("meta", {}), out


def roster_coverage(s, cbbd, data_dir=DATA):
    """Share of season-s box-score minutes (D-I and non-D-I opponents alike) by players on a CBBD season-s roster
    of the team they played for. Data check only (no ratings, no outcomes)."""
    b = pd.read_parquet(Path(data_dir) / f"player_box_{s}.parquet", columns=["athlete_id", "team_id", "minutes"])
    b = b.dropna(subset=["athlete_id", "minutes"])
    b = b[b.minutes > 0]
    r = cbbd.ro[cbbd.ro.team_season == s].dropna(subset=["aid", "tid"])
    on = set(zip(r.aid.astype(int), r.tid.astype(int)))
    hit = np.array([(int(a), int(t)) in on for a, t in zip(b.athlete_id, b.team_id)])
    teams = set(r.tid.astype(int))
    rost_team = b.team_id.astype(int).isin(teams).to_numpy()
    return dict(all=float(b.minutes[hit].sum() / b.minutes.sum()),
                rostered_teams=float(b.minutes[hit & rost_team].sum() / b.minutes[rost_team].sum()) if rost_team.any() else None)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fit"])
    ap.add_argument("first", type=int)
    ap.add_argument("last", type=int)
    ap.add_argument("--cbbd", default=None)
    ap.add_argument("--out", default=str(COEFS))
    a = ap.parse_args()
    co, mins = fit(range(a.first, a.last + 1), cbbd_dir=a.cbbd)
    print("wrote", *save(co, mins, a.out))
