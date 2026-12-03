# EXP-014b Kalshi spread paper tracker, API bot simulation (paper only) - updated 2026-12-03 21:12 UTC

Checks Kalshi every hour, around the clock. Games evaluated once at first sighting 12-36 h before tip: 70.
Orders are simulated as a bot would send them 10 s after deciding: immediate-or-cancel at the seen ask + 1c,
filled only from real resting depth; or a post-only bid 1c above the best bid, filled only by real later trades.
Pre-registered rule and stop: EXP-014b in experiments/LOG.md.

## Primary: |model - Kalshi| >= 3: 5 orders
- taker: 2 settled orders with fills, 200 contracts; filled on 100% of orders; P&L +95.50 $ on 101.00 $ staked; per contract +0.478 $ (95% CI +0.448 to +0.507); win 100%
- maker: 0 settled orders with fills, 0 contracts; filled on 20% of orders
- contracts resting at <= our limit when the order went in: median 330, under 100 on 20% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: +0.023 $ (n 5)

## Shadow: 2.5 <= |model - Kalshi| < 3 (reported separately): 5 orders
- taker: 5 settled orders with fills, 478 contracts; filled on 100% of orders; P&L -53.56 $ on 245.19 $ staked; per contract -0.130 $ (95% CI -0.606 to +0.346); win 40%
- maker: 3 settled orders with fills, 300 contracts; filled on 60% of orders; P&L +57.69 $ on 141.00 $ staked; per contract +0.192 $ (95% CI -0.453 to +0.838); win 67%
- contracts resting at <= our limit when the order went in: median 444, under 100 on 20% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.003 $ (n 5)

## EXP-014 (before the API switch; 90 s manual delay): 1 orders
- taker: 1 settled orders with fills, 100 contracts; filled on 100% of orders; P&L -52.75 $ on 51.00 $ staked; per contract -0.527 $ (95% CI +nan to +nan); win 0%
- maker: 1 settled orders with fills, 100 contracts; filled on 100% of orders; P&L -49.44 $ on 49.00 $ staked; per contract -0.494 $ (95% CI +nan to +nan); win 0%
- Kalshi price of the bet side, seen ask -> last mid before tip: +0.035 $ (n 1)

