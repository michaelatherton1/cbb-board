# EXP-014c Kalshi spread paper tracker, API bot simulation (paper only) - updated 2026-12-13 02:45 UTC

Checks Kalshi every 15 minutes, around the clock. Games evaluated once at first sighting 12-36 h before tip: 391.
Combined order (primary), sent 10 s after deciding: immediate-or-cancel at the seen ask + 1c, filled only from
real resting depth; any remainder rests as a post-only bid 1c above the best bid, filled only by real later trades, until tip.
Taker-only and maker-only (a full 100-contract bid) are shown for comparison. Pre-registered: EXP-014c in experiments/LOG.md.

## Primary: |model - Kalshi| >= 3: 51 orders
- combined: 46 settled orders with fills, 3825 contracts; filled on 100% of orders; P&L +193.80 $ on 2058.03 $ staked; per contract -0.013 $ (95% CI -0.160 to +0.134); win 57%
- taker: 46 settled orders with fills, 3538 contracts; filled on 100% of orders; P&L +109.22 $ on 1929.10 $ staked; per contract -0.019 $ (95% CI -0.165 to +0.128); win 57%
- maker-only: 11 settled orders with fills, 1037 contracts; filled on 22% of orders; P&L +109.95 $ on 485.48 $ staked; per contract +0.072 $ (95% CI -0.241 to +0.385); win 55%
- contracts resting at <= our limit when the order went in: median 200, under 100 on 29% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.006 $ (n 51)

## Sub-test (pre-registered Dec 11): gap >= 4, games evaluated from 2026-12-11T22:45Z: 3 orders
- combined: 1 settled orders with fills, 100 contracts; filled on 100% of orders; P&L +48.47 $ on 50.16 $ staked; per contract +0.485 $ (95% CI shown from 10 settled orders; only 1 so far, too few to judge); win 100%
- taker: 1 settled orders with fills, 71 contracts; filled on 100% of orders; P&L +32.36 $ on 37.40 $ staked; per contract +0.456 $ (95% CI shown from 10 settled orders; only 1 so far, too few to judge); win 100%
- maker-only: 1 settled orders with fills, 100 contracts; filled on 33% of orders; P&L +55.56 $ on 44.00 $ staked; per contract +0.556 $ (95% CI shown from 10 settled orders; only 1 so far, too few to judge); win 100%
- contracts resting at <= our limit when the order went in: median 540, under 100 on 33% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.057 $ (n 3)

## Shadow: 2.5 <= |model - Kalshi| < 3 (reported separately): 29 orders
- combined: 26 settled orders with fills, 2183 contracts; filled on 100% of orders; P&L -440.04 $ on 1166.20 $ staked; per contract -0.185 $ (95% CI -0.383 to +0.012); win 42%
- taker: 26 settled orders with fills, 2103 contracts; filled on 100% of orders; P&L -396.49 $ on 1123.00 $ staked; per contract -0.189 $ (95% CI -0.387 to +0.010); win 42%
- maker-only: 12 settled orders with fills, 1030 contracts; filled on 41% of orders; P&L -297.76 $ on 504.79 $ staked; per contract -0.233 $ (95% CI -0.508 to +0.042); win 25%
- contracts resting at <= our limit when the order went in: median 328, under 100 on 21% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.015 $ (n 29)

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

