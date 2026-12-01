import pandas as pd, numpy as np
S = pd.read_parquet('snaps.parquet')
S['tip'] = pd.to_datetime(S.tipoff, utc=True); S = S[S.t < S.tip]
S['hrs'] = (S.tip - S.t).dt.total_seconds() / 3600
R = pd.read_csv('/home/claude/wt/main-merge/data/out/results_games.csv')
R = R[R.d1 & R.margin.notna()].drop_duplicates('game_id').set_index('game_id')
# market home margin from DK snapshot (spread) and total line
sp = S[S.market == 'spread'].copy()
sp['M'] = np.where(sp.side == 'home', -sp.line, sp.line)
sp = sp.groupby(['game_id', 't', 'hrs'], as_index=False).M.mean()
tt = S[(S.market == 'total') & (S.side == 'over')].groupby(['game_id', 't', 'hrs'], as_index=False).line.mean().rename(columns={'line': 'M'})
def analyse(snap, kind):
    g = snap.sort_values('t').groupby('game_id')
    first = g.first().rename(columns={'M': 'M_first', 'hrs': 'hrs_first'}); last = g.last().rename(columns={'M': 'M_last', 'hrs': 'hrs_last'})
    x = first[['M_first', 'hrs_first']].join(last[['M_last', 'hrs_last']]).join(R, how='inner')
    if kind == 'spread':
        x['model'] = x.pred_margin; x['M_open'] = -x.spread_open; x['M_close'] = -x.spread_close; x['act'] = x.margin
    else:
        bias = (R.total_close - R.pred_total).mean()        # approximate season-to-date bias (report only)
        x['model'] = x.pred_total + bias; x['M_open'] = x.total_open; x['M_close'] = x.total_close; x['act'] = x.total
    x = x.dropna(subset=['M_open', 'M_close', 'M_first'])
    x = x[(x.M_open - x.M_first).abs() <= 6]                  # drop sign/data errors between sources
    print(f"\n===== {kind.upper()}: {len(x)} games with open, first-seen (game day), and close =====")
    print(f"first DK line seen by the dashboard: median {x.hrs_first.median():.1f} h before tip (range {x.hrs_first.quantile(.1):.1f}-{x.hrs_first.quantile(.9):.1f})")
    # A) selected on the OPEN (what EXP-012 measured): how much of the move toward the model was left at first sighting?
    s = np.sign(x.model - x.M_open); big = (x.model - x.M_open).abs() >= 3
    tot = ((x.M_close - x.M_open) * s)[big]; done = ((x.M_first - x.M_open) * s)[big]; left = ((x.M_close - x.M_first) * s)[big]
    print(f"A) |model - OPEN| >= 3 (n {big.sum()}): open->close move toward model {tot.mean():+.2f} pts; already done at first sighting {done.mean():+.2f} "
          f"({done.mean()/tot.mean():.0%}); left {left.mean():+.2f}")
    # B) the bettable rule: selected on the FIRST-SEEN line
    s2 = np.sign(x.model - x.M_first)
    for th in (2, 3, 5):
        b = (x.model - x.M_first).abs() >= th
        clv = ((x.M_close - x.M_first) * s2)[b]; res = ((x.act - x.M_first) * s2)[b]
        w, l = (res > 0).sum(), (res < 0).sum()
        se = clv.std() / np.sqrt(len(clv))
        print(f"B) |model - FIRST-SEEN| >= {th}: n {b.sum():3d}  line then moved toward model {clv.mean():+.2f} pts (95% CI {clv.mean()-1.96*se:+.2f} to {clv.mean()+1.96*se:+.2f}), "
              f"toward {(clv > 0).mean():.0%} / away {(clv < 0).mean():.0%};  ATS from first-seen {w}-{l} = {w/max(w+l,1):.1%}")
    # C) remaining move by hours before tip (any snapshot), selected at that snapshot with |model - M| >= 3
    y = snap.join(x[['model', 'M_close']], on='game_id', how='inner')
    y['d'] = y.model - y.M; y = y[y.d.abs() >= 3]
    y['rem'] = (y.M_close - y.M) * np.sign(y.d)
    y['bucket'] = pd.cut(y.hrs, [0, 2, 4, 6, 8, 10, 13, 30], labels=['0-2h', '2-4h', '4-6h', '6-8h', '8-10h', '10-13h', '13h+'])
    print("C) remaining move toward the model from a snapshot to the close, by hours before tip (|model - line| >= 3 at that snapshot):")
    print(y.groupby('bucket', observed=True).rem.agg(['mean', 'count']).round(2).T.to_string())
analyse(sp, 'spread'); analyse(tt, 'total')

print("\n===== SANITY: same-source check (DK first-seen -> DK last snapshot before tip) =====")
for snap, kind in [(sp, 'spread'), (tt, 'total')]:
    g = snap.sort_values('t').groupby('game_id'); f = g.first(); l = g.last()
    x = f[['M', 'hrs']].rename(columns={'M': 'F', 'hrs': 'hf'}).join(l[['M', 'hrs']].rename(columns={'M': 'L', 'hrs': 'hl'})).join(R, how='inner')
    x['close'] = -x.spread_close if kind == 'spread' else x.total_close
    x['model'] = x.pred_margin if kind == 'spread' else x.pred_total + (R.total_close - R.pred_total).mean()
    x = x.dropna(subset=['close'])
    print(f"{kind}: |DK last snapshot - ESPN close| mean {(x.L - x.close).abs().mean():.2f} pts (last snapshot median {x.hl.median():.1f} h before tip)")
    s = np.sign(x.model - x.F); b = (x.model - x.F).abs() >= 3
    m1 = ((x.L - x.F) * s)[b]; m2 = ((x.close - x.L) * s)[b]
    print(f"   |model - first| >= 3 (n {b.sum()}): first->last DK snapshot {m1.mean():+.2f} (toward {(m1>0).mean():.0%}, away {(m1<0).mean():.0%}); last snapshot->ESPN close {m2.mean():+.2f}")
