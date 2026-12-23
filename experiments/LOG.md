# Experiment log

## EXP-001 — Early-season priors → production/backtest mismatch fix (2026-11-23) — KEEP (pending owner merge)

**Target.** Baseline holdout (2021-2026, 32,367 games) margin MAE 9.046. Versus the closing line (2021-23 + 2026,
19,880 games): model 9.007 vs market 8.819, gap +0.19. The gap is largest early in the season:

| Days into season | Model | Closing line | Gap |
|---|---|---|---|
| 0-14 | 9.859 | 9.365 | +0.494 |
| 15-30 | 9.330 | 9.077 | +0.254 |
| 31-60 | 9.161 | 8.929 | +0.232 |
| 61+ | 8.748 | 8.640 | +0.108 |

**Research (2012-2020 only).**
- The carry-over prior (r_eff=1.0, w_conf=0.3) is already near-optimal as a prior. Every prior tweak tried
  (lam_eff, w_conf, blowout cap, roster prior, roster+conference) moved 2018-20 days 0-30 by ≤0.04.
- The roster-continuity prior as built is slightly worse (no conference term); with a conference feature, it is
  −0.020 ± 0.017 on 2018-20, which is noise. Left off.
- About 0.3 pts of the early-season gap can't be removed by any prior: even each team's own final ratings
  (a hindsight floor) miss more in days 0-14.
- **Main finding: `cbb/daily.py` called `make_prior(last, teams, p)` without `conf=`.** So the live projections
  ignored the conference shrinkage (w_conf=0.3) that the backtest and the Record tab (`results.py` uses
  `walk_forward`) both apply. The dashboard was grading one model and serving another.

**Change (engineer).** `prep.conf_map(y)` (factored out of `load_season`, behaviour unchanged). `daily.season_model(...)`
builds the prior with this season's conference map from the schedule and rates every scheduled D-I team.
New `tests/test_prior_parity.py`: production path equals `walk_forward` to ~2e-13 (2020, days 0/3/7/14/30). It
skips without local data. With the old code, the test fails by 1.9-6.5 pts.

**Scorecard.** Holdout unchanged at 9.046, as expected: the backtest already applied the conference term.

**Live season 2027 (never used for tuning), old vs new production path replayed per date, 944 games with lines:**
- Margin MAE 10.467 → 10.348 (market 9.567).
- Paired change −0.119; 95% interval resampled by date [−0.231, −0.007].
- Improves in every week so far (−0.108, −0.112, −0.121, −0.236) and on 16 of 22 dates.
- RMSE 13.11 → 12.92.
- ATS at 3+ pts vs close: 42.7% → 44.0%. Still losing.

**Skeptic: PASS WITH NOTES.**
- No leakage. Conference membership is stable within each season and known by Dec 1 in 14 of 16 seasons.
- Teams with 0 games add no rows to the fit.
- Totals also shift (mean 0.53 pts). 337 of 365 teams change rank (max 39 places).
- Early-season ratings CSV now lists all scheduled D-I teams (games=0 for some), which shifts meta `league_eff`
  by 0.2-0.3 in the first days. Projections are unaffected.
- The parity test gives no CI protection (needs local parquet).

**Effect when merged:** today's live spreads move by a mean of 0.89 pts (max 2.9) toward the backtested model.

**Still open:** the model remains ~0.8 pts worse than the closing line this season. This fix is about 15% of that
gap. Next candidates:
1. Roster prior + conference feature, re-tested for the transfer-portal era (2021+ can't be used to choose; would
   need a pre-registered single holdout run).
2. Market-informed early season (blend with opening lines).
3. A forward-tracked injury/news overlay.

## EXP-006 — Totals: separate prior strength for team style/pace (2026-11-23) — MERGED (owner approved 2026-11-23)

**Question.** Totals use the same ridge penalty as margins (lam_eff on O and D). Is a team's scoring
style (O+D)/2 more stable than its quality (O-D)/2, so that it should be pulled harder toward the prior?

**Research (2012-2020 only).** Walk-forward grid over lam_style (4, 8, 12, 16, 20, 30) and a style carry-over.
lam_style = 12 was best: total MAE 13.544 -> 13.508 (2012-17, calibration fitted on 2012-17) and
13.526 -> 13.495 (2018-20). Margins are mathematically unchanged. The style carry-over added nothing and was dropped.

**Change.** `cbb/model.py`: 2x2 penalty block per team (lam_eff on (O-D)/2, lam_style on (O+D)/2);
`Params.lam_style` (None = old model, bit-identical). `data/best_params.json`: lam_style = 12.
Tests: `tests/test_style_penalty.py`; `tests/test_prior_parity.py` now also checks totals. 25 tests pass.

### Pre-registration (committed before the holdout run)
Candidate: `lam_style = 12` (separate ridge penalty on the style/pace direction s=(O+D)/2; quality direction unchanged), chosen on 2012-2020 only.
Run once: `python experiments/scoreboard.py exp006_lam_style12` vs `baseline.json` (2021-2026 holdout).
KEEP only if all three hold:
1. Holdout total MAE improves by >= 0.020 (baseline 13.278 -> <= 13.258).
2. Total MAE improves in >= 4 of the 6 holdout seasons.
3. Margin MAE is no worse by more than 0.005 (baseline 9.046 -> <= 9.051).
Reported but not part of the decision: total MAE vs the closing total where a usable close exists (2021-23, 2026).
Otherwise REJECT. No re-tuning after the holdout is seen.

