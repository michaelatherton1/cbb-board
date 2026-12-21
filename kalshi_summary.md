# EXP-014c Kalshi spread paper tracker, API bot simulation (paper only) - updated 2026-12-21 23:00 UTC

Checks Kalshi every 15 minutes, around the clock. Games evaluated once at first sighting 12-36 h before tip: 733.
Combined order (primary), sent 10 s after deciding: immediate-or-cancel at the seen ask + 1c, filled only from
real resting depth; any remainder rests as a post-only bid 1c above the best bid, filled only by real later trades, until tip.
Taker-only and maker-only (a full 100-contract bid) are shown for comparison. Pre-registered: EXP-014c in experiments/LOG.md.

## Primary: |model - Kalshi| >= 3: 87 orders
- combined: 80 settled orders with fills, 6048 contracts; filled on 100% of orders; P&L -356.75 $ on 3294.99 $ staked; per contract -0.070 $ (95% CI -0.182 to +0.042); win 50%
- taker: 80 settled orders with fills, 5602 contracts; filled on 100% of orders; P&L -465.34 $ on 3084.84 $ staked; per contract -0.075 $ (95% CI -0.186 to +0.036); win 50%
- maker-only: 20 settled orders with fills, 1855 contracts; filled on 26% of orders; P&L -70.13 $ on 879.92 $ staked; per contract -0.029 $ (95% CI -0.255 to +0.197); win 45%
- contracts resting at <= our limit when the order went in: median 161, under 100 on 39% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.007 $ (n 87)

## Sub-test (pre-registered Dec 11): gap >= 4, games evaluated from 2026-12-11T22:45Z: 13 orders
- combined: 11 settled orders with fills, 901 contracts; filled on 100% of orders; P&L -120.01 $ on 507.25 $ staked; per contract -0.027 $ (95% CI -0.357 to +0.303); win 55%
- taker: 11 settled orders with fills, 766 contracts; filled on 100% of orders; P&L -187.40 $ on 440.29 $ staked; per contract -0.037 $ (95% CI -0.361 to +0.287); win 55%
- maker-only: 5 settled orders with fills, 418 contracts; filled on 46% of orders; P&L +13.67 $ on 202.44 $ staked; per contract +0.114 $ (95% CI shown from 10 settled orders; only 5 so far, too few to judge); win 60%
- contracts resting at <= our limit when the order went in: median 110, under 100 on 46% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.024 $ (n 13)

## Shadow: 2.5 <= |model - Kalshi| < 3 (reported separately): 45 orders
- combined: 42 settled orders with fills, 3783 contracts; filled on 100% of orders; P&L -548.61 $ on 2049.67 $ staked; per contract -0.141 $ (95% CI -0.296 to +0.015); win 45%
- taker: 42 settled orders with fills, 3514 contracts; filled on 100% of orders; P&L -606.20 $ on 1919.44 $ staked; per contract -0.147 $ (95% CI -0.301 to +0.008); win 45%
- maker-only: 19 settled orders with fills, 1550 contracts; filled on 47% of orders; P&L -354.24 $ on 758.98 $ staked; per contract -0.225 $ (95% CI -0.442 to -0.009); win 26%
- contracts resting at <= our limit when the order went in: median 316, under 100 on 20% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.017 $ (n 45)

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

