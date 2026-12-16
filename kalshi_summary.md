# EXP-014c Kalshi spread paper tracker, API bot simulation (paper only) - updated 2026-12-16 04:30 UTC

Checks Kalshi every 15 minutes, around the clock. Games evaluated once at first sighting 12-36 h before tip: 490.
Combined order (primary), sent 10 s after deciding: immediate-or-cancel at the seen ask + 1c, filled only from
real resting depth; any remainder rests as a post-only bid 1c above the best bid, filled only by real later trades, until tip.
Taker-only and maker-only (a full 100-contract bid) are shown for comparison. Pre-registered: EXP-014c in experiments/LOG.md.

## Primary: |model - Kalshi| >= 3: 69 orders
- combined: 61 settled orders with fills, 4875 contracts; filled on 100% of orders; P&L -88.89 $ on 2670.16 $ staked; per contract -0.054 $ (95% CI -0.183 to +0.075); win 52%
- taker: 61 settled orders with fills, 4447 contracts; filled on 100% of orders; P&L -188.05 $ on 2468.44 $ staked; per contract -0.060 $ (95% CI -0.188 to +0.069); win 52%
- maker-only: 15 settled orders with fills, 1437 contracts; filled on 25% of orders; P&L +6.19 $ on 687.48 $ staked; per contract -0.016 $ (95% CI -0.282 to +0.249); win 47%
- contracts resting at <= our limit when the order went in: median 149, under 100 on 41% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.002 $ (n 69)

## Sub-test (pre-registered Dec 11): gap >= 4, games evaluated from 2026-12-11T22:45Z: 8 orders
- combined: 6 settled orders with fills, 541 contracts; filled on 100% of orders; P&L -74.46 $ on 307.76 $ staked; per contract -0.080 $ (95% CI shown from 10 settled orders; only 6 so far, too few to judge); win 50%
- taker: 6 settled orders with fills, 424 contracts; filled on 100% of orders; P&L -132.42 $ on 249.24 $ staked; per contract -0.090 $ (95% CI shown from 10 settled orders; only 6 so far, too few to judge); win 50%
- maker-only: 3 settled orders with fills, 300 contracts; filled on 50% of orders; P&L +54.68 $ on 144.00 $ staked; per contract +0.182 $ (95% CI shown from 10 settled orders; only 3 so far, too few to judge); win 67%
- contracts resting at <= our limit when the order went in: median 56, under 100 on 62% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.018 $ (n 8)

## Shadow: 2.5 <= |model - Kalshi| < 3 (reported separately): 33 orders
- combined: 31 settled orders with fills, 2683 contracts; filled on 100% of orders; P&L -415.51 $ on 1434.19 $ staked; per contract -0.147 $ (95% CI -0.331 to +0.036); win 45%
- taker: 31 settled orders with fills, 2513 contracts; filled on 100% of orders; P&L -421.07 $ on 1350.49 $ staked; per contract -0.153 $ (95% CI -0.337 to +0.030); win 45%
- maker-only: 14 settled orders with fills, 1150 contracts; filled on 42% of orders; P&L -253.36 $ on 559.86 $ staked; per contract -0.197 $ (95% CI -0.459 to +0.066); win 29%
- contracts resting at <= our limit when the order went in: median 316, under 100 on 21% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.016 $ (n 33)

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