### Result (holdout run once, 2021-2026, n = 32,367)
| | Baseline | lam_style = 12 |
|---|---|---|
| Total MAE | 13.278 | **13.226** (-0.0515; 95% CI by date -0.066 to -0.037) |
| Seasons improved | | **6 / 6** (-0.034 to -0.080) |
| Margin MAE | 9.0457 | 9.0457 (identical) |
| Vs closing total (2021-23 + 2026, n = 19,904; market 13.064) | 13.316 | 13.261 |

All three pre-registered criteria are met. Production `data/calibration.json` refit on all 2012-2026 seasons:
only the totals terms change (bt [0.826, 24.26] -> [0.884, 16.00]; total_sd 17.04 -> 16.99).

### Skeptic (independent): PASS WITH NOTES
- No leakage: research used 2012-2020 only; calibration in the backtest is fit on TRAIN only; the optimum is flat for
  lam_style 8-16; the holdout gain is larger than the research gain.
- **Process gap (disclosed):** the engineer's reproduction script called `backtest.run`, which computes 2021-2026
  predictions too (`data/backtest_exp006_check.parquet`, 13:07), before the pre-registration was committed (17:05). The
  lead's written criteria (13:06) predate it, the script deleted the frame and filtered to <= 2020, and no holdout
  metrics were printed; no evidence anyone looked. Rule from now on: reproduction scripts run on a games slice ending 2020.
- Margins are invariant on the production path, but NOT under a RosterPrior override (2015-16 test: mean |diff| 0.097).
  Docstring updated. `scoreboard --roster` baselines shift after merge.
- Live 2027 check (not holdout, n = 945, Nov 1-22): total MAE 13.552 -> 13.516 (-0.036; 95% CI -0.151 to +0.094). Same sign,
  too noisy to confirm. Both are worse than the opening total (13.251) and the close (13.041).
- **The model adds no information beyond the closing total** (regression coefficient 0.01). Holdout O/U win rate is below
  the 52.4% breakeven at every edge threshold. EXP-006 is a modelling improvement, not a betting edge: totals edges on
  the dashboard should be labelled not usable, hidden, or given a much higher threshold.

### If merged, expect
- Ratings tab: adj_em and ranks unchanged; adj_o / adj_d move ~1 pt/100 on average (up to 4.1).
- Record tab: the 2027 O/U record is recomputed with the new model (all games 52.3% -> 51.8%; |edge| >= 3: 53.7% -> 55.3%).
- Today's projections stay on the old model unless `data/out/model_<date>.json` is removed and the workflow re-run.
- `experiments/results/baseline.json` must be re-run for totals. `cbb/tune.py` writes `asdict(Params())` and would reset
  lam_style to null; re-add it after any re-tune.

**Merged to main 2026-11-23** (owner approved). `experiments/results/baseline.json` re-run on the merged model
(old one kept as `baseline_pre_exp006.json`); future experiments compare against total MAE 13.226.

## EXP-010a — Player-based preseason prior from CollegeBasketballData.com rosters + recruits (2026-11-30) — KEEP (skeptic PASS WITH NOTES); not yet wired into production

**Why.** The model trails the closing line most early in the season (+0.49 MAE in days 0-14 on the holdout). The production
prior is last season's final rating shrunk toward the conference mean; it ignores roster turnover. EXP-008 (team-level
returning-minutes share) gained only 0.014 in days 0-30.

**Research (seasons <= 2020 only; sub-models fit on 2014-2017, evaluated on 2018-2020; scripts in experiments/exp010a/research/).**
- Player value = team pure net rating in s-1 + 4.571 x (shrunk Game Score/100 poss - team mean); transfers keep their old
  team's rating. Roster for season s from CBBD rosters: returning / transfer / sat / rated freshman (recruit class s-1) / other.
  Expected minutes from a gradient-boosting model; development bumps by years since start; freshman value -109.4 + 125.5 x rating.
- Prior center: O0 = 0.008 + 0.440*pri_O + 0.371*proj; D0 = -0.008 + 0.593*pri_D - 0.214*proj (proj centered by season),
  through the existing roster= hook; tempo unchanged; lam_eff 4 -> 8.
- 2018-20 margin MAE days 0-30: 9.376 -> 9.203 (-0.173; 95% date-bootstrap -0.236 to -0.116), every season better;
  all days -0.064. Gap to the closing line in days 0-30: 0.223 -> 0.072. Totals unchanged by the projection itself.

**Leakage risk (the reason for two extra checks).** CBBD rosters for 2012-2025 cover 99.8-99.9% of box-score minutes and
look rebuilt from who actually played; the 2026 and 2027 rosters look like real published rosters (365 D-I teams; 95.5% and
88.4% of minutes so far). A version without rosters (last year's non-seniors + committed recruits) gains only -0.057.
The 2021-2025 part of the holdout uses the after-the-fact rosters and cannot detect this leak.

### Pre-registration (committed before any 2021+ prediction is computed)
Freeze: refit every sub-model once on 2014-2020 (games sliced to <= 2020), then freeze coefficients. Portal-era rule:
from season 2022, last-season transfers are coded as eligible ("sat" bumps do not apply; they count as transfers who play).
2021 unchanged. Freshmen without an athleteId link are matched by name + committed team.
Data gate (checked before the run): CBBD roster covers >= 95% of box-score minutes in each holdout season (2026: 95.5%).

A) Holdout 2021-2026, run once with the locked scorecard. KEEP requires all three:
   1. Days 0-30 margin MAE improves by >= 0.05.
   2. Days 0-30 improves in >= 4 of 6 seasons.
   3. Overall margin MAE not worse than baseline.
B) Realistic-roster checks, run once each, both required for production:
   4. 2026 (published-style roster): days 0-30 margin MAE improves (point estimate < 0).
   5. 2027 live replay (Nov 2026; CBBD 2027 roster as pulled Nov 30; walk-forward exactly as results.py): days 0-30
      margin MAE improves (point estimate < 0). Reported with a date-bootstrap interval and vs the closing line.
