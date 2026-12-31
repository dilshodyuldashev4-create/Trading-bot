"""Две флэтовые стратегии вместе со «стеной объёма», как в боте (reports/range_regime_research.md).

    python scripts/range_regime_combo.py
"""
import sys; sys.path[:0]=['scripts','.']  # запуск из корня репозитория
import numpy as np, range_regime_research as Q, indicator_research as R
real, mir = Q.W.E.load_all(); fr, fm = Q.P7.wall(real[1]), Q.P7.wall(mir[1])
def wl(s,f): b,so=f; return np.where(((s==1)&b)|((s==-1)&so),s,0).astype(np.int8)
kc=lambda d: Q.kc_g(d,Q.adx_th(d,20)); st18=lambda d: Q.st_g(d,Q.adx_th(d,18))
for nm_, mk in (("kc", {"x":kc}), ("st", {"y":st18}), ("kc+st", {"x":kc,"y":st18})):
    nr={k:wl(f(real[1]),fr) for k,f in mk.items()}; nm={k:wl(f(mir[1]),fm) for k,f in mk.items()}
    Q.TP_NEW.clear(); Q.TP_NEW.update({k:3.0 for k in mk})
    s=Q._P8run(real,fr,nr); ss=Q._P8run(real,fr,nr,slip=R.SLIP); sm=Q._P8run(mir,fm,nm)
    print(Q.row(nm_+" (со стеной объёма, как в боте)",s,ss,sm),flush=True)
    if nm_=="kc+st":
        import pandas as pd
        r=Q._P8run(real,fr,nr); print({k:r[k] for k in r if not isinstance(r[k],(list,dict,np.ndarray,pd.Series))})
