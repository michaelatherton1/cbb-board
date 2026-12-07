# EXP-014c Kalshi spread paper tracker, API bot simulation (paper only) - updated 2026-12-07 12:00 UTC

Checks Kalshi every 15 minutes, around the clock. Games evaluated once at first sighting 12-36 h before tip: 171.
Combined order (primary), sent 10 s after deciding: immediate-or-cancel at the seen ask + 1c, filled only from
real resting depth; any remainder rests as a post-only bid 1c above the best bid, filled only by real later trades, until tip.
Taker-only and maker-only (a full 100-contract bid) are shown for comparison. Pre-registered: EXP-014c in experiments/LOG.md.

## Primary: |model - Kalshi| >= 3: 22 orders
- combined: 18 settled orders with fills, 1369 contracts; filled on 100% of orders; P&L -187.02 $ on 729.42 $ staked; per contract -0.229 $ (95% CI -0.458 to +0.000); win 39%
- taker: 18 settled orders with fills, 1369 contracts; filled on 100% of orders; P&L -187.02 $ on 729.42 $ staked; per contract -0.229 $ (95% CI -0.458 to +0.000); win 39%
- maker-only: 3 settled orders with fills, 291 contracts; filled on 14% of orders; P&L -36.35 $ on 135.07 $ staked; per contract -0.134 $ (95% CI shown from 10 settled orders; only 3 so far, too few to judge); win 33%
- contracts resting at <= our limit when the order went in: median 146, under 100 on 32% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: +0.001 $ (n 22)

## Shadow: 2.5 <= |model - Kalshi| < 3 (reported separately): 13 orders
- combined: 13 settled orders with fills, 883 contracts; filled on 100% of orders; P&L -228.35 $ on 477.08 $ staked; per contract -0.208 $ (95% CI -0.495 to +0.080); win 46%
- taker: 13 settled orders with fills, 803 contracts; filled on 100% of orders; P&L -184.80 $ on 433.88 $ staked; per contract -0.214 $ (95% CI -0.505 to +0.076); win 46%
- maker-only: 5 settled orders with fills, 500 contracts; filled on 38% of orders; P&L -140.20 $ on 238.00 $ staked; per contract -0.280 $ (95% CI shown from 10 settled orders; only 5 so far, too few to judge); win 20%
- contracts resting at <= our limit when the order went in: median 123, under 100 on 46% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.016 $ (n 13)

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