Expected: 2021 weakest (COVID); gain shrinks where transfers play most if the transfer mapping is off; -0.05 to -0.15.
If A passes but B fails, the gain is treated as leakage from the after-the-fact rosters: REJECT.

### Results (each run once; experiments/results/exp010a*.json)
Frozen fit 2014-2020 (engineer port reproduces the research on 2018-20: 9.2032 vs 9.3758). Data gate: 2021-25 99.8-99.9%, 2026 95.5%.

| Days 0-30 margin MAE | Production | Candidate | Change |
|---|---|---|---|
| 2021 (n 976) | 9.706 | 9.532 | -0.174 |
| 2022 (n 1,435) | 9.526 | 9.291 | -0.235 |
| 2023 (n 1,476) | 9.511 | 9.371 | -0.140 |
| 2024 (n 1,402) | 9.395 | 9.268 | -0.127 |
| 2025 (n 1,375) | 9.741 | 9.594 | -0.148 |
| 2026 (n 1,376, published-style roster) | 9.956 | 9.771 | -0.186 |
| **Holdout 2021-26 (n 8,040)** | **9.633** | **9.465** | **-0.168 (95% CI -0.212 to -0.124)** |
| **2027 replay, Nov 3-22 (n 945)** | **10.347** | **10.022** | **-0.325 (95% CI -0.471 to -0.180)** |

- All holdout days: margin MAE 9.0457 -> 8.9762 (-0.070). Total MAE 13.226 -> 13.224 (unchanged).
- Versus the closing line: all holdout games with a close, model 8.952 vs market 8.819 (was 9.007).
  Days 0-30: 9.581 -> 9.415 vs market 9.213. 2027 replay: 10.348 -> 10.020 vs market 9.567.
- A1-A3 pass, B4 passes, B5 passes.
- Notes:
  - The 2027 replay used box scores through Nov 22: the workspace's local copy was from Nov 23.
  - The candidate used its own calibration: fit on 2012-2026 of its backtest, as a merge would deploy.
  - The engineer found that D-I-only roster coverage is 99.7-99.9% in every season, including 2026-27. So coverage alone
    cannot prove the 2026/2027 rosters are pre-season rosters: the skeptic must check this directly.

### Skeptic (independent): PASS WITH NOTES
- No leakage that explains the gain.
  - 2014-2025 CBBD rosters are season-long rosters, not lists of who played: 15.6-16.5 rows per D-I team, 1.4-3.1 with 0 minutes.
    ESPN box scores list the whole roster, which is why coverage looks like 99.9%.
  - 2026 is an early-season snapshot: only 35% of mid-season arrivals are on it, so its -0.186 is a real-roster test.
  - endSeason (which encodes the future) is not used anywhere.
  - Adding realistic pre-season roster noise on <= 2020 barely changes the gain: opener roster -0.172; +25% phantom returners -0.153.
    Even an absurd 100% phantom case keeps about -0.10.
- 2027 extended through Nov 29 (same frozen model): n = 1,293, -0.210 (95% CI -0.346 to -0.070).
  With production's calibration: -0.165.
  - The newest week (Nov 23-29) alone was +0.104 (CI -0.042 to +0.247). By days into the season: 0-6 -0.53, 7-13 -0.24, 14-20 -0.22, 21-30 +0.07.
  - The gain is front-loaded; 2026 days 21-30 was also only -0.019. Holdout days 31-60 -0.094, 61-90 -0.029, 91+ -0.012.
- Merging this branch alone does NOT change the dashboard. Production needs:
  - daily.py / results.py wiring (lam_eff 8 kept out of the shared best_params.json; ProjPrior on the prior chain; its own calibration).
  - A conference-map fix: prior_at builds it from games already played, which is empty on opening day.
  - CBBD roster/recruit/team pulls in the workflow (secret CBBD_API_KEY exists), plus player_box downloads.
  - Better freshman matching: 318/396 of the 2026 class; 8 top-100 recruits unmatched get the "other newcomer" value.
  - A Record-tab note: it replays the season with the current model.


### Production wiring (engineer, 2026-11-30; branch only, pending skeptic review and owner merge)
- **Switch.** `data/prior_config.json` (read by `cbb/prior.py`; `best_params.json` untouched): `"prior": "projection"`,
  lam_eff 8, `calibration.json`. One-line switch back: `"prior": "production"` (old prior, best_params lam_eff 4,
  `calibration_pre_exp010a.json` = the pre-merge production calibration).
- **Live paths.** `daily.py` (projections + Ratings) and `results.py` (Record replay) run ProjPrior on the whole prior
  chain from 2010 and for the current season, lam_eff 8. Past seasons come from `data/projection_frozen.json`
  (2014-2026, frozen exactly as the holdout computed them); only the current season is computed, from
  `data/cbbd_live/` + player box s-1, s-2.
- **Calibration.** `data/calibration.json` = fit_calibration on 2012-2026 of the candidate backtest (`prior.py calibrate`);
  bit-identical to the `replay_2027 --cal own` calibration.
- **Conference map.** `ProjPrior.prior_at` now takes the schedule's map (`prep.conf_map`), complete on opening day.
  Parity: the production-path candidate backtest (frozen history + schedule map) equals `backtest_exp010a.parquet`
  for every 2012-2026 game (max |diff| 0.0), so the holdout numbers are unchanged. The schedule map equals the
  games-based map on every season's team set 2010-2027.
