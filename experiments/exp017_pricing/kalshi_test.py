"""Model vs real Kalshi asks at 10 am ET on game day (Jan-Apr 2026, ~400 games per league, from KalshiEarlyMaker/kalshi.db).
Costs: pay the ask + taker fee 0.07*q*(1-q) (rounded per contract here, i.e. not rounded up per order: assumption)."""
import sys, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
from sklearn.linear_model import LogisticRegression
sys.path.insert(0,'/home/claude/cbb-board/cbb'); from names import team_aliases, match_games, best_score
ev=[l.split('|') for l in open('kalshi_events.txt').read().splitlines()]
rows=[]
for e in ev:
    lg,code=e[0],e[1]; a=e[2:7]; b=e[7:12]
    rows.append(dict(lg=lg,code=code,date=pd.Timestamp(2000+int(code[:2]),{'JAN':1,'FEB':2,'MAR':3,'APR':4,'MAY':5,'JUN':6,'OCT':10,'NOV':11,'DEC':12}[code[2:5]],int(code[5:7])),
        t1=a[0],n1=a[1],r1=int(a[2]),b1=float(a[3] or 'nan'),a1=float(a[4] or 'nan'),t2=b[0],n2=b[1],r2=int(b[2]),b2=float(b[3] or 'nan'),a2=float(b[4] or 'nan')))
K=pd.DataFrame(rows)
# ---- NBA: Kalshi codes -> ESPN display names
NB={'ATL':'Atlanta Hawks','BOS':'Boston Celtics','BKN':'Brooklyn Nets','CHA':'Charlotte Hornets','CHI':'Chicago Bulls','CLE':'Cleveland Cavaliers','DAL':'Dallas Mavericks','DEN':'Denver Nuggets','DET':'Detroit Pistons','GSW':'Golden State Warriors','HOU':'Houston Rockets','IND':'Indiana Pacers','LAC':'LA Clippers','LAL':'Los Angeles Lakers','MEM':'Memphis Grizzlies','MIA':'Miami Heat','MIL':'Milwaukee Bucks','MIN':'Minnesota Timberwolves','NOP':'New Orleans Pelicans','NYK':'New York Knicks','OKC':'Oklahoma City Thunder','ORL':'Orlando Magic','PHI':'Philadelphia 76ers','PHX':'Phoenix Suns','POR':'Portland Trail Blazers','SAC':'Sacramento Kings','SAS':'San Antonio Spurs','TOR':'Toronto Raptors','UTA':'Utah Jazz','WAS':'Washington Wizards'}
n=K[K.lg=='N'].copy(); bad=set(n.t1)|set(n.t2); bad-=set(NB); print('unknown NBA codes',bad)
P=pd.read_parquet('nba_model_preds.parquet'); P['d']=pd.to_datetime(P.game_date).dt.tz_localize(None).dt.normalize()
out=[]
for r in n.itertuples():
    for lag in (0,-1,1):
        m=P[(P.d==r.date+pd.Timedelta(days=lag))&P.home.isin([NB.get(r.t1),NB.get(r.t2)])&P.away.isin([NB.get(r.t1),NB.get(r.t2)])]
        if len(m)==1: break
    if len(m)!=1: continue
    g=m.iloc[0]; h1=NB[r.t1]==g.home
    out.append(dict(lg='NBA',game_id=g.game_id,date=r.date,y=float(g.margin>0),p_model=g.p_model,
        hb=r.b1 if h1 else r.b2, ha=r.a1 if h1 else r.a2, ab=r.b2 if h1 else r.b1, aa=r.a2 if h1 else r.a1, kal_home_won=(r.r1 if h1 else r.r2)))
N=pd.DataFrame(out); print('NBA matched',len(N),'of',len(n),'| result agrees with box score:',float((N.kal_home_won==N.y).mean()))
# ---- College: name matching with the repo's matcher
c=K[K.lg=='C'].copy()
sched=pd.read_parquet('/home/claude/work/cbb/data/sched_2026.parquet'); al=team_aliases(sched)
bt=pd.read_parquet('/home/claude/work/cbb/data/backtest_imp_control.parquet').drop_duplicates('game_id'); bt=bt[bt.season==2026]
games=bt[['game_id','home_id','away_id','date']].copy(); games['date']=pd.to_datetime(games.date)
evs=pd.DataFrame(dict(event_key=c.code,date=c.date,team1=c.n1,team2=c.n2))
mm=match_games(evs,games,al)
out=[]
for r in c.itertuples():
    if r.code not in mm: continue
    gid=mm[r.code][0]; g=bt[bt.game_id==gid].iloc[0]
    s1h,s1a=best_score(r.n1,al.get(g.home_id,[])),best_score(r.n1,al.get(g.away_id,[]))
    h1=s1h>s1a
    out.append(dict(lg='CBB',game_id=gid,date=r.date,y=float(g.margin>0),p_model=g.p_home,
        hb=r.b1 if h1 else r.b2, ha=r.a1 if h1 else r.a2, ab=r.b2 if h1 else r.b1, aa=r.a2 if h1 else r.a1, kal_home_won=(r.r1 if h1 else r.r2)))
C=pd.DataFrame(out); print('College matched',len(C),'of',len(c),'| result agrees with box score:',float((C.kal_home_won==C.y).mean()))
D=pd.concat([N,C]); D=D[D.kal_home_won==D.y]
for k in ('hb','ha','ab','aa'): D[k]=D[k]/100
D=D[(D.ha>0)&(D.aa>0)&(D.ha<1)&(D.aa<1)]
D['p_k']=((D.hb+D.ha)/2+(1-(D.ab+D.aa)/2))/2
D['spread_c']=100*((D.ha-D.hb)+(D.aa-D.ab))/2
# closing (DK / consensus) where available
L=pd.concat([pd.read_parquet(f) for f in ('lines_nba_2026.parquet','lines_mbb_2026.parquet')])
for col in ('ml_home_close','ml_away_close'): L[col]=pd.to_numeric(L[col],errors='coerce')
imp=lambda x: np.where(x>0,100/(x+100),-x/(-x+100))
ok=L.ml_home_close.abs().ge(100)&L.ml_away_close.abs().ge(100); L=L[ok]; L['p_close']=imp(L.ml_home_close)/(imp(L.ml_home_close)+imp(L.ml_away_close))
D=D.merge(L[['game_id','p_close']],on='game_id',how='left')
D.to_parquet('kalshi_10am.parquet'); print(D.groupby('lg').agg(n=('y','size'),avg_spread_c=('spread_c','median'),with_close=('p_close',lambda s:s.notna().sum())))
