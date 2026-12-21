# EXP-014c Kalshi spread paper tracker, API bot simulation (paper only) - updated 2026-12-21 09:15 UTC

Checks Kalshi every 15 minutes, around the clock. Games evaluated once at first sighting 12-36 h before tip: 698.
Combined order (primary), sent 10 s after deciding: immediate-or-cancel at the seen ask + 1c, filled only from
real resting depth; any remainder rests as a post-only bid 1c above the best bid, filled only by real later trades, until tip.
Taker-only and maker-only (a full 100-contract bid) are shown for comparison. Pre-registered: EXP-014c in experiments/LOG.md.

## Primary: |model - Kalshi| >= 3: 84 orders
- combined: 79 settled orders with fills, 5948 contracts; filled on 100% of orders; P&L -295.07 $ on 3234.99 $ staked; per contract -0.063 $ (95% CI -0.175 to +0.049); win 51%
- taker: 79 settled orders with fills, 5502 contracts; filled on 100% of orders; P&L -403.66 $ on 3024.84 $ staked; per contract -0.068 $ (95% CI -0.180 to +0.044); win 51%
- maker-only: 20 settled orders with fills, 1855 contracts; filled on 27% of orders; P&L -70.13 $ on 879.92 $ staked; per contract -0.029 $ (95% CI -0.255 to +0.197); win 45%
- contracts resting at <= our limit when the order went in: median 169, under 100 on 39% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.005 $ (n 84)

## Sub-test (pre-registered Dec 11): gap >= 4, games evaluated from 2026-12-11T22:45Z: 12 orders
- combined: 11 settled orders with fills, 901 contracts; filled on 100% of orders; P&L -120.01 $ on 507.25 $ staked; per contract -0.027 $ (95% CI -0.357 to +0.303); win 55%
- taker: 11 settled orders with fills, 766 contracts; filled on 100% of orders; P&L -187.40 $ on 440.29 $ staked; per contract -0.037 $ (95% CI -0.361 to +0.287); win 55%
- maker-only: 5 settled orders with fills, 418 contracts; filled on 50% of orders; P&L +13.67 $ on 202.44 $ staked; per contract +0.114 $ (95% CI shown from 10 settled orders; only 5 so far, too few to judge); win 60%
- contracts resting at <= our limit when the order went in: median 139, under 100 on 50% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.022 $ (n 12)

## Shadow: 2.5 <= |model - Kalshi| < 3 (reported separately): 45 orders
- combined: 41 settled orders with fills, 3683 contracts; filled on 100% of orders; P&L -485.94 $ on 1988.67 $ staked; per contract -0.129 $ (95% CI -0.286 to +0.029); win 46%
- taker: 41 settled orders with fills, 3414 contracts; filled on 100% of orders; P&L -543.53 $ on 1858.44 $ staked; per contract -0.135 $ (95% CI -0.292 to +0.022); win 46%
- maker-only: 18 settled orders with fills, 1450 contracts; filled on 44% of orders; P&L -303.80 $ on 708.98 $ staked; per contract -0.210 $ (95% CI -0.436 to +0.017); win 28%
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