- **Parity (2027, local data through Nov 22).** results.py replay vs replay_2027's candidate path: max |diff| 0.0;
  daily.py on days 0/3/7/14/21 vs the same: <= 1.4e-13 (tests/test_prior_live.py).
- **Freshman matching v2** (live season only; frozen seasons keep the pre-registered v1 rule): nicknames, initials,
  one-letter spellings, hyphenated/middle names on the committed team (first-year players only), then a fallback to
  any D-I roster (unique first-year, name unique among all season-s players and the class, height within 3 in).
  Validation on classes 2013-2025 with every athleteId link hidden (`experiments/exp010a/validate_names.py`):
  recall 96.4% -> 99.1% of 4,988 linked recruits; wrong matches 0 -> 1 (Ahmad Carver -> "Ahmad Caver", same team,
  probably a duplicate ESPN id); worst-case stress test (every linked player removed from the rosters): 4 -> 23
  false matches (0.5%), 6 of them the same name on the same team. 2026 class: 318 -> 345 of 396 matched; top-100
  unmatched 8 -> 3 (Lucas Morillo, Billy White III, Keiner Asprilla). Effect on 2027: projections move by mean 0.067
  pts/100 (max 1.37), replayed margins by mean 0.029 pts.
- **Data.** The first run of each day fetches `/teams/roster?season=S`, `/recruiting/players?year=S-1` (and `/teams`
  when missing) into `data/cbbd_live/` when missing, re-fetching weekly until Dec 31 (<= 5 calls per run, 0 most days);
  committed by the workflow along with `projection_<S>.json` (today's live projection, used frozen next season).
  Player box s-2, s-1 downloaded once (Actions cache). Seeded from the Nov 30 pull, so no call is needed before Dec 7.
- **Fallback.** Missing key and files, missing frozen history, missing player box or a failure -> the whole model
  uses the old prior with lam_eff 4 and the old calibration; `meta.prior` / the model stamp record the reason and
  the dashboard shows a note. The Record tab's note says it is replayed with the current model.

### Wiring review (independent skeptic, 2026-11-30): PASS WITH NOTES, plus lead fixes
- The skeptic confirmed every parity claim independently:
  - holdout unchanged (diff 0.0);
  - 2027 daily/Record-tab paths equal the reviewed candidate;
  - the fallback is bit-identical to the old main code.
- Live Actions test (run 46538724977, 2 CBBD calls): roster 5,583 rows / 365 teams, identical to the seed; recruits 396.
  Full model step on 1,293 games with the projection prior; nothing committed.
- Lead fixes (commit below):
  - **Calibration:** the projection's calibration moved to data/calibration_projection.json, written only by
    `python cbb/prior.py calibrate`. data/calibration.json is back to the old model's file, so `python cbb/backtest.py`
    can no longer silently switch the live model's calibration.
  - **Params guard:** choose() falls back to the old prior if best_params.json differs from the rating params the
    projection was frozen with (e.g. after tune.py).
  - **Fetch guards:** cbbd_fetch refuses a response with < 95% of the existing file's teams (rosters) or rows, and
    attempts at most once per day (a failed fetch is not repeated by every hourly run). New test; 75 tests pass.
- Open items (not blocking):
  - **Record-tab look-ahead:** after a roster refresh, earlier games are graded with the later roster. Dated
    snapshots would fix this; it is small and labelled on the tab.
  - **Experiment baselines:** experiments/scoreboard.py's "production" now means the pre-EXP-010a model; experiments
    must use EXP-010a as their baseline (EXP-011 does).
  - The throwaway branch agents/exp-010a-livetest must be deleted by hand (the proxy blocks remote deletes).
  - Monitoring: Nov 23-29 the projection was worse (9.567 vs 9.464, n = 348); the gain is front-loaded.

## EXP-011 — Shooting-luck adjustment inside the ratings (2026-11-30) — KEEP; MERGED with EXP-010a and switched on 2026-12-01 (owner approved)

**Why.** The model credits 3P% and FT% swings as team quality. In 2013-2020, a team's later residual vs the model
moved -0.12 per pt/game of its own 3P luck to date, +0.13 for its opponents' 3P luck and +0.28 for opponents' FT luck;
own FT luck ~0 (real skill).

**Research (seasons <= 2020 only; games sliced before every walk-forward; scripts in experiments/exp011/research/).**
- Compared: post-hoc corrections (a1, a2) vs an in-model target adjustment (b).
- Chosen design (b), recomputed at each cutoff from games before it:
  - League averages to date lg3, lgft.
  - Shrunk skills: offense 3P e3o = A/(A+539)(3P% - lg3); defense 3P% allowed e3d = A/(A+1089)(...);
    offense FT efo = A/(A+244)(FT% - lgft); no defense FT term.
  - Per row (offense i vs defense j): luck = 3(3PM - 3PA(lg3+e3o_i+e3d_j)) + (FTM - FTA(lgft+efo_i)).
    Then y <- y - 0.5*100*luck/poss. Tempo unchanged.
  - K values from split-half reliability on 2012-16; w = 0.5 best on 2012-16.
- 2017-20 margin MAE: -0.044 [-0.057, -0.031] on production; -0.034 [-0.044, -0.023] on top of an EXP-010a proxy.
  Every season 2012-2020 improves on both bases. Totals ~0. The post-hoc a2 was -0.038 on production / -0.028 on the proxy.
- A clean O/D split is impossible with one target per row; the shared expected percentage is the approximation.

### Pre-registration (committed before any 2021+ prediction is computed)
Frozen: w = 0.5, K = 539 / 1089 / 244, no defense FT term; calibration refit by backtest.run.
Data gate (checked 2026-11-30, no predictions): both teams' shooting splits exist for 100.0% of D-I games in every season 2021-2026: PASS.
Candidate = (b) on top of EXP-010a as wired for production (preseason projection prior, lam_eff 8).
Baseline = EXP-010a alone (same code path).
KEEP only if all four hold, holdout 2021-2026 run once:
1. All-days margin MAE improves by >= 0.015.
2. Margin MAE improves in >= 4 of 6 seasons.
3. Days 0-30 margin MAE is no worse (point estimate <= 0).
4. Total MAE is no worse by more than 0.010.
Report only: date-bootstrap interval, day buckets, vs the closing line, vs plain production (baseline.json 9.0457 / 13.226),
and a 2027 replay (Nov 3 onward; same frozen settings).
Expected -0.02 to -0.04. Otherwise REJECT, with no re-tuning.

### EXP-011 results (each run once; experiments/results/exp011*.json)
Engineer port reproduces the research (production base, 2017-20: -0.0439 vs -0.0441). Luck off is bit-identical to the old code.
Holdout 2021-2026 (n = 32,367), candidate = EXP-010a + luck vs EXP-010a alone:
- **All days margin MAE: 8.9762 -> 8.9351 (-0.0411; 95% CI -0.0508 to -0.0314).**
- Every season better: 2021 -0.049, 2022 -0.016, 2023 -0.041, 2024 -0.047, 2025 -0.043, 2026 -0.052.
- Every day bucket better: 0-14 -0.043, 15-30 -0.058, 31-60 -0.048, 61+ -0.035. Total MAE -0.010.
- Vs the closing line (n = 19,880): 8.952 -> 8.917, market 8.819.
- Vs plain production: 9.0457 -> 8.9351 (-0.111).
- C1-C4 all pass -> KEEP.
2027 replay (report-only; box scores refreshed to Nov 29, the old file fully contained in the new one): n = 1,293,
EXP-010a 9.897 -> +luck 9.803 (-0.095; CI -0.152 to -0.036), every week better. Vs closing spread (n = 944):
10.017 -> 9.930, market 9.567.

### EXP-011 skeptic (independent): PASS WITH NOTES
- Leakage clean:
  - One read path for shooting data (rows before the cutoff only).
  - K recomputed on 2012-16 (535/1096/247 vs 539/1089/244); w chosen on 2012-16; nothing computed on 2021+ during research.
  - Holdout run once; the backtest is deterministic.
- Formula matches the pre-registration; production code reproduces the research (-0.0439 vs -0.0441).
- Every season 2012-2026 improves (-0.016 to -0.052). Weak spots are within noise: 2022; neutral sites in days 0-30.
- `prior.calibrate --luck` reproduces the replay's calibration exactly; daily.rate matches the replay to 1e-13.
- Needed before switching on (done by the lead in the commit below):
  - **Shooting-data guard:** prior.luck_guard turns luck off (EXP-010a with its own calibration, luck_note says why) unless
    >= 99% of D-I games in every chain season and the current season to date carry all four shooting stats. Missing
    shooting data with the luck calibration still on tested +0.050 worse than no luck at all.
  - prep.shooting warns when the box-score columns are missing.
  - New "luck_since" config date for the Record-tab note.
  - data/calibration_projection_luck.json generated (luck_w 0.5). luck_w stays 0 until Michael approves; 100 tests pass.

### Go-live (2026-12-01, approved by Michael: "use the most updated one in the dashboard")
- EXP-010a (preseason projection prior) and EXP-011 (luck_w 0.5) merged to main together.
- data/prior_config.json: luck_w 0.5, luck_since and since 2026-12-01.
- Tests updated: the EXP-010a parity fixture pins luck off (it checks the EXP-010a path itself; luck has its own parity tests).
  The config test now checks consistency instead of "luck off". 100 tests pass.

## EXP-013 — Live PAPER trading of model-vs-DraftKings disagreements (2026-12-01) — PRE-REGISTERED, running

**Why.** EXP-012 showed lines move toward the model from the open (2026 DK spreads 85%), but the honest betting estimate is
~54% at the TRUE opener and ~51% at the close. The dashboard first sees DK lines ~16-18 h before tip, after most of the move.
The only fair test is forward, at the prices the dashboard actually shows. Michael approved ("start live paper trading").
NO REAL BETS ARE PLACED; this only logs.

**Rule (frozen; experiments/paper/paper_trade.py; runs in every hourly dashboard workflow run):**
- Model: the live dashboard model (EXP-010a + EXP-011 since 2026-12-01).
- Bets are placed on the first run where today's model stamp, today's projections and DraftKings' main lines for today's
  games all exist. Only games tipping > 15 min later; one bet per game and market, never re-bet.
- Spread: d = model home margin - DK home margin; |d| >= 3 -> 1 unit on the model side at DK's line and quoted price.
- Total: d = (model total + season-to-date bias) - DK total, with bias = mean(total_close - pred_total) over graded games
  before today; |d| >= 3 -> over/under at DK's line and price.
- Tracking: DK's line/price for the bet side at every later run until tip (last seen = closing proxy).
- Settlement from results_games.csv at the logged price (1 unit risked; pushes 0).

**Primary metric (spreads):** mean line move toward the model, from the bet line to the last DK line seen before tip,
with a 95% CI.
**Secondary:** record and ROI at the logged prices (breakeven at -110 is 52.4%); move vs the ESPN/DK close; the same for totals.
**Stop and decision:** at 300 spread bets or 2027-03-15, whichever comes first.
- "Signal holds live" if the spread mean move toward the model > 0 with a 95% CI excluding 0.
- "Profitable at dashboard prices" only if the ROI 95% CI excludes 0 as well; not expected at n = 300, about +/- 11%.
- No rule changes mid-test; any change starts a new pre-registered test.

## EXP-014 — Kalshi SPREAD paper tracker, realistic execution (2026-12-01) — PRE-REGISTERED, running

**Why.** Kalshi is the venue Michael can use. EXP-009d (Kalshi history):
- 12-36 h before tip, Kalshi's spread ladder still sits near the opener (it has made ~1/3 of DK's open->close move).
- Buying there in the model's direction was profitable in Dec 2025-Apr 2026: taker +5 to +7c/contract, resting bids ~+11c.
- It lost in Nov 2026 (-4 to -8c), with the EXP-010a roster prior already in the model; the old model was worse.
- 2025-26 is optimistic: it is the season the live model was selected on.
Michael asked for a paper tracker that counts only trades that could really be made: no stale or fake prices, and no
fills that faster traders would have taken first. NO ORDERS ARE EVER PLACED.

