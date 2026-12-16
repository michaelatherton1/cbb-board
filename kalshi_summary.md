# EXP-014c Kalshi spread paper tracker, API bot simulation (paper only) - updated 2026-12-16 02:15 UTC

Checks Kalshi every 15 minutes, around the clock. Games evaluated once at first sighting 12-36 h before tip: 490.
Combined order (primary), sent 10 s after deciding: immediate-or-cancel at the seen ask + 1c, filled only from
real resting depth; any remainder rests as a post-only bid 1c above the best bid, filled only by real later trades, until tip.
Taker-only and maker-only (a full 100-contract bid) are shown for comparison. Pre-registered: EXP-014c in experiments/LOG.md.

## Primary: |model - Kalshi| >= 3: 69 orders
- combined: 53 settled orders with fills, 4525 contracts; filled on 100% of orders; P&L +69.07 $ on 2472.84 $ staked; per contract -0.035 $ (95% CI -0.172 to +0.103); win 55%
- taker: 53 settled orders with fills, 4097 contracts; filled on 100% of orders; P&L -30.09 $ on 2271.13 $ staked; per contract -0.041 $ (95% CI -0.178 to +0.096); win 55%
- maker-only: 13 settled orders with fills, 1237 contracts; filled on 25% of orders; P&L +106.07 $ on 588.48 $ staked; per contract +0.058 $ (95% CI -0.228 to +0.343); win 54%
- contracts resting at <= our limit when the order went in: median 149, under 100 on 41% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.001 $ (n 69)

## Sub-test (pre-registered Dec 11): gap >= 4, games evaluated from 2026-12-11T22:45Z: 8 orders
- combined: 4 settled orders with fills, 400 contracts; filled on 100% of orders; P&L -32.56 $ on 227.29 $ staked; per contract -0.081 $ (95% CI shown from 10 settled orders; only 4 so far, too few to judge); win 50%
- taker: 4 settled orders with fills, 283 contracts; filled on 100% of orders; P&L -90.52 $ on 168.77 $ staked; per contract -0.096 $ (95% CI shown from 10 settled orders; only 4 so far, too few to judge); win 50%
- maker-only: 2 settled orders with fills, 200 contracts; filled on 50% of orders; P&L +103.12 $ on 96.00 $ staked; per contract +0.516 $ (95% CI shown from 10 settled orders; only 2 so far, too few to judge); win 100%
- contracts resting at <= our limit when the order went in: median 56, under 100 on 62% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.018 $ (n 8)

## Shadow: 2.5 <= |model - Kalshi| < 3 (reported separately): 33 orders
- combined: 30 settled orders with fills, 2583 contracts; filled on 100% of orders; P&L -457.24 $ on 1377.64 $ staked; per contract -0.166 $ (95% CI -0.352 to +0.020); win 43%
- taker: 30 settled orders with fills, 2413 contracts; filled on 100% of orders; P&L -462.80 $ on 1293.94 $ staked; per contract -0.172 $ (95% CI -0.358 to +0.013); win 43%
- maker-only: 14 settled orders with fills, 1150 contracts; filled on 42% of orders; P&L -253.36 $ on 559.86 $ staked; per contract -0.197 $ (95% CI -0.459 to +0.066); win 29%
- contracts resting at <= our limit when the order went in: median 316, under 100 on 21% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.017 $ (n 33)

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

