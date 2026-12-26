# EXP-014c Kalshi spread paper tracker, API bot simulation (paper only) - updated 2026-12-26 20:45 UTC

Checks Kalshi every 15 minutes, around the clock. Games evaluated once at first sighting 12-36 h before tip: 782.
Combined order (primary), sent 10 s after deciding: immediate-or-cancel at the seen ask + 1c, filled only from
real resting depth; any remainder rests as a post-only bid 1c above the best bid, filled only by real later trades, until tip.
Taker-only and maker-only (a full 100-contract bid) are shown for comparison. Pre-registered: EXP-014c in experiments/LOG.md.

## Primary: |model - Kalshi| >= 3: 90 orders
- combined: 90 settled orders with fills, 6974 contracts; filled on 100% of orders; P&L -454.92 $ on 3805.43 $ staked; per contract -0.069 $ (95% CI -0.175 to +0.036); win 50%
- taker: 90 settled orders with fills, 6366 contracts; filled on 100% of orders; P&L -562.01 $ on 3524.48 $ staked; per contract -0.076 $ (95% CI -0.181 to +0.029); win 50%
- maker-only: 25 settled orders with fills, 2355 contracts; filled on 28% of orders; P&L -108.32 $ on 1115.92 $ staked; per contract -0.038 $ (95% CI -0.240 to +0.163); win 44%
- contracts resting at <= our limit when the order went in: median 169, under 100 on 39% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.010 $ (n 90)

## Sub-test (pre-registered Dec 11): gap >= 4, games evaluated from 2026-12-11T22:45Z: 15 orders
- combined: 15 settled orders with fills, 1301 contracts; filled on 100% of orders; P&L -138.09 $ on 720.63 $ staked; per contract -0.032 $ (95% CI -0.309 to +0.246); win 53%
- taker: 15 settled orders with fills, 1004 contracts; filled on 100% of orders; P&L -203.98 $ on 582.87 $ staked; per contract -0.052 $ (95% CI -0.326 to +0.222); win 53%
- maker-only: 8 settled orders with fills, 718 contracts; filled on 53% of orders; P&L -25.64 $ on 340.44 $ staked; per contract +0.022 $ (95% CI shown from 10 settled orders; only 8 so far, too few to judge); win 50%
- contracts resting at <= our limit when the order went in: median 110, under 100 on 47% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.033 $ (n 15)

## Shadow: 2.5 <= |model - Kalshi| < 3 (reported separately): 48 orders
- combined: 48 settled orders with fills, 4383 contracts; filled on 100% of orders; P&L -685.12 $ on 2377.10 $ staked; per contract -0.151 $ (95% CI -0.295 to -0.007); win 44%
- taker: 48 settled orders with fills, 4015 contracts; filled on 100% of orders; P&L -696.73 $ on 2201.33 $ staked; per contract -0.158 $ (95% CI -0.302 to -0.015); win 44%
- maker-only: 22 settled orders with fills, 1819 contracts; filled on 46% of orders; P&L -384.52 $ on 888.07 $ staked; per contract -0.215 $ (95% CI -0.415 to -0.016); win 27%
- contracts resting at <= our limit when the order went in: median 334, under 100 on 19% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.018 $ (n 48)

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