**Rule (frozen; experiments/paper/paper_kalshi.py; runs in every hourly dashboard run after the board build):**
1. Signal, evaluated ONCE per game: at the first run where the game tips 12-36 h later and Kalshi's spread ladder (from
   that run's dashboard board) has a usable two-sided center.
   - Center = the home margin where rung mids cross 50%; rungs with bid > 2c, ask < 98c, spread <= 15c.
   - d = live model home margin (today's projections) - center. |d| >= 3 -> candidate: the rung nearest the center,
     on the model's side (YES or NO).
   - Games outside the window, or without a usable ladder yet, are retried next run; once evaluated, never again.
2. Taker (realistic):
   - Wait 90 s, then re-read Kalshi's live order book (top of book with sizes if the book is unreadable).
   - Buy up to 100 contracts only at <= the price seen at decision + 1c, walking real resting depth; otherwise "missed".
   - Fee per order: round-up(0.07 x C x P x (1-P)).
3. Maker (realistic):
   - Rest a bid 1c above the best bid on our side (skipped if it would cross the ask), for 100 contracts.
   - It fills ONLY from real Kalshi trades printed after placement and before tip in which a taker sold our side at
     <= our price (we are the best bid, so first in line). Cancelled at tip. Maker fee coefficient 0.0175.
4. Track the bet side's mid until tip; settle from Kalshi's own market result. Outputs: experiments/paper/kalshi_log.csv,
   kalshi_summary.md, kalshi_summary.json.

**Evaluation (pre-registered):**
- Primary window: games from 2026-12-01 to 2027-03-15 (or 300 taker fills, whichever first).
- Primary metric: taker P&L per contract after fees, with a 95% CI.
- Secondary: maker P&L per filled contract and fill rate; share of taker attempts missed; Kalshi mid move after entry.
- "Tradeable edge" only if the P&L 95% CI excludes 0. November-like early-season results are expected to be weaker.
- No rule changes mid-test; any change starts a new pre-registered test.

**Closed 2026-12-01 (~23:30Z), before any result settled:** after 1 bet (Central Arkansas at Houston, NO on "Houston wins
by over 33.5", 100 filled at 51c), replaced by EXP-014b below. That bet is still tracked and settled, and is reported
separately; it is not counted in EXP-014b.

## EXP-014b — Kalshi SPREAD paper tracker, API-bot execution, around the clock (2026-12-01) — PRE-REGISTERED, running

**Why.** Michael will place Kalshi orders through Kalshi's API (a bot), not by hand. So the paper test should be what a bot
could get:
- It checks every hour, around the clock. Replay of EXP-014's rule on Kalshi history:
  - On the dashboard's 9am-11pm ET schedule, it would have evaluated only 55-72% of Kalshi's listed games in Dec
    2025-Mar 2026 (81% in Nov 2026). Hourly around the clock: 77-85% (97%).
  - Overnight-only 3+ games did no worse: Dec-Mar taker +14.6c/contract (n 77) vs +5.0c for daytime games (n 189);
    Nov 2026 +0.2c (n 64) vs -8.1c (n 221).
- Orders go out seconds after the decision, not 90 s later.
Michael also asked whether a lower cutoff adds profitable volume. Replay by |model - Kalshi| bucket, taker P&L per contract,
Dec 2025-Mar 2026 (the season the live model was selected on, so optimistic):

| Bucket | Taker P&L/contract |
|---|---|
| 0-1 | -5.1c |
| 1-1.5 | -4.2c |
| 1.5-2 | -5.0c |
| 2-2.5 | -5.8c |
| 2.5-3 | -1.9c (maker +4.7c, n 175) |
| 3-4 | +5.4c |
| 4+ | +13.1c |

In Nov 2026, every bucket from 2.0 up lost except 2.5-3. Only 2.5-3 is worth a separate look; below 2.5 is a clear no.

**Rule (frozen; experiments/paper/paper_kalshi.py; runs hourly in cbb-daily.yml 9:17am-11:17pm ET and in
kalshi-paper.yml 12:17-8:17am ET):**
1. Each run reads Kalshi's spread markets LIVE (not the dashboard's board) and matches them to the latest finished model
   build (projections_<d>.csv + model_<d>.json, d <= today ET). Overnight that is the previous day's build, as a bot
   would have.
2. Signal, evaluated ONCE per game, at the first run 12-36 h before tip with a usable two-sided ladder. Center and rung
   choice as in EXP-014.
   - |d| >= 3 -> "bet" (PRIMARY arm).
   - 2.5 <= |d| < 3 -> "shadow" (SECONDARY arm): identical simulated orders, reported separately, never pooled.
3. Taker = an immediate-or-cancel limit buy of 100 contracts at the seen ask + 1c, sent 10 s after the decision.
   - Simulated by re-reading Kalshi's live order book and walking real resting depth at <= the limit. The rest is
     cancelled ("partial" / "missed").
   - Also logs depth_at_limit: all contracts resting at <= the limit.
   - Fee per order: round-up(0.07 x C x P x (1-P)).
4. Maker = a post-only bid 1c above the best bid (skipped if it would cross, as Kalshi rejects crossing post-only orders),
   good till canceled with expiration at tip, 100 contracts.
   - Fills only from real later trades selling our side at <= our price.
   - Maker fee coefficient 0.0175.
5. Track until tip; settle from Kalshi's own result.
Kalshi's API supports both order types: time_in_force immediate_or_cancel; post_only with an expiration time
(docs.kalshi.com, create order).

**Evaluation (pre-registered):**
- Window: games evaluated from 2026-12-01 ~23:30Z to 2027-03-15 (or 300 primary taker fills, whichever first).
- Primary metric: primary-arm taker P&L per contract after fees, with a 95% CI.
- Secondary: primary-arm maker P&L and fill rate; missed share; depth_at_limit; Kalshi mid move after entry.
- Shadow arm: same metrics, judged on its own. It earns a place in the rule only if its own 95% CI excludes 0.
- "Tradeable edge" only if the CI excludes 0.
- Assumptions: 10 s latency is a guess for a bot (a real bot would likely be faster); 100 contracts per order.
  The maker fill rule assumes we are first in line at our new price level.
- No rule changes mid-test; any change starts a new pre-registered test.

**EXP-014b closed 2026-12-03 (~22:45Z).**
- 70 games evaluated; 5 primary orders (2 settled: taker +$95.50 on 200 contracts; 3 pending for Dec 3); 5 shadow
  orders (all settled: taker −$53.56).
- Pending orders are still tracked and settled, reported separately, never pooled with EXP-014c.
- Why closed (Michael, Dec 3):
  - GitHub ran the "hourly" checks only about every 2.5 h (18 runs in 43 h).
  - In thin early books the taker order was often short. Eastern Washington at Portland State: 42 of 100 contracts
    available 28 h before tip.
- BUG FOUND at close: maker_fill() added every trade since placement to the previous total on each check, so one trade
  could be counted several times (capped at 100). The maker-only fills reported for EXP-014/014b were overstated.
  - Fixed: fills are now counted from scratch every check.
  - Every settled order is recounted once from Kalshi's trade history in the first EXP-014c pass
    (maker_checked = "v2 (recounted after fix)").
  - Taker results were never affected.

## EXP-014c — Kalshi SPREAD paper bot: 15-minute checks + combined orders (2026-12-03) — PRE-REGISTERED, running

**Rule (frozen; experiments/paper/paper_kalshi.py run by .github/workflows/kalshi-paper.yml; log on branch paper/kalshi-bot):**
1. Every 15 minutes, around the clock:
   - A job loops for ~5 h 40 min; a new one is queued every 2 h.
   - Each pass pulls main (latest model build), reads Kalshi's spread markets LIVE, and matches them to the latest
     finished build.
   - The dashboard workflow no longer runs the tracker.
2. Signal unchanged from EXP-014b:
   - Once per game, at the first pass 12-36 h before tip with a usable ladder.
   - |d| >= 3 primary; 2.5 <= |d| < 3 shadow (reported separately).
3. Order = COMBINED:
   - First, an immediate-or-cancel limit buy at the seen ask + 1c for 100 contracts, 10 s after the decision,
     filled only from real resting depth.
   - Then the unfilled remainder (100 − taker fill) rests as a post-only bid 1c above the best bid. It expires at tip
     and fills only from real later trades selling our side at <= our price, counted from scratch.
   - If the bid would cross the ask, nothing rests.
   - Fees: taker 0.07, maker 0.0175, per order, rounded up.
4. Logged alongside for comparison: taker-only (= the immediate part) and maker-only (a full 100-contract bid,
   from the same trades).

**Evaluation (pre-registered):**
- Window: games evaluated from the first EXP-014c pass to 2027-03-15 (or 300 primary orders with fills, whichever first).
- Primary metric: primary-arm COMBINED P&L per contract after fees, with a 95% CI (shown once 10 orders settle).
- Secondary: taker-only and maker-only P&L; share filled by the immediate part; remainder fill rate; depth_at_limit;
  Kalshi mid move after entry; hours before tip at evaluation.
- Shadow arm judged on its own; it joins the rule only if its own CI excludes 0.
- "Tradeable edge" only if the primary CI excludes 0.
- Assumptions: 10 s latency; 100 contracts per order; a 1c-improved bid is first in line at its price.
- No rule changes mid-test; any change starts a new pre-registered test.

**EXP-013 (DraftKings paper trading) stopped 2026-12-11** (Michael: paper-trade only against venues he can use: Kalshi or
Polymarket US). Final, Dec 1-11, 1 unit per bet at DK's quoted prices:
- Spreads: 76 bets (71 settled), 38-33, +1.08 units (+1.5% ROI). DK's line moved +0.63 pts toward the model after entry
  (95% CI +0.35 to +0.91).
- Totals: 169 bets (154 settled), 64-90, −32.17 units (−20.9%). Both models run ~2 pts high on December totals
  (see the Dec 11 totals check).
Removed from cbb-daily.yml; the log stays in experiments/paper/.

**EXP-014c sub-test, pre-registered 2026-12-11 22:45Z (no rule change; same orders):**
- Scope: primary-arm orders with |model − Kalshi center| >= 4, on games evaluated from 2026-12-11 22:45Z on.
- Why: in the Dec 1 replay (written down before any live result) 4+ gaps made +13.1c/contract vs +5.4c for 3-4.
  Live through Dec 11, 4+ went 14-7 (+5.1c), 3-4 went 9-14 (−15.1c). Those live results were seen before this entry,
  so they are NOT part of the sub-test.
- Judged like the primary: combined P&L per contract after fees, 95% CI excludes 0, at the same stop (Mar 15).
- Also checked live, no filter adopted: back-favorite vs back-underdog results reversed between the 2025-26 replay and
  live, so no filter. Model margins track Kalshi's center about 1:1 (slope 0.96 live, 0.98 in 2025-26), so no stretch
  needed.


## EXP-015 — Improvement round from the basketball model plan, steps 3-7 (2026-12-22) — PRE-REGISTERED
Scope: outcome accuracy only (no market data used as an input, target or yardstick). Production model (roster prior +
luck 0.5) re-run walk-forward 2012-2026; ideas chosen on 2012-2020, checked once on 2021-2026 (32,367 games).
Keep rule (written before the check): margin miss improves by >= 0.015 with the 95% date-bootstrap CI below 0, better
in >= 4 of 6 seasons, totals not hurt, first 30 days not worse. Scripts: the round's zip in the project
(college_improvement_round.zip).

Single ideas, 2021-2026 change in average miss (negative = better):
- REJECTED: recency weighting for margins (every half-life worse); blowout cap 15-50 (worse); blend with margin Elo
  (0.000); stretch/shrink of margins or totals (~0); rest days alone (−0.003); recent form alone (−0.004).
- BELOW THE BAR: team-specific home edge (−0.009, 6/6 seasons); game-type leans for totals (−0.012).
- MIXED: recency (half-life 60) for totals −0.023 but worse in the first 30 days.
- PASSED (marginal): venue scoring for totals (−0.0155).

Packages (combined after the single results were seen, so they are confirmed only by the live check below):
- M1 margins = team home edge + rest + form: −0.016, 6/6 seasons, Brier 0.1792 → 0.1788.
- T2 totals = venue + game type + half-life-60 totals after day 30: −0.057, 6/6, first 30 days −0.010.

Live side-by-side check (cbb/shadow.py, from 2026-12-21; logged only, never published):
- data/out/shadow/shadow_<date>.csv each morning (Dec 21 replayed from earlier games, flagged replayed=True);
  data/out/shadow/scoreboard.json scores production vs M1 / T2 by game id from the logged home team's side.
- Base numbers reproduce production exactly on the same data (max difference 0.05 = rounding).
- Rule (recommended 2026-12-20, approved 2026-12-22): switch a package on after ~2,000 live games if it is not worse
  than production on them, and keep scoring it into 2027-28. Proof needs ~7,400 games for M1 and ~17,000 for
  T1-sized gains (~3,800 are left this season), so switching on is a judgment call, not a confirmed gain.

## EXP-016 — Cost of the midnight-ET run missing the previous day's results (2026-12-23) — CHECK, NO CHANGE
The once-a-day model run starts just after midnight ET, before the data release has the previous day's games, so
each day's projections use games through two days earlier (e.g. Dec 23's run: 2,149 games, through Dec 21; Dec 22's
75 games arrived later). Replay of production 2021-2026 with every solve one day late (32,367 games):
margin miss 8.935 → 8.936 (+0.001, 95% date-bootstrap CI −0.002 to +0.004), total miss +0.006, Brier +0.0000;
first 30 days +0.008. Negligible because the model weights a whole season's games equally. Run time left as is.
Side effect: the shadow scoreboard scores each day's games one day later.

