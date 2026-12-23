# EXP-014c Kalshi spread paper tracker, API bot simulation (paper only) - updated 2026-12-23 01:00 UTC

Checks Kalshi every 15 minutes, around the clock. Games evaluated once at first sighting 12-36 h before tip: 782.
Combined order (primary), sent 10 s after deciding: immediate-or-cancel at the seen ask + 1c, filled only from
real resting depth; any remainder rests as a post-only bid 1c above the best bid, filled only by real later trades, until tip.
Taker-only and maker-only (a full 100-contract bid) are shown for comparison. Pre-registered: EXP-014c in experiments/LOG.md.

## Primary: |model - Kalshi| >= 3: 90 orders
- combined: 87 settled orders with fills, 6674 contracts; filled on 100% of orders; P&L -489.09 $ on 3643.85 $ staked; per contract -0.076 $ (95% CI -0.183 to +0.031); win 49%
- taker: 87 settled orders with fills, 6136 contracts; filled on 100% of orders; P&L -555.88 $ on 3392.30 $ staked; per contract -0.082 $ (95% CI -0.189 to +0.025); win 49%
- maker-only: 24 settled orders with fills, 2255 contracts; filled on 27% of orders; P&L -165.89 $ on 1073.92 $ staked; per contract -0.064 $ (95% CI -0.267 to +0.139); win 42%
- contracts resting at <= our limit when the order went in: median 169, under 100 on 39% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.010 $ (n 90)

## Sub-test (pre-registered Dec 11): gap >= 4, games evaluated from 2026-12-11T22:45Z: 15 orders
- combined: 13 settled orders with fills, 1101 contracts; filled on 100% of orders; P&L -231.97 $ on 617.05 $ staked; per contract -0.109 $ (95% CI -0.407 to +0.190); win 46%
- taker: 13 settled orders with fills, 874 contracts; filled on 100% of orders; P&L -257.56 $ on 508.69 $ staked; per contract -0.126 $ (95% CI -0.422 to +0.171); win 46%
- maker-only: 7 settled orders with fills, 618 contracts; filled on 47% of orders; P&L -83.21 $ on 298.44 $ staked; per contract -0.057 $ (95% CI shown from 10 settled orders; only 7 so far, too few to judge); win 43%
- contracts resting at <= our limit when the order went in: median 110, under 100 on 47% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.034 $ (n 15)

## Shadow: 2.5 <= |model - Kalshi| < 3 (reported separately): 48 orders
- combined: 45 settled orders with fills, 4083 contracts; filled on 100% of orders; P&L -708.97 $ on 2206.10 $ staked; per contract -0.167 $ (95% CI -0.315 to -0.019); win 42%
- taker: 45 settled orders with fills, 3715 contracts; filled on 100% of orders; P&L -720.58 $ on 2030.33 $ staked; per contract -0.174 $ (95% CI -0.321 to -0.027); win 42%
- maker-only: 21 settled orders with fills, 1719 contracts; filled on 46% of orders; P&L -433.08 $ on 837.07 $ staked; per contract -0.249 $ (95% CI -0.446 to -0.051); win 24%
- contracts resting at <= our limit when the order went in: median 334, under 100 on 19% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.018 $ (n 48)

## EXP-014b, closed Dec 3 (hourly checks): gap >= 3: 5 orders
- combined: 5 settled orders with fills, 467 contracts; filled on 100% of orders; P&L +150.17 $ on 241.98 $ staked; per contract +0.265 $ (95% CI shown from 10 settled orders; only 5 so far, too few to judge); win 80%
- taker: 5 settled orders with fills, 442 contracts; filled on 100% of orders; P&L +162.42 $ on 229.85 $ staked; per contract +0.260 $ (95% CI shown from 10 settled orders; only 5 so far, too few to judge); win 80%
- maker-only: 1 settled orders with fills, 25 contracts; filled on 20% of orders; P&L -12.25 $ on 12.13 $ staked; per contract -0.485 $ (95% CI shown from 10 settled orders; only 1 so far, too few to judge); win 0%
- contracts resting at <= our limit when the order went in: median 330, under 100 on 20% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: +0.017 $ (n 5)

## EXP-014b, closed Dec 3: gap 2.5-3: 5 orders
- combined: 5 settled orders with fills, 478 contracts; filled on 100% of orders; P&L -53.56 $ on 245.19 $ staked; per contract -0.130 $ (95% CI shown from 10 settled orders; only 5 so far, too few to judge); win 40%
- taker: 5 settled orders with fills, 478 contracts; filled on 100% of orders; P&L -53.56 $ on 245.19 $ staked; per contract -0.130 $ (95% CI shown from 10 settled orders; only 5 so far, too few to judge); win 40%
- maker-only: 3 settled orders with fills, 279 contracts; filled on 60% of orders; P&L +67.27 $ on 131.51 $ staked; per contract +0.192 $ (95% CI shown from 10 settled orders; only 3 so far, too few to judge); win 67%
- contracts resting at <= our limit when the order went in: median 444, under 100 on 20% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.003 $ (n 5)

## EXP-014, closed Dec 1 (90 s manual delay): 1 orders
- combined: 1 settled orders with fills, 100 contracts; filled on 100% of orders; P&L -52.75 $ on 51.00 $ staked; per contract -0.527 $ (95% CI shown from 10 settled orders; only 1 so far, too few to judge); win 0%
- taker: 1 settled orders with fills, 100 contracts; filled on 100% of orders; P&L -52.75 $ on 51.00 $ staked; per contract -0.527 $ (95% CI shown from 10 settled orders; only 1 so far, too few to judge); win 0%
- maker-only: 1 settled orders with fills, 100 contracts; filled on 100% of orders; P&L -49.44 $ on 49.00 $ staked; per contract -0.494 $ (95% CI shown from 10 settled orders; only 1 so far, too few to judge); win 0%
- Kalshi price of the bet side, seen ask -> last mid before tip: +0.035 $ (n 1)

