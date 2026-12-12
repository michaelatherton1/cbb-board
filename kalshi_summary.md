# EXP-014c Kalshi spread paper tracker, API bot simulation (paper only) - updated 2026-12-12 14:15 UTC

Checks Kalshi every 15 minutes, around the clock. Games evaluated once at first sighting 12-36 h before tip: 372.
Combined order (primary), sent 10 s after deciding: immediate-or-cancel at the seen ask + 1c, filled only from
real resting depth; any remainder rests as a post-only bid 1c above the best bid, filled only by real later trades, until tip.
Taker-only and maker-only (a full 100-contract bid) are shown for comparison. Pre-registered: EXP-014c in experiments/LOG.md.

## Primary: |model - Kalshi| >= 3: 49 orders
- combined: 40 settled orders with fills, 3225 contracts; filled on 100% of orders; P&L -79.37 $ on 1741.22 $ staked; per contract -0.083 $ (95% CI -0.241 to +0.075); win 50%
- taker: 40 settled orders with fills, 2967 contracts; filled on 100% of orders; P&L -147.84 $ on 1625.06 $ staked; per contract -0.089 $ (95% CI -0.246 to +0.068); win 50%
- maker-only: 9 settled orders with fills, 837 contracts; filled on 20% of orders; P&L +0.83 $ on 395.48 $ staked; per contract -0.033 $ (95% CI shown from 10 settled orders; only 9 so far, too few to judge); win 44%
- contracts resting at <= our limit when the order went in: median 189, under 100 on 31% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.006 $ (n 49)

## Sub-test (pre-registered Dec 11): gap >= 4, games evaluated from 2026-12-11T22:45Z: 2 orders
- combined: 0 settled orders with fills, 0 contracts; filled on 100% of orders
- taker: 0 settled orders with fills, 0 contracts; filled on 100% of orders
- maker-only: 0 settled orders with fills, 0 contracts; filled on 50% of orders
- contracts resting at <= our limit when the order went in: median 306, under 100 on 50% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.055 $ (n 2)

## Shadow: 2.5 <= |model - Kalshi| < 3 (reported separately): 28 orders
- combined: 19 settled orders with fills, 1483 contracts; filled on 100% of orders; P&L -148.20 $ on 786.53 $ staked; per contract -0.100 $ (95% CI -0.342 to +0.142); win 53%
- taker: 19 settled orders with fills, 1403 contracts; filled on 100% of orders; P&L -104.65 $ on 743.33 $ staked; per contract -0.104 $ (95% CI -0.349 to +0.140); win 53%
- maker-only: 9 settled orders with fills, 730 contracts; filled on 43% of orders; P&L -140.44 $ on 348.79 $ staked; per contract -0.136 $ (95% CI shown from 10 settled orders; only 9 so far, too few to judge); win 33%
- contracts resting at <= our limit when the order went in: median 304, under 100 on 21% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.015 $ (n 28)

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

