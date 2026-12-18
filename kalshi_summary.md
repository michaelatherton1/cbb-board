# EXP-014c Kalshi spread paper tracker, API bot simulation (paper only) - updated 2026-12-18 23:00 UTC

Checks Kalshi every 15 minutes, around the clock. Games evaluated once at first sighting 12-36 h before tip: 596.
Combined order (primary), sent 10 s after deciding: immediate-or-cancel at the seen ask + 1c, filled only from
real resting depth; any remainder rests as a post-only bid 1c above the best bid, filled only by real later trades, until tip.
Taker-only and maker-only (a full 100-contract bid) are shown for comparison. Pre-registered: EXP-014c in experiments/LOG.md.

## Primary: |model - Kalshi| >= 3: 77 orders
- combined: 72 settled orders with fills, 5346 contracts; filled on 100% of orders; P&L -62.51 $ on 2907.89 $ staked; per contract -0.043 $ (95% CI -0.161 to +0.075); win 53%
- taker: 72 settled orders with fills, 4900 contracts; filled on 100% of orders; P&L -171.10 $ on 2697.74 $ staked; per contract -0.049 $ (95% CI -0.166 to +0.069); win 53%
- maker-only: 17 settled orders with fills, 1555 contracts; filled on 23% of orders; P&L +69.18 $ on 741.92 $ staked; per contract +0.048 $ (95% CI -0.201 to +0.297); win 53%
- contracts resting at <= our limit when the order went in: median 161, under 100 on 40% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.002 $ (n 77)

## Sub-test (pre-registered Dec 11): gap >= 4, games evaluated from 2026-12-11T22:45Z: 10 orders
- combined: 8 settled orders with fills, 601 contracts; filled on 100% of orders; P&L -47.13 $ on 339.56 $ staked; per contract +0.054 $ (95% CI shown from 10 settled orders; only 8 so far, too few to judge); win 62%
- taker: 8 settled orders with fills, 466 contracts; filled on 100% of orders; P&L -114.52 $ on 272.60 $ staked; per contract +0.040 $ (95% CI shown from 10 settled orders; only 8 so far, too few to judge); win 62%
- maker-only: 4 settled orders with fills, 318 contracts; filled on 40% of orders; P&L +64.11 $ on 152.44 $ staked; per contract +0.268 $ (95% CI shown from 10 settled orders; only 4 so far, too few to judge); win 75%
- contracts resting at <= our limit when the order went in: median 139, under 100 on 50% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.019 $ (n 10)

## Shadow: 2.5 <= |model - Kalshi| < 3 (reported separately): 38 orders
- combined: 34 settled orders with fills, 2983 contracts; filled on 100% of orders; P&L -491.49 $ on 1605.03 $ staked; per contract -0.157 $ (95% CI -0.330 to +0.017); win 44%
- taker: 34 settled orders with fills, 2813 contracts; filled on 100% of orders; P&L -497.05 $ on 1521.33 $ staked; per contract -0.162 $ (95% CI -0.335 to +0.011); win 44%
- maker-only: 16 settled orders with fills, 1250 contracts; filled on 42% of orders; P&L -304.92 $ on 610.98 $ staked; per contract -0.237 $ (95% CI -0.471 to -0.002); win 25%
- contracts resting at <= our limit when the order went in: median 309, under 100 on 18% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.014 $ (n 38)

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

