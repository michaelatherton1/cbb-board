# EXP-014c Kalshi spread paper tracker, API bot simulation (paper only) - updated 2026-12-22 03:15 UTC

Checks Kalshi every 15 minutes, around the clock. Games evaluated once at first sighting 12-36 h before tip: 768.
Combined order (primary), sent 10 s after deciding: immediate-or-cancel at the seen ask + 1c, filled only from
real resting depth; any remainder rests as a post-only bid 1c above the best bid, filled only by real later trades, until tip.
Taker-only and maker-only (a full 100-contract bid) are shown for comparison. Pre-registered: EXP-014c in experiments/LOG.md.

## Primary: |model - Kalshi| >= 3: 88 orders
- combined: 83 settled orders with fills, 6348 contracts; filled on 100% of orders; P&L -523.52 $ on 3457.82 $ staked; per contract -0.088 $ (95% CI -0.197 to +0.022); win 48%
- taker: 83 settled orders with fills, 5810 contracts; filled on 100% of orders; P&L -590.31 $ on 3206.27 $ staked; per contract -0.094 $ (95% CI -0.203 to +0.016); win 48%
- maker-only: 22 settled orders with fills, 2055 contracts; filled on 26% of orders; P&L -165.01 $ on 973.92 $ staked; per contract -0.069 $ (95% CI -0.282 to +0.143); win 41%
- contracts resting at <= our limit when the order went in: median 169, under 100 on 39% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.007 $ (n 88)

## Sub-test (pre-registered Dec 11): gap >= 4, games evaluated from 2026-12-11T22:45Z: 13 orders
- combined: 12 settled orders with fills, 1001 contracts; filled on 100% of orders; P&L -166.35 $ on 553.05 $ staked; per contract -0.063 $ (95% CI -0.373 to +0.246); win 50%
- taker: 12 settled orders with fills, 774 contracts; filled on 100% of orders; P&L -191.94 $ on 444.69 $ staked; per contract -0.081 $ (95% CI -0.390 to +0.227); win 50%
- maker-only: 6 settled orders with fills, 518 contracts; filled on 46% of orders; P&L -31.77 $ on 247.44 $ staked; per contract +0.019 $ (95% CI shown from 10 settled orders; only 6 so far, too few to judge); win 50%
- contracts resting at <= our limit when the order went in: median 110, under 100 on 46% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.025 $ (n 13)

## Shadow: 2.5 <= |model - Kalshi| < 3 (reported separately): 48 orders
- combined: 44 settled orders with fills, 3983 contracts; filled on 100% of orders; P&L -652.23 $ on 2151.10 $ staked; per contract -0.158 $ (95% CI -0.308 to -0.007); win 43%
- taker: 44 settled orders with fills, 3615 contracts; filled on 100% of orders; P&L -663.84 $ on 1975.33 $ staked; per contract -0.165 $ (95% CI -0.315 to -0.016); win 43%
- maker-only: 21 settled orders with fills, 1719 contracts; filled on 46% of orders; P&L -433.08 $ on 837.07 $ staked; per contract -0.249 $ (95% CI -0.446 to -0.051); win 24%
- contracts resting at <= our limit when the order went in: median 334, under 100 on 19% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.019 $ (n 48)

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

