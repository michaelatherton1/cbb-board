# EXP-014c Kalshi spread paper tracker, API bot simulation (paper only) - updated 2026-12-16 20:30 UTC

Checks Kalshi every 15 minutes, around the clock. Games evaluated once at first sighting 12-36 h before tip: 496.
Combined order (primary), sent 10 s after deciding: immediate-or-cancel at the seen ask + 1c, filled only from
real resting depth; any remainder rests as a post-only bid 1c above the best bid, filled only by real later trades, until tip.
Taker-only and maker-only (a full 100-contract bid) are shown for comparison. Pre-registered: EXP-014c in experiments/LOG.md.

## Primary: |model - Kalshi| >= 3: 69 orders
- combined: 64 settled orders with fills, 4943 contracts; filled on 100% of orders; P&L -58.06 $ on 2706.31 $ staked; per contract -0.030 $ (95% CI -0.156 to +0.095); win 55%
- taker: 64 settled orders with fills, 4497 contracts; filled on 100% of orders; P&L -166.65 $ on 2496.16 $ staked; per contract -0.037 $ (95% CI -0.162 to +0.088); win 55%
- maker-only: 16 settled orders with fills, 1455 contracts; filled on 25% of orders; P&L +15.62 $ on 695.92 $ staked; per contract +0.017 $ (95% CI -0.240 to +0.274); win 50%
- contracts resting at <= our limit when the order went in: median 149, under 100 on 41% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.001 $ (n 69)

## Sub-test (pre-registered Dec 11): gap >= 4, games evaluated from 2026-12-11T22:45Z: 8 orders
- combined: 8 settled orders with fills, 601 contracts; filled on 100% of orders; P&L -47.13 $ on 339.56 $ staked; per contract +0.054 $ (95% CI shown from 10 settled orders; only 8 so far, too few to judge); win 62%
- taker: 8 settled orders with fills, 466 contracts; filled on 100% of orders; P&L -114.52 $ on 272.60 $ staked; per contract +0.040 $ (95% CI shown from 10 settled orders; only 8 so far, too few to judge); win 62%
- maker-only: 4 settled orders with fills, 318 contracts; filled on 50% of orders; P&L +64.11 $ on 152.44 $ staked; per contract +0.268 $ (95% CI shown from 10 settled orders; only 4 so far, too few to judge); win 75%
- contracts resting at <= our limit when the order went in: median 56, under 100 on 62% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.018 $ (n 8)

## Shadow: 2.5 <= |model - Kalshi| < 3 (reported separately): 34 orders
- combined: 31 settled orders with fills, 2683 contracts; filled on 100% of orders; P&L -415.51 $ on 1434.19 $ staked; per contract -0.147 $ (95% CI -0.331 to +0.036); win 45%
- taker: 31 settled orders with fills, 2513 contracts; filled on 100% of orders; P&L -421.07 $ on 1350.49 $ staked; per contract -0.153 $ (95% CI -0.337 to +0.030); win 45%
- maker-only: 14 settled orders with fills, 1150 contracts; filled on 47% of orders; P&L -253.36 $ on 559.86 $ staked; per contract -0.197 $ (95% CI -0.459 to +0.066); win 29%
- contracts resting at <= our limit when the order went in: median 309, under 100 on 21% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.014 $ (n 34)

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

