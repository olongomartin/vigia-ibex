"""¿Es peor comprar en máximos sin ruptura? Categorías fijadas antes de ver resultados."""
import csv, sys, warnings, numpy as np, pandas as pd, vigia as v
warnings.filterwarnings("ignore"); D="--demo" in sys.argv; F={}
for i,f in enumerate(csv.DictReader(open("valores.csv",encoding="utf-8"))):
    if f["sector"]: F.setdefault(f["mercado"],[]).append((i,f))
if D: F={k:x[:8] for k,x in F.items()}
N=["cualquier dia sobre 200","ruptura: pausa>=25, <=5% del nivel","ruptura + volumen>=40%","maximo sin pausa (<25)","maximo, >25% sobre su media","rompe resistencia (no maximo anual), sobre 200","5-25 ses. tras ruptura buena, >5% del nivel"]
R={(n,p,h):[[],[],[]] for n in N for p in(0,1) for h in(63,126)}
for mk,fs in F.items():
    ds={}
    for i,f in fs:
        try: ds[f["ticker"]]=v.inventar(i) if D else v.descargar(f["ticker"],mercado=mk)
        except Exception as e: print("FALLO",f["ticker"],e)
    P=lambda k: pd.DataFrame({t:d[k] for t,d in ds.items()}).sort_index()
    C,O,L,V=(P(k) for k in("Close","Open","Low","Volume")); C=C.ffill(limit=5); m2=C.rolling(200,min_periods=190).mean(); ok=C.shift(260).notna()&(C>m2)
    pm=C.shift().rolling(250,min_periods=225).max(); mx=C>pm; vol=V/V.shift().rolling(50,min_periods=40).mean()-1
    # sesiones desde el ultimo maximo anual anterior a hoy
    idx=pd.DataFrame(np.repeat(np.arange(len(C))[:,None],C.shape[1],1),C.index,C.columns); ult=idx.where(mx).ffill().shift(); pausa=(idx-ult-1)
    lej=C/pm-1; buena=mx&(pausa>=25)&(lej<=.05)
    # resistencia: maximo de 60 sesiones previas que llevaba >=25 sin superarse, a mas de 3% del maximo anual
    p60=C.shift().rolling(60,min_periods=55).max(); m60=C>p60; u6=idx.where(m60).ffill().shift(); res=m60&((idx-u6-1)>=25)&(C<pm*.97)&(C/p60<=1.05)
    niv=pm.where(buena).ffill(limit=25); tarde=(idx-idx.where(buena).ffill()).between(5,25) if False else ((idx-idx.where(buena).ffill())>=5)&((idx-idx.where(buena).ffill())<=25)&(C>niv*1.05)
    M=[ok,ok&buena,ok&buena&(vol>=.4),ok&mx&(pausa<25),ok&mx&(C>m2*1.25),ok&res,ok&tarde]; E=O.shift(-1)
    for h in(63,126):
        fu=(C.shift(-h)/E-1); ex=fu.sub(fu.where(ok).mean(axis=1),axis=0); mi=L.iloc[::-1].rolling(h,min_periods=h).min().iloc[::-1].shift(-1)/E-1
        for n,q in zip(N,M):
            for p,(a,b) in enumerate((("2008","2017"),("2018","2027"))):
                for z,x in enumerate((fu,ex,mi)):
                    w=x.where(q&fu.notna()&mi.notna()).loc[a:b]; R[n,p,h][z].append(w.stack().dropna())
    print(mk,C.shape,flush=True)
for h in(63,126):
    print("H",h)
    for n in N:
        t=[]
        for p in(0,1):
            f,e,m=(pd.concat(z) for z in R[n,p,h]); g=e.groupby(e.index.get_level_values(0).to_period("M")).mean(); s=g.mean()/g.std()*len(g)**.5/(h/21)**.5 if len(g)>3 else 0
            t.append(f"n {len(f):6d} ret {100*f.mean():+5.1f} exceso {100*e.mean():+5.2f} (t {s:+.1f}) gana {100*(f>0).mean():3.0f}% caida {100*m.mean():5.1f} >15%: {100*(m<-.15).mean():3.0f}%")
        print("Q",f"{n:48s}"," || ".join(t))
