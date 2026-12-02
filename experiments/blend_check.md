# EXP-007: monthly opening-line re-check

See experiments/blend_check.py for the method and the pre-registered rule.
## 2026-11-23 12:51 CT: season 2027, through day 21

Margin MAE vs result by days into season (w = weight on the model; 0 = opening line only):

| days   |   games |   model |   open |   close |   best_w |   blend | w_80pct   | signal   |
|:-------|--------:|--------:|-------:|--------:|---------:|--------:|:----------|:---------|
| 0-14   |     637 |  10.08  |  9.352 |   9.133 |      0   |   9.352 | 0.00-0.00 | False    |
| 15-30  |     307 |  10.906 | 10.585 |  10.477 |      0.1 |  10.573 | 0.05-0.20 | False    |
| all    |     944 |  10.348 |  9.753 |   9.57  |      0   |   9.753 | 0.00-0.05 | False    |

Totals: 944 games, model 13.550 | open 13.251 | best w 0.15 -> 13.240

**Re-open EXP-002? no** (rule: a bucket with >= 300 games, best w >= 0.15, 80% range excluding 0)

## 2026-12-01 14:28 CT: season 2027, through day 29

Margin MAE vs result by days into season (w = weight on the model; 0 = opening line only):

| days   |   games |   model |   open |   close |   best_w |   blend | w_80pct   | signal   |
|:-------|--------:|--------:|-------:|--------:|---------:|--------:|:----------|:---------|
| 0-14   |     637 |   9.566 |  9.352 |   9.133 |     0.15 |   9.345 | 0.00-0.45 | False    |
| 15-30  |     664 |   9.987 | 10.053 |   9.774 |     0.65 |   9.946 | 0.45-0.85 | True     |
| all    |    1301 |   9.781 |  9.71  |   9.46  |     0.45 |   9.667 | 0.25-0.50 | False    |

Totals: 1301 games, model 13.603 | open 13.432 | best w 0.20 -> 13.399

**Re-open EXP-002? YES** (rule: a bucket with >= 300 games, best w >= 0.15, 80% range excluding 0)

## Amendment 2026-12-01 (Michael's request, written before any Pinnacle result was computed)

The benchmark changes from DraftKings' opening line to **Pinnacle's opening line**, because DraftKings opens soft and
beating it says little. Everything else in the rule stays as pre-registered.

- **Pinnacle opener:** the first Pinnacle quote OddsPapi recorded for the game (`/v4/historical-odds`, pulled by
  `experiments/pinnacle/oddspapi.py` in GitHub Actions). The main line at that moment = the full-game handicap (or
  total) whose two prices are closest to even, ties to the larger limit; converted to the home team's line.
- **Rule (unchanged):** re-open EXP-002 when a days-into-season bucket with >= 300 games has best w >= 0.15 and its
  80% by-date bootstrap range excludes 0, with w = weight on the model in w * model + (1 - w) * Pinnacle opener.
- **Sample:** games with a model line and a Pinnacle opener. The DraftKings-opener table stays in each run for
  continuity, but from now on the Pinnacle table decides.
- **Data checks (pre-specified):** report Pinnacle coverage of the graded games; if it is below 80% the verdict is
  provisional. Compare OddsPapi's first DraftKings quote with the ESPN DraftKings opener on the same games; if they
  differ by more than 0.5 points in median absolute terms, or agree to within 0.5 in fewer than 80% of games, say that
  OddsPapi's first quote may not be the true opener.
- **Known difference:** Pinnacle usually opens college lines later than DraftKings (closer to tip), so its opener
  already reflects some market information. That is the point of a sharper benchmark.
- **2026 holdout:** OddsPapi's history only reaches back to about March-April 2026, so it cannot supply Pinnacle
  openers for the early-season games of 2025-26; the EXP-002 holdout test, if run, still uses DraftKings openers.
  Today's DraftKings-based YES (above) stands as recorded; whether to run the holdout is Michael's call.

### Amendment addendum 2026-12-01, 5:40 pm CT (data cleaning; written after a data-quality look at the first 150 pulled games, before any blend result)

- **Mis-mapped Pinnacle markets are dropped:** a game is excluded from the Pinnacle table when Pinnacle's closing main
  line differs from the ESPN DraftKings closing line by more than 6 points (spread) or 8 points (total), because that
  signals OddsPapi attached the wrong market (example: Arkansas vs Arkansas-Pine Bluff, Nov 3: DraftKings -40.5 to
  -42.5, OddsPapi's Pinnacle spread markets top out at -19.5). Games without a Pinnacle close are kept. Each run
  reports how many games this drops.
- **What the first 150 games showed (data quality only):** 145 have a Pinnacle spread opener; Pinnacle's close vs
  ESPN-DK close median |diff| 0.5. OddsPapi's first DraftKings quote equals the ESPN DraftKings opener in 69% of games
  (88% within 1 point); the mismatches are games OddsPapi started tracking later (median first quote 24 h before tip
  vs 45 h for matches), so OddsPapi's first quote is sometimes later than the book's true opener. The pre-specified
  check will flag this.
- Note (record keeping): after the addendum above was written, a functional test of the cleaning code on the first
  144 pulled games printed a partial Pinnacle totals line; no spread bucket result was looked at, and neither the rule
  nor the code was changed afterwards.

## 2026-12-01 19:53 CT: season 2027, through day 29

Margin MAE vs result by days into season, benchmark = **Pinnacle opener (OddsPapi)** (w = weight on the model; 0 = opening line only; close = DraftKings close via ESPN, context only):

| days   |   games |   model |   open |   close |   best_w |   blend | w_80pct   | signal   |
|:-------|--------:|--------:|-------:|--------:|---------:|--------:|:----------|:---------|
| 0-14   |     627 |   9.52  |  9.14  | nan     |      0   |   9.14  | 0.00-0.00 | False    |
| 15-30  |     654 |   9.953 |  9.846 |   9.752 |      0.2 |   9.839 | 0.00-0.45 | False    |
| all    |    1281 |   9.741 |  9.5   | nan     |      0   |   9.5   | 0.00-0.00 | False    |

Totals: 1281 games, model 13.619 | open 13.343 | best w 0.15 -> 13.314

For continuity, the same table against the DraftKings opener (ESPN; all games with a DK opener):

| days   |   games |   model |   open |   close |   best_w |   blend | w_80pct   | signal   |
|:-------|--------:|--------:|-------:|--------:|---------:|--------:|:----------|:---------|
| 0-14   |     637 |   9.566 |  9.352 |   9.133 |     0.15 |   9.345 | 0.00-0.45 | False    |
| 15-30  |     664 |   9.987 | 10.053 |   9.774 |     0.65 |   9.946 | 0.45-0.85 | True     |
| all    |    1301 |   9.781 |  9.71  |   9.46  |     0.45 |   9.667 | 0.25-0.50 | False    |

Totals vs DK opener: 1301 games, model 13.603 | open 13.432 | best w 0.20 -> 13.399

Data checks: Pinnacle opener for 98.5% of 1302 graded games. OddsPapi's first DraftKings quote vs the ESPN DraftKings opener (1296 games): median |diff| 0.00 pts, within 0.5 pts in 70% -> OddsPapi first quotes may not be true openers. Median first quote before tip: Pinnacle 14.0 h, DraftKings (OddsPapi) 21.4 h. Dropped as mis-mapped (Pinnacle close > 6 pts / 8 pts from the DK close): 1 spreads, 0 totals.

**Re-open EXP-002? no** (benchmark: Pinnacle opener (OddsPapi); rule: a bucket with >= 300 games, best w >= 0.15, 80% range excluding 0)
