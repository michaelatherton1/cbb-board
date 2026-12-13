# EXP-014c Kalshi spread paper tracker, API bot simulation (paper only) - updated 2026-12-13 03:15 UTC

Checks Kalshi every 15 minutes, around the clock. Games evaluated once at first sighting 12-36 h before tip: 396.
Combined order (primary), sent 10 s after deciding: immediate-or-cancel at the seen ask + 1c, filled only from
real resting depth; any remainder rests as a post-only bid 1c above the best bid, filled only by real later trades, until tip.
Taker-only and maker-only (a full 100-contract bid) are shown for comparison. Pre-registered: EXP-014c in experiments/LOG.md.

## Primary: |model - Kalshi| >= 3: 52 orders
- combined: 47 settled orders with fills, 3925 contracts; filled on 100% of orders; P&L +130.25 $ on 2119.92 $ staked; per contract -0.026 $ (95% CI -0.172 to +0.120); win 55%
- taker: 47 settled orders with fills, 3638 contracts; filled on 100% of orders; P&L +45.67 $ on 1990.99 $ staked; per contract -0.032 $ (95% CI -0.177 to +0.114); win 55%
- maker-only: 11 settled orders with fills, 1037 contracts; filled on 21% of orders; P&L +109.95 $ on 485.48 $ staked; per contract +0.072 $ (95% CI -0.241 to +0.385); win 55%
- contracts resting at <= our limit when the order went in: median 194, under 100 on 31% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.007 $ (n 52)

## Sub-test (pre-registered Dec 11): gap >= 4, games evaluated from 2026-12-11T22:45Z: 3 orders
- combined: 2 settled orders with fills, 200 contracts; filled on 100% of orders; P&L -15.08 $ on 112.05 $ staked; per contract -0.075 $ (95% CI shown from 10 settled orders; only 2 so far, too few to judge); win 50%
- taker: 2 settled orders with fills, 171 contracts; filled on 100% of orders; P&L -31.19 $ on 99.29 $ staked; per contract -0.090 $ (95% CI shown from 10 settled orders; only 2 so far, too few to judge); win 50%
- maker-only: 1 settled orders with fills, 100 contracts; filled on 33% of orders; P&L +55.56 $ on 44.00 $ staked; per contract +0.556 $ (95% CI shown from 10 settled orders; only 1 so far, too few to judge); win 100%
- contracts resting at <= our limit when the order went in: median 540, under 100 on 33% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.057 $ (n 3)

## Shadow: 2.5 <= |model - Kalshi| < 3 (reported separately): 30 orders
- combined: 27 settled orders with fills, 2283 contracts; filled on 100% of orders; P&L -393.79 $ on 1218.20 $ staked; per contract -0.161 $ (95% CI -0.357 to +0.034); win 44%
- taker: 27 settled orders with fills, 2203 contracts; filled on 100% of orders; P&L -350.24 $ on 1175.00 $ staked; per contract -0.164 $ (95% CI -0.361 to +0.032); win 44%
- maker-only: 12 settled orders with fills, 1030 contracts; filled on 40% of orders; P&L -297.76 $ on 504.79 $ staked; per contract -0.233 $ (95% CI -0.508 to +0.042); win 25%
- contracts resting at <= our limit when the order went in: median 304, under 100 on 23% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.017 $ (n 30)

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

