# EXP-014c Kalshi spread paper tracker, API bot simulation (paper only) - updated 2026-12-20 00:19 UTC

Checks Kalshi every 15 minutes, around the clock. Games evaluated once at first sighting 12-36 h before tip: 645.
Combined order (primary), sent 10 s after deciding: immediate-or-cancel at the seen ask + 1c, filled only from
real resting depth; any remainder rests as a post-only bid 1c above the best bid, filled only by real later trades, until tip.
Taker-only and maker-only (a full 100-contract bid) are shown for comparison. Pre-registered: EXP-014c in experiments/LOG.md.

## Primary: |model - Kalshi| >= 3: 79 orders
- combined: 76 settled orders with fills, 5651 contracts; filled on 100% of orders; P&L -133.04 $ on 3078.14 $ staked; per contract -0.044 $ (95% CI -0.159 to +0.071); win 53%
- taker: 76 settled orders with fills, 5205 contracts; filled on 100% of orders; P&L -241.63 $ on 2867.99 $ staked; per contract -0.049 $ (95% CI -0.164 to +0.065); win 53%
- maker-only: 18 settled orders with fills, 1655 contracts; filled on 25% of orders; P&L +26.75 $ on 783.92 $ staked; per contract +0.022 $ (95% CI -0.218 to +0.262); win 50%
- contracts resting at <= our limit when the order went in: median 161, under 100 on 41% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.002 $ (n 79)

## Sub-test (pre-registered Dec 11): gap >= 4, games evaluated from 2026-12-11T22:45Z: 11 orders
- combined: 10 settled orders with fills, 801 contracts; filled on 100% of orders; P&L -63.28 $ on 452.26 $ staked; per contract +0.027 $ (95% CI -0.318 to +0.373); win 60%
- taker: 10 settled orders with fills, 666 contracts; filled on 100% of orders; P&L -130.67 $ on 385.30 $ staked; per contract +0.016 $ (95% CI -0.324 to +0.355); win 60%
- maker-only: 4 settled orders with fills, 318 contracts; filled on 45% of orders; P&L +64.11 $ on 152.44 $ staked; per contract +0.268 $ (95% CI shown from 10 settled orders; only 4 so far, too few to judge); win 75%
- contracts resting at <= our limit when the order went in: median 207, under 100 on 45% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.017 $ (n 11)

## Shadow: 2.5 <= |model - Kalshi| < 3 (reported separately): 39 orders
- combined: 37 settled orders with fills, 3283 contracts; filled on 100% of orders; P&L -465.63 $ on 1773.99 $ staked; per contract -0.137 $ (95% CI -0.303 to +0.029); win 46%
- taker: 37 settled orders with fills, 3113 contracts; filled on 100% of orders; P&L -471.19 $ on 1690.29 $ staked; per contract -0.142 $ (95% CI -0.308 to +0.024); win 46%
- maker-only: 16 settled orders with fills, 1250 contracts; filled on 41% of orders; P&L -304.92 $ on 610.98 $ staked; per contract -0.237 $ (95% CI -0.471 to -0.002); win 25%
- contracts resting at <= our limit when the order went in: median 302, under 100 on 18% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.015 $ (n 39)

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

