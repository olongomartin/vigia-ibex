"""¿Qué distingue una buena entrada? CRITERIOS FIJADOS ANTES DE VER RESULTADOS.
Rasgos: quintil de cada rasgo dentro de su mercado y fecha. Se busca en 2008-2017 y se comprueba en 2018-2026.
Pasa si (quintil bueno - quintil malo) del exceso a 63 sesiones tiene el mismo signo en los dos periodos, |t|>=2 en busca y >=1,5 en comprobación, y signo igual en 3 de 4 mercados en comprobación.
Nota = media de rangos de los rasgos que pasan en la BUSCA (t>=2); se evalúa solo en la comprobación.
Operación tipo: compra en la apertura siguiente, stop a k ATR, objetivo 2R, máximo 126 sesiones."""
import csv, sys, warnings, numpy as np, pandas as pd, vigia as v
warnings.filterwarnings("ignore"); D="--demo" in sys.argv; F={}
for i,f in enumerate(csv.DictReader(open("valores.csv",encoding="utf-8"))):
    if f["sector"]: F.setdefault(f["mercado"],[]).append((i,f))
if D: F={k:x[:12] for k,x in F.items()}
P1,P2=("2008","2017"),("2018","2027"); H=63
def tt(s,h):
    s=s.dropna(); w=s.groupby(s.index.to_period("M")).mean()
    return (100*w.mean(), w.mean()/w.std()*len(w)**.5/max(1,h/21)**.5) if len(w)>12 else (np.nan,0)
RES={}; NT={}; MK={}
for mk,fs in F.items():
    ds={};sec={}
    for i,f in fs:
        try: ds[f["ticker"]]=v.indicadores(v.inventar(i) if D else v.descargar(f["ticker"],mercado=mk)); sec[f["ticker"]]=f["sector"]
        except Exception as e: print("FALLO",f["ticker"],e)
    P=lambda k: pd.DataFrame({t:d[k] for t,d in ds.items()}).sort_index()
    C,O,Hi,Lo,V=(P(k) for k in("Close","Open","High","Low","Volume")); ok=C.notna()&C.shift(260).notna(); CF=C.ffill(limit=5)
    pc=CF.shift(); TR=pd.DataFrame(np.maximum(np.maximum((Hi-Lo).values,(Hi-pc).abs().values),(Lo-pc).abs().values),C.index,C.columns); A=TR.ewm(alpha=1/14,min_periods=14).mean()
    r=CF.pct_change(); m=lambda n:CF.rolling(n,min_periods=int(n*.9)).mean(); s_=pd.Series(sec)
    mom=CF.shift(21)/CF.shift(252)-1; up=r.clip(lower=0).ewm(alpha=.5).mean(); dn=(-r.clip(upper=0)).ewm(alpha=.5).mean()
    secm=(CF/CF.shift(126)-1).T.groupby(s_).transform("mean").T
    X={"cerca del max. anual":CF/CF.rolling(250,min_periods=225).max(),"momento 12-1":mom,"fuerza 3 meses":CF/CF.shift(63)-1,"fuerza 6 meses":CF/CF.shift(126)-1,"poca oscilacion":-r.rolling(120).std(),
       "cae 5 sesiones":-(CF/CF.shift(5)-1),"cae 1 mes":-(CF/CF.shift(21)-1),"RSI2 bajo":-(100*up/(up+dn)),"sobre media 200":CF/m(200)-1,"sobre media 50":CF/m(50)-1,"pendiente media 200":m(200)/m(200).shift(21)-1,
       "sector fuerte":secm,"volumen alto 5d":V.rolling(5).mean()/V.rolling(60).mean(),"volumen en subidas":(np.sign(r)*V).rolling(60).sum()/V.rolling(60).sum(),"rango contraido":-(TR/CF).rolling(10).mean()/(TR/CF).rolling(60).mean(),"cae 3 anios":-(CF.shift(252)/CF.shift(756)-1)}
    X["suavidad (subida/oscilacion)"]=mom/(r.rolling(252).std()*252**.5)
    E=O.shift(-1); fut={h:(CF.shift(-h)/E-1).where(ok) for h in(21,63,126)}; ex={h:f.sub(f.mean(axis=1),axis=0) for h,f in fut.items()}
    RK={k:x.where(ok).rank(axis=1,pct=True) for k,x in X.items()}
    for k,q in RK.items():
        for h in():
            d=ex[h].where(q>.8).mean(axis=1)-ex[h].where(q<=.2).mean(axis=1); a=ex[h].where(q>.8).mean(axis=1)
            RES[(k,mk,h)]=(d,a)
    MK[mk]=dict(C=CF,O=O,H=Hi,L=Lo,A=A,ok=ok,ex=ex,fut=fut,RK=RK,m200=m(200),m50=m(50))
    print(mk,C.shape,str(C.index[0].date()),flush=True)
