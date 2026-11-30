"""EXP-010a production: validate freshman name matching (v1 = pre-registered rule, v2 = cbb/projection.py
name_match_v2) against CBBD's own athleteId links. Names and rosters only: no games, ratings or outcomes.

For each recruit class y = 2013..2025 (season s = y + 1):
  * hide EVERY athleteId link of the class (as for the 2026 class, which has none yet) and match by name;
  * linked:        recruits whose true ESPN id is on a season-s roster
  * ok / wrong:    matched to the true player / to someone else (also counts matches of linked recruits who are not
                   on any season-s roster)
  * absent_wrong:  stress test: remove every truly linked class-y player from the season-s rosters and match again;
                   every match is then wrong (worst case: the whole class missing from the rosters)
  * new_unlinked:  matches among recruits CBBD never linked (cannot be checked against a link)
And the 2026 class (season 2027, no links) before/after, with unmatched top-100 recruits.

    python experiments/exp010a/validate_names.py [--cbbd DIR]   -> experiments/results/exp010a_name_match.json
"""
import argparse, json, sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cbb"))
import projection as PJ  # noqa: E402
from model import season_teams  # noqa: E402


def d1_teams(games, s):
    return season_teams(games[(games.season == s) & games.d1])


def validate(cb, games, classes):
    ro, rec = cb.ro, cb.rec.copy()
    rec["true"] = rec.athleteId.map(cb.idmap)
    rows, wrong_list = [], []
    for y in classes:
        s = y + 1
        teams = d1_teams(games, s)
        on = set(ro[ro.team_season == s].aid.dropna().astype(float))
        base = rec[rec.year <= y].copy()
        base["aid"] = np.where(base.year == y, np.nan, base.true)
        truth = base.loc[base.year == y, "true"]
        known = truth.notna() & truth.isin(on)
        ro_abs = ro[~((ro.team_season == s) & ro.aid.isin(set(truth.dropna())))]
        row = dict(cls=y, season=s, recruits=int(len(truth)), linked=int(known.sum()), unlinked=int(truth.isna().sum()))
        for v in ("v1", "v2"):
            st = {}
            out = PJ.name_match(base, ro, cb.cb2espn, s, st, version=v, teams=teams).loc[truth.index, "aid"]
            ok = (out == truth) & known
            wrong = out.notna() & truth.notna() & (out != truth)
            out_abs = PJ.name_match(base, ro_abs, cb.cb2espn, s, {}, version=v, teams=teams).loc[truth.index, "aid"]
            row.update({f"{v}_ok": int(ok.sum()), f"{v}_wrong": int(wrong.sum()),
                        f"{v}_absent_wrong": int((out_abs.notna() & truth.notna()).sum()),
                        f"{v}_new_unlinked": int((out.notna() & truth.isna()).sum())})
            for i in out.index[wrong]:
                wrong_list.append(dict(version=v, cls=y, recruit=base.loc[i, "name"], committed=base.loc[i, "committedTo_name"],
                                       matched=ro[ro.aid == out[i]].name.iloc[0]))
        rows.append(row)
    return pd.DataFrame(rows), wrong_list


def class_2026(cb, games):
    rec = cb.rec[cb.rec.year <= 2026].copy()
    rec["aid"] = rec.athleteId.map(cb.idmap)
    out = {}
    for v in ("v1", "v2"):
        st = {}
        m = PJ.name_match(rec, cb.ro, cb.cb2espn, 2027, st, version=v, teams=d1_teams(games, 2027))
        c = m[m.year == 2026]
        out[v] = dict(**{k: int(x) for k, x in st[2027].items()},
                      top100_unmatched=c[c.aid.isna() & (c.ranking <= 100)].name.tolist())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cbbd", default=None)
    a = ap.parse_args()
    cb = PJ.CBBD(a.cbbd)
    games = pd.read_parquet(PJ.DATA / "games.parquet", columns=["season", "home_id", "away_id", "d1"])
    d, wrong = validate(cb, games, range(2013, 2026))
    t = d.drop(columns=["cls", "season"]).sum()
    summary = dict(classes="2013-2025", linked=int(t.linked),
                   v1=dict(match_rate=float(t.v1_ok / t.linked), ok=int(t.v1_ok), wrong=int(t.v1_wrong),
                           absent_wrong=int(t.v1_absent_wrong), new_unlinked=int(t.v1_new_unlinked)),
                   v2=dict(match_rate=float(t.v2_ok / t.linked), ok=int(t.v2_ok), wrong=int(t.v2_wrong),
                           absent_wrong=int(t.v2_absent_wrong), new_unlinked=int(t.v2_new_unlinked)))
    res = dict(summary=summary, by_class=d.to_dict("records"), wrong_matches=wrong, class_2026=class_2026(cb, games))
    out = ROOT / "experiments" / "results" / "exp010a_name_match.json"
    out.write_text(json.dumps(res, indent=1))
    pd.set_option("display.width", 250)
    print(d.to_string(index=False))
    print(json.dumps(summary, indent=1))
    print("wrong:", wrong)
    print("2026 class:", json.dumps(res["class_2026"], indent=1))


if __name__ == "__main__":
    main()
