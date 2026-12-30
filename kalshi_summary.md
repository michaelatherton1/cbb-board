# EXP-014c Kalshi spread paper tracker, API bot simulation (paper only) - updated 2026-12-30 14:45 UTC

Checks Kalshi every 15 minutes, around the clock. Games evaluated once at first sighting 12-36 h before tip: 891.
Combined order (primary), sent 10 s after deciding: immediate-or-cancel at the seen ask + 1c, filled only from
real resting depth; any remainder rests as a post-only bid 1c above the best bid, filled only by real later trades, until tip.
Taker-only and maker-only (a full 100-contract bid) are shown for comparison. Pre-registered: EXP-014c in experiments/LOG.md.

## Primary: |model - Kalshi| >= 3: 95 orders
- combined: 93 settled orders with fills, 7274 contracts; filled on 100% of orders; P&L -424.11 $ on 3969.43 $ staked; per contract -0.064 $ (95% CI -0.168 to +0.040); win 51%
- taker: 93 settled orders with fills, 6666 contracts; filled on 100% of orders; P&L -531.20 $ on 3688.48 $ staked; per contract -0.070 $ (95% CI -0.174 to +0.033); win 51%
- maker-only: 26 settled orders with fills, 2446 contracts; filled on 27% of orders; P&L -59.52 $ on 1157.83 $ staked; per contract -0.016 $ (95% CI -0.215 to +0.182); win 46%
- contracts resting at <= our limit when the order went in: median 182, under 100 on 37% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.010 $ (n 95)

## Sub-test (pre-registered Dec 11): gap >= 4, games evaluated from 2026-12-11T22:45Z: 18 orders
- combined: 18 settled orders with fills, 1601 contracts; filled on 100% of orders; P&L -107.28 $ on 884.63 $ staked; per contract -0.009 $ (95% CI -0.258 to +0.239); win 56%
- taker: 18 settled orders with fills, 1304 contracts; filled on 100% of orders; P&L -173.17 $ on 746.87 $ staked; per contract -0.026 $ (95% CI -0.273 to +0.220); win 56%
- maker-only: 9 settled orders with fills, 809 contracts; filled on 50% of orders; P&L +23.16 $ on 382.35 $ staked; per contract +0.079 $ (95% CI shown from 10 settled orders; only 9 so far, too few to judge); win 56%
- contracts resting at <= our limit when the order went in: median 268, under 100 on 39% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.027 $ (n 18)

## Shadow: 2.5 <= |model - Kalshi| < 3 (reported separately): 53 orders
- combined: 52 settled orders with fills, 4783 contracts; filled on 100% of orders; P&L -816.81 $ on 2601.95 $ staked; per contract -0.165 $ (95% CI -0.303 to -0.027); win 42%
- taker: 52 settled orders with fills, 4415 contracts; filled on 100% of orders; P&L -828.42 $ on 2426.18 $ staked; per contract -0.171 $ (95% CI -0.308 to -0.034); win 42%
- maker-only: 25 settled orders with fills, 1937 contracts; filled on 47% of orders; P&L -438.16 $ on 942.18 $ staked; per contract -0.205 $ (95% CI -0.393 to -0.016); win 28%
- contracts resting at <= our limit when the order went in: median 341, under 100 on 17% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.018 $ (n 53)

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