mks=list(MK); K=list(next(iter(MK.values()))["RK"])
def oper(Z,k,T,N=126,ini="2008",fin="2027"):
    """R final de cada entrada: 0 aún abierta -> valor a precio en N. Stop primero si coinciden."""
    E,A=Z["O"].shift(-1).values,Z["A"].values; s=E-k*A; t=E+T*k*A if T else np.full_like(E,np.inf); R=np.full(E.shape,np.nan); viva=np.isfinite(E)&np.isfinite(A)&Z["ok"].values
    O_,H_,L_,C_=(np.nan_to_num(Z[q].values,nan=np.nan) for q in "OHLC"); n=len(E); val=viva.copy()
    for h in range(1,N+1):
        o,hi,lo=(np.vstack([q[h:],np.full((h,E.shape[1]),np.nan)]) for q in(O_,H_,L_)); g=k*A
        x=viva&(lo<=s); R[x]=((np.minimum(o,s)-E)/g)[x]; viva&=~x
        x=viva&(hi>=t); R[x]=((np.maximum(o,t)-E)/g)[x]; viva&=~x
    c=np.vstack([C_[N:],np.full((N,E.shape[1]),np.nan)]); R[viva]=((c-E)/(k*A))[viva]
    return pd.DataFrame(R,Z["C"].index,Z["C"].columns).where(pd.DataFrame(val,Z["C"].index,Z["C"].columns))

def frac(M,f=None): 
    a=np.concatenate([M[q].loc["2008":].values.ravel() for q in mks]);return a[~np.isnan(a)]
print("\n== REJILLA stop x objetivo, 126 sesiones, 2008+ : % objetivo / % stop / resto / media R / % medio por operacion; y por periodos la media R; coste 0,4% aparte")
sob={q:(MK[q]["C"]>MK[q]["m200"])&MK[q]["ok"] for q in mks}
for k in(2,3,4,5,6):
    for T in(None,1,1.5,2,3):
        R={q:oper(MK[q],k,T) for q in mks}
        for n,M in(("todos",{q:MK[q]["ok"] for q in mks}),("sobre200",sob)):
            z=frac({q:R[q].where(M[q]) for q in mks});w=frac({q:(R[q]*k*MK[q]["A"]/MK[q]["O"].shift(-1)).where(M[q]) for q in mks});mm=[np.nanmean(np.concatenate([R[q].where(M[q]).loc[x:y].values.ravel() for q in mks])) for x,y in(P1,P2)]
            print("G",k,T,n,f"{100*np.mean(z>=(T or 1e9)-.01):.0f} {100*np.mean(z<=-.99):.0f} R {z.mean():+.2f} pct {100*w.mean():+.2f} per {mm[0]:+.2f} {mm[1]:+.2f}",flush=True)
print("\n== RIESGO: peor caida desde la compra y prob. de caer >15%, por estado")
def riesgo(n,M):
    f=[]
    for p in(P1,P2):
        for h in(63,126):
            a=[];r=[]
            for q in mks:
                Z=MK[q];E=Z["O"].shift(-1);mi=Z["L"].iloc[::-1].rolling(h,min_periods=h).min().iloc[::-1].shift(-1)/E-1;a.append(mi.where(M[q]).loc[p[0]:p[1]].values.ravel());r.append(Z["fut"][h].where(M[q]).loc[p[0]:p[1]].values.ravel())
            a=np.concatenate(a);r=np.concatenate(r);a=a[~np.isnan(a)];r=r[~np.isnan(r)];f.append(f"{h}s caida {100*a.mean():5.1f}% >15% {100*np.mean(a<-.15):3.0f}% ret {100*r.mean():+4.1f}% gana {100*np.mean(r>0):3.0f}% n{len(a)//1000}k")
    print("K",f"{n:30s}"," | ".join(f),flush=True)
ok={q:MK[q]["ok"] for q in mks}
riesgo("todos",ok);riesgo("sobre 200",sob);riesgo("bajo 200",{q:ok[q]&~sob[q] for q in mks})
for n,fn in(("dist >35%",lambda Z:Z["C"]/Z["m200"]>1.35),("dist 20-35",lambda Z:(Z["C"]/Z["m200"]>1.2)&(Z["C"]/Z["m200"]<=1.35)),("dist 0-10",lambda Z:(Z["C"]/Z["m200"]>1)&(Z["C"]/Z["m200"]<=1.1)),("oscil alta (quintil)",lambda Z:Z["RK"]["poca oscilacion"]<=.2),("oscil baja (quintil)",lambda Z:Z["RK"]["poca oscilacion"]>.8),("cae 1 mes y sobre 200",lambda Z:(Z["RK"]["cae 1 mes"]>.8)&(Z["C"]>Z["m200"]))): riesgo(n,{q:ok[q]&fn(MK[q]) for q in mks})
rep=lambda q,s:pd.DataFrame(np.repeat(s.values[:,None],MK[q]["C"].shape[1],1),MK[q]["C"].index,MK[q]["C"].columns)
for q in mks: MK[q]["br"]=(MK[q]["C"]>MK[q]["m200"]).where(ok[q]).mean(axis=1)
for n,fn in(("mercado <40% sobre 200",lambda Z:Z["br"]<.4),("mercado >60%",lambda Z:Z["br"]>.6)):
    riesgo(n,{q:ok[q]&rep(q,fn(MK[q])) for q in mks}); riesgo(n+" y sobre 200",{q:sob[q]&rep(q,fn(MK[q])) for q in mks})
riesgo("sobre 200, <35%, no volatil",{q:sob[q]&(MK[q]["C"]/MK[q]["m200"]<1.35)&(MK[q]["RK"]["poca oscilacion"]>.2) for q in mks})
