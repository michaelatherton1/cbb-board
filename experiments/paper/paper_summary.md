# EXP-013 paper trading (DraftKings, 1 unit per bet, paper only) - updated 2026-12-08

Pre-registered rule and stop: see EXP-013 in experiments/LOG.md. Primary metric: line move toward the model
(bet line -> last DK line seen before tip). Secondary: record and ROI at the logged prices.

## spread: 64 bets (50 settled)
- Line move toward the model by the last DK line seen: mean +0.70 pts (95% CI +0.41 to +0.99), moved toward 44%, away 6%, unchanged 50%
- Vs the ESPN/DK closing line (settled bets): mean +0.42 pts (n 50)
- Record 23-27-0, units -6.30, ROI -12.6% per unit risked

## total: 139 bets (119 settled)
- Line move toward the model by the last DK line seen: mean +0.17 pts (95% CI -0.02 to +0.35), moved toward 31%, away 21%, unchanged 48%
- Vs the ESPN/DK closing line (settled bets): mean +0.14 pts (n 119)
- Record 55-64-0, units -14.22, ROI -11.9% per unit risked

