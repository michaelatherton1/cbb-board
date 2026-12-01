import pandas as pd, numpy as np
C = '/home/claude/wt/cbbd-data/cbbd/'
teams = pd.read_parquet(C + 'teams.parquet'); t2e = dict(zip(teams.id, pd.to_numeric(teams.sourceId, errors='coerce')))
L = pd.read_parquet(C + 'lines.parquet'); L = L[L.spreadOpen.notna() | L.overUnderOpen.notna()].copy()
L['h'] = L.homeTeamId.map(t2e); L['a'] = L.awayTeamId.map(t2e)
L['d'] = pd.to_datetime(L.startDate, utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None).dt.normalize()
P25 = pd.read_parquet('/home/claude/wt/exp-011/data/backtest_exp011.parquet'); P25 = P25[(P25.season == 2025) & P25.d1]
P27 = pd.read_parquet('pred_2027_exp011.parquet'); P27 = P27[P27.d1] if 'd1' in P27 else P27
def join(P, season, prov):
    l = L[(L.season == season) & (L.provider == prov)].dropna(subset=['h', 'a'])
    P = P.copy(); P['date'] = pd.to_datetime(P.date).dt.normalize()
    out = []
    for flip in (False, True):
        k = l.rename(columns={'h': 'home_id', 'a': 'away_id'}) if not flip else l.rename(columns={'h': 'away_id', 'a': 'home_id'})
        k = k.assign(home_id=k.home_id.astype(float), away_id=k.away_id.astype(float))
        m = P.assign(home_id=P.home_id.astype(float), away_id=P.away_id.astype(float)).merge(k, on=['home_id', 'away_id'])
        m = m[(m.date - m.d).abs() <= pd.Timedelta(days=1)]
        sg = -1.0 if flip else 1.0
        m['open_m'] = -m.spreadOpen * sg; m['close_m'] = -m.spread * sg   # home expected margin
        m['open_t'] = m.overUnderOpen; m['close_t'] = m.overUnder
        out.append(m)
    m = pd.concat(out).drop_duplicates('game_id').reset_index(drop=True)
    return m
def bias_adj(m):                     # leak-free totals bias: expanding mean of (open - model) over earlier dates
    m = m.sort_values('date'); g = m.groupby('date').apply(lambda x: (x.open_t - x.pred_total).sum(), include_groups=False)
    c = m.groupby('date').size(); prior = (g.cumsum().shift(1) / c.cumsum().shift(1)).fillna(0)
    return (m.pred_total + m.date.map(prior)).sort_index()
def report(m, name):
    m = m.copy(); m['day'] = (m.date - m.date.min()).dt.days if 'day' not in m or m['day'].isna().all() else m['day']
    print(f"\n=== {name}: matched {len(m)} games ===")
    for kind, mod, op, cl, act in [('SPREAD', m.pred_margin, m.open_m, m.close_m, m.margin), ('TOTAL', bias_adj(m), m.open_t, m.close_t, m.total)]:
        ok = op.notna() & cl.notna(); mod, op, cl, act, day = mod[ok], op[ok], cl[ok], act[ok], m.day[ok]
        print(f" {kind} n={ok.sum()}  MAE open {np.abs(act-op).mean():.3f} close {np.abs(act-cl).mean():.3f} model {np.abs(act-mod).mean():.3f}")
        ws = np.arange(0, 1.01, 0.1)
        for lo, hi in [(0, 14), (15, 200)]:
            s = day.between(lo, hi)
            if s.sum() < 100: continue
            mm = [np.abs(act[s] - (op[s] + w * (mod[s] - op[s]))).mean() for w in ws]; k = int(np.argmin(mm))
            print(f"   days {lo}-{hi}: n={s.sum()} best w {ws[k]:.1f}: blend {mm[k]:.3f} vs open {mm[0]:.3f} ({mm[k]-mm[0]:+.3f}); vs close {np.abs(act[s]-cl[s]).mean():.3f}")
        d = mod - op; mv = cl - op
        print(f"   line move ~ (model-open): slope {np.polyfit(d, mv, 1)[0]:.3f}")
        for t in (2, 3, 5):
            s = d.abs() >= t
            moved = s & (mv != 0)
            toward = (np.sign(mv[moved]) == np.sign(d[moved])).mean()
            res = (act - op)[s] * np.sign(d[s]); win = (res > 0).sum(); loss = (res < 0).sum()
            resc = (act - cl)[s] * np.sign(d[s]); winc = (resc > 0).sum(); lossc = (resc < 0).sum()
            print(f"   |model-open|>={t}: n={s.sum():4d} line moved toward model {toward:.0%} | bet at OPEN {win}-{loss} = {win/max(1,win+loss):.1%} | at CLOSE {winc}-{lossc} = {winc/max(1,winc+lossc):.1%}")
report(join(P27, 2027, 'Draft Kings'), '2027 DraftKings (Nov 1-29)')
report(join(P27, 2027, 'Bovada'), '2027 Bovada (Nov 1-29)')
report(join(P25, 2025, 'ESPN BET'), '2025 ESPN BET (about 1/3 of games)')