## EXP-017 — Step 9: does the model know anything market prices don't? (2026-12-23) — STOP RULE MET FOR BETTING
Scripts: experiments/exp017_pricing/ (data not committed). Market lines from ESPN game files mirrored in
sportsdataverse/hoopR-*-raw (consensus or DraftKings). Kalshi 10 am ET asks from Michael's KalshiEarlyMaker/kalshi.db
(Jan-Apr 2026). Costs: pay the ask (or de-vigged opener + 1c) plus Kalshi taker fee 0.07*P*(1-P).
NBA (model = frozen margin model D, walk-forward):
- vs closing ML (9,074 games, 2017-18..2022-23, 2025-26, 2026-27): market more accurate every season; blend weight on
  model -0.09 (95% CI -0.22 to +0.04); walk-forward blend no better. Adds nothing beside the close.
- vs DraftKings opener (1,500 games): model gap predicts the move to close (corr 0.27; >=7-pt gaps: 59% toward model);
  closing value +1.4c before costs, -1.1c after taker costs; best rule on 2025-26 lost 10.9% on 2026-27 (87 bets).
- vs Kalshi 10 am asks (377 games): Kalshi Brier 0.179 vs model 0.189; every rule lost 13-20%.
College (production model, walk-forward):
- vs closing spread/ML (23,000+ games; 2023-24 and 2024-25 have no lines in the mirror): about as accurate as the
  close (2021-22 and 2022-23 slightly better); blend weight on model 0.23 (CI 0.14 to 0.31); walk-forward blend
  better in 2 of 4 seasons (not the last two).
- vs DraftKings opener (6,914 games): corr 0.35 with the move to close; >=4-pt gaps: 66% toward model, 12% away.
  Best rule on 2025-26 (+9.8%, best of 20) lost 1.3% on 2026-27 (142 bets); closing value +2.1c before costs,
  -0.4c after.
- vs Kalshi 10 am asks (283 games): Kalshi 0.202 vs model 0.204; every rule lost against the close after costs.
Decision: no live trading connection (plan's precondition not met). Paper trading of two rules frozen 2026-12-23
runs forward in both repos (cbb/paper.py, nbadash/paper.py) to confirm or overturn this.
