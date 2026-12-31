import pickle, numpy as np, pandas as pd, itertools, sys
idx, close = pickle.load(open('/tmp/rz/idx.pkl','rb'))
T = pickle.load(open(sys.argv[1] if len(sys.argv)>1 else '/tmp/rz/trades_slip.pkl','rb'))
T = sorted(T, key=lambda t: t['i'])
TOP = {'donchian_h1','days5','squeeze','pdl','amd','kama_h4'}
DAY = 288
def sim(start_i, horizon_d, k, keys=None, maxrisk=100.0, lev=200, start=100.0, goals=(1000,2000), floor=20, maxopen=99, usem=True):
    E=start; opens=[]; hit={}; end_i=start_i+horizon_d*DAY  # bars approx (M5 market hours only, approx)
    end_t = idx[min(start_i,len(idx)-1)] + pd.Timedelta(days=horizon_d)
    peak=E
    for t in T:
        if t['i']<start_i: continue
        if idx[t['i']]>end_t: break
        # close finished
        still=[]
        for (j,pn,mg) in opens:
            if j<=t['i']: E+=pn
            else: still.append((j,pn,mg))
        opens=still
        for g in goals:
            if E>=g and g not in hit: hit[g]=(idx[t['i']]-idx[start_i]).days
        if E<=floor: return 'fail', hit, E
        if len(hit)==len(goals): return 'ok', hit, E
        if keys and t['key'] not in keys: continue
        if len(opens)>=maxopen: continue
        r=float(t['r']); dist=float(t['dist'])
        m = (float(t['pnl'])/r if r!=0 else 1.0) if usem else 1.0
        risk=min(k*m, k*2)
        lot=np.floor(E*risk/100/(100*dist)/0.01+1e-9)*0.01
        lot=max(0.01,lot)
        if lot*100*dist > E*maxrisk/100: continue
        price=close[t['i']]; mg=lot*100*price/lev
        if sum(o[2] for o in opens)+mg > E*0.9: continue
        opens.append((t['j'], lot*100*dist*r, mg))
    for (j,pn,mg) in opens: E+=pn
    for g in goals:
        if E>=g and g not in hit: hit[g]=horizon_d
    return ('fail' if E<=floor else 'none'), hit, E
starts=[i for i in range(0,len(idx),DAY*5) if idx[i]<=idx[-1]-pd.Timedelta(days=365)]
print('starts',len(starts))
def table(name, **kw):
    R=[sim(s,365,**kw) for s in starts]; n=len(R)
    f=sum(r[0]=='fail' for r in R)/n
    h1=[r[1][1000] for r in R if 1000 in r[1]]; h2=[r[1][2000] for r in R if 2000 in r[1]]
    med=np.median([r[2] for r in R])
    print(f"| {name} | {len(h1)/n*100:.0f}% | {np.median(h1) if h1 else float('nan'):.0f} | {len(h2)/n*100:.0f}% | {np.median(h2) if h2 else float('nan'):.0f} | {f*100:.0f}% | {med:,.0f} |", flush=True)
print('| Вариант | $1000 | дней | $2000 | дней | слив <$20 | медиана через год |')
for k in (2,3,5,8,10):
    table(f'все стратегии, риск {k}%', k=k)
for k in (2,3,5,8,10):
    table(f'6 лучших, риск {k}%', k=k, keys=TOP)
for k in (3,5,8):
  for mr in (15,25):
    table(f'6 лучших, риск {k}%, мин.лот не больше {mr}%', k=k, keys=TOP, maxrisk=mr)
for k in (5,8):
    table(f'6 лучших, риск {k}%, 1 сделка', k=k, keys=TOP, maxopen=1)
    table(f'6 лучших, риск {k}%, 2 сделки', k=k, keys=TOP, maxopen=2)
