# EXP-014c Kalshi spread paper tracker, API bot simulation (paper only) - updated 2026-12-30 02:45 UTC

Checks Kalshi every 15 minutes, around the clock. Games evaluated once at first sighting 12-36 h before tip: 891.
Combined order (primary), sent 10 s after deciding: immediate-or-cancel at the seen ask + 1c, filled only from
real resting depth; any remainder rests as a post-only bid 1c above the best bid, filled only by real later trades, until tip.
Taker-only and maker-only (a full 100-contract bid) are shown for comparison. Pre-registered: EXP-014c in experiments/LOG.md.

## Primary: |model - Kalshi| >= 3: 95 orders
- combined: 91 settled orders with fills, 7074 contracts; filled on 100% of orders; P&L -406.67 $ on 3855.43 $ staked; per contract -0.063 $ (95% CI -0.169 to +0.042); win 51%
- taker: 91 settled orders with fills, 6466 contracts; filled on 100% of orders; P&L -513.76 $ on 3574.48 $ staked; per contract -0.070 $ (95% CI -0.175 to +0.035); win 51%
- maker-only: 26 settled orders with fills, 2446 contracts; filled on 27% of orders; P&L -59.52 $ on 1157.83 $ staked; per contract -0.016 $ (95% CI -0.215 to +0.182); win 46%
- contracts resting at <= our limit when the order went in: median 182, under 100 on 37% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.010 $ (n 95)

## Sub-test (pre-registered Dec 11): gap >= 4, games evaluated from 2026-12-11T22:45Z: 18 orders
- combined: 16 settled orders with fills, 1401 contracts; filled on 100% of orders; P&L -89.84 $ on 770.63 $ staked; per contract +0.000 $ (95% CI -0.267 to +0.267); win 56%
- taker: 16 settled orders with fills, 1104 contracts; filled on 100% of orders; P&L -155.73 $ on 632.87 $ staked; per contract -0.018 $ (95% CI -0.283 to +0.246); win 56%
- maker-only: 9 settled orders with fills, 809 contracts; filled on 50% of orders; P&L +23.16 $ on 382.35 $ staked; per contract +0.079 $ (95% CI shown from 10 settled orders; only 9 so far, too few to judge); win 56%
- contracts resting at <= our limit when the order went in: median 268, under 100 on 39% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.027 $ (n 18)

## Shadow: 2.5 <= |model - Kalshi| < 3 (reported separately): 53 orders
- combined: 49 settled orders with fills, 4483 contracts; filled on 100% of orders; P&L -748.74 $ on 2439.07 $ staked; per contract -0.161 $ (95% CI -0.304 to -0.019); win 43%
- taker: 49 settled orders with fills, 4115 contracts; filled on 100% of orders; P&L -760.35 $ on 2263.30 $ staked; per contract -0.168 $ (95% CI -0.310 to -0.026); win 43%
- maker-only: 23 settled orders with fills, 1836 contracts; filled on 47% of orders; P&L -393.30 $ on 896.77 $ staked; per contract -0.228 $ (95% CI -0.420 to -0.036); win 26%
- contracts resting at <= our limit when the order went in: median 341, under 100 on 17% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.019 $ (n 53)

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

