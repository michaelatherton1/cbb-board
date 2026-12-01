Graded 2026-12-01 07:55 CT

```
logged games: 51  graded (final, with a closing line): 27
      date                     away               home             lean  books_home_spread_flagged  model_home_spread  spread_close  close_toward_model  margin  model_side_covered
2026-11-23                    Akron       Wright State   supports_model                       -1.5               -7.0          -1.5               False     2.0                 1.0
2026-11-23                   Temple          UT Martin   supports_model                        2.5               -1.7           2.5               False     9.0                 1.0
2026-11-23 Texas A&M-Corpus Christi      Wichita State no_relevant_news                      -19.5              -16.3         -18.5                True    18.0                 1.0
2026-11-23                   Denver             Kansas  supports_market                      -32.5              -29.1         -31.5                True    17.0                 1.0
2026-11-23           UNC Greensboro         Pepperdine no_relevant_news                      -10.5               -6.7         -10.5               False    27.0                 0.0
2026-11-23           San José State       UC San Diego no_relevant_news                       -1.5                1.6          -2.5               False    -9.0                 1.0
2026-11-24             Wright State    St. Bonaventure  supports_market                       -0.5                6.2           1.5                True     2.0                 0.0
2026-11-24             Oregon State      San Francisco no_relevant_news                        9.5                1.9          -7.5                True    14.0                 1.0
2026-11-24                  Wyoming         Kent State no_relevant_news                        8.5               15.7          -9.5               False    -3.0                 0.0
2026-11-24                Creighton           Michigan  supports_market                       -6.5              -13.1          -6.5               False   -26.0                 0.0
2026-11-24             West Georgia     Tennessee Tech no_relevant_news                      -15.5               -9.8         -13.5                True    39.0                 0.0
2026-11-24             Oral Roberts       UT Arlington no_relevant_news                       -4.5              -10.4          -5.5                True    -4.0                 0.0
2026-11-24            UNC Asheville      Florida State no_relevant_news                      -28.5              -21.3         -30.5               False    36.0                 0.0
2026-11-24               Evansville           Missouri no_relevant_news                      -32.5              -26.8         -31.5                True    11.0                 1.0
2026-11-24              Sam Houston   Washington State no_relevant_news                       -4.5                0.6          -6.5               False     7.0                 0.0
2026-11-24             Grand Canyon        Saint Louis no_relevant_news                        1.5               -6.7          -1.5                True     3.0                 1.0
2026-11-25                     Rice               Ohio no_relevant_news                       -5.5               -1.1          -3.5                True    -8.0                 1.0
2026-11-25                 Virginia          Marquette no_relevant_news                        5.5                1.9           5.5               False    -6.0                 0.0
2026-11-25            Southern Utah   Long Beach State no_relevant_news                       -1.5               -5.3          -1.5               False     1.0                 0.0
2026-11-25            Saint Peter's           Columbia no_relevant_news                      -15.5              -19.0         -12.5               False    21.0                 1.0
2026-11-25        Abilene Christian South Dakota State no_relevant_news                       -7.5              -12.7          -7.5               False    -6.0                 0.0
2026-11-25             Northeastern          Wisconsin   supports_model                      -21.5              -17.5         -19.5                True    37.0                 0.0
2026-11-26                 Oklahoma             Purdue  supports_market                       -4.5               -9.5          -5.5                True    -7.0                 0.0
2026-11-26          San Diego State           Maryland no_relevant_news                       -4.5                2.6           5.5                True     4.0                 1.0
2026-11-26                    Miami           Michigan  supports_market                        2.5               -1.6           1.5                True   -27.0                 0.0
2026-11-26             Kansas State            Alabama  supports_market                      -14.5               -9.9          13.5                True   -13.0                 1.0
2026-11-26                  Gonzaga             Baylor no_relevant_news                        4.5                0.5          -2.5                True     8.0                 1.0

by lean (close-toward-model share uses only games whose line moved):
                  games  close_toward_model  model_side_cover
lean                                                         
no_relevant_news     14                0.64              0.50
supports_market       5                1.00              0.33
supports_model        1                1.00              0.67
```

Note: main's results_games.csv (dashboard build 2026-12-01T04:20Z) still ends at 2026-11-28, so the graded set is
unchanged: the 27 notes from Nov 23-26. Not graded yet: 10 notes from Nov 29, 5 from Nov 30 and 9 from Dec 1.

## Orientation check (home/away swapped in results for 6 neutral-site games)

grade_news.py joins on game_id only. For 6 graded neutral-site games, results_games.csv lists home/away the opposite
way from the news log, so spread_close and margin above are on the other team's side for these rows:

| date | log: away @ home | results: home | as graded above | after flipping close and margin to the log's side |
|---|---|---|---|---|
| 2026-11-24 | Oregon State @ San Francisco | Oregon State | close -7.5, toward model True, covered 1 | close +7.5, toward model True, covered 0 |
| 2026-11-24 | Wyoming @ Kent State | Wyoming | close -9.5, toward model False, covered 0 | close +9.5, toward model True, covered 0 |
| 2026-11-24 | Grand Canyon @ Saint Louis | Grand Canyon | close -1.5, toward model True, covered 1 | close +1.5 (no move), covered 0 |
| 2026-11-26 | San Diego State @ Maryland | San Diego State | close +5.5, toward model True, covered 1 | close -5.5, toward model False, covered 1 |
| 2026-11-26 | Kansas State @ Alabama | Kansas State | close +13.5, toward model True, covered 1 | close -13.5, toward model True, covered 1 |
| 2026-11-26 | Gonzaga @ Baylor | Gonzaga | close -2.5, toward model True, covered 1 | close +2.5, toward model True, covered 0 |

Re-computed with those 6 flipped (matched on team names; scratch calculation re-run 2026-12-01 with the same result,
grade_news.py itself was not changed):

| lean | graded | line moved | close toward model | model side covered |
|---|---|---|---|---|
| no_relevant_news | 18 | 13 | 8 of 13 (0.62) | 6 of 18 (0.33) |
| supports_market | 6 | 5 | 5 of 5 (1.00) | 2 of 6 (0.33) |
| supports_model | 3 | 1 | 1 of 1 (1.00) | 2 of 3 (0.67) |
| all | 27 | 19 | 14 of 19 (0.74) | 10 of 27 (0.37) |

27 graded games is noise; nothing here should be read as a result until ~40-60 games. (So far the closes have tended
to drift toward the model on all leans, including supports_market notes, which is the opposite of what a useful
overlay would show, but 5 games cannot separate that from chance.)

## NEW ABSENCE notes

None graded yet. The only logged NEW ABSENCE note is 2026-11-29 West Florida @ Florida State (game 401922254): FSU's
Shon Abaev (started all 7, 13.1 ppg, mpg not found) out indefinitely with a lower-leg injury from 11/24. Flagged line
FSU -28.5 (FSU is the log's home team); "close moved toward the absent player's opponent" will mean a close above
-28.5 (a smaller FSU number). Not in results yet (results end 2026-11-28).

Today's (2026-12-01) 9 notes found no new absence of a confirmed top-minutes player. Closest case: Wisconsin G
Jackson Ball (out for the season, knee injury in the 11/25 game; role and minutes not found), logged without the
NEW ABSENCE prefix because he is not shown as a top-minutes player.
