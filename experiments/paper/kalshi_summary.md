# EXP-014b Kalshi spread paper tracker, API bot simulation (paper only) - updated 2026-12-01 23:23 UTC

Checks Kalshi every hour, around the clock. Games evaluated once at first sighting 12-36 h before tip: 6.
Orders are simulated as a bot would send them 10 s after deciding: immediate-or-cancel at the seen ask + 1c,
filled only from real resting depth; or a post-only bid 1c above the best bid, filled only by real later trades.
Pre-registered rule and stop: EXP-014b in experiments/LOG.md.

## Primary: |model - Kalshi| >= 3: 0 orders
- taker: 0 settled orders with fills, 0 contracts; filled on nan% of orders
- maker: 0 settled orders with fills, 0 contracts; filled on nan% of orders
- Kalshi price move: none yet

## Shadow: 2.5 <= |model - Kalshi| < 3 (reported separately): 0 orders
- taker: 0 settled orders with fills, 0 contracts; filled on nan% of orders
- maker: 0 settled orders with fills, 0 contracts; filled on nan% of orders
- Kalshi price move: none yet

## EXP-014 (before the API switch; 90 s manual delay): 1 orders
- taker: 0 settled orders with fills, 0 contracts; filled on 100% of orders
- maker: 0 settled orders with fills, 0 contracts; filled on 0% of orders
- Kalshi price of the bet side, seen ask -> last mid before tip: -0.015 $ (n 1)

