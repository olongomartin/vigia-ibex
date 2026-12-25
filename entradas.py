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
        for h in(21,63,126):
            d=ex[h].where(q>.8).mean(axis=1)-ex[h].where(q<=.2).mean(axis=1); a=ex[h].where(q>.8).mean(axis=1)
            RES[(k,mk,h)]=(d,a)
    MK[mk]=dict(C=CF,O=O,H=Hi,L=Lo,A=A,ok=ok,ex=ex,fut=fut,RK=RK,m200=m(200),m50=m(50))
    print(mk,C.shape,str(C.index[0].date()),flush=True)
mks=list(MK); K=list(next(iter(MK.values()))["RK"])
print("\n== RASGOS: quintil alto menos bajo, puntos de exceso (t). Horizontes 21/63/126"); SEL=[]
for k in K:
    f=[];dec={}
    for h in(21,63,126):
        z=pd.concat([RES[(k,q,h)][0] for q in mks],axis=1).mean(axis=1); a,b=tt(z.loc[P1[0]:P1[1]],h),tt(z.loc[P2[0]:P2[1]],h); dec[h]=(a,b); f.append(f"{a[0]:+5.1f}({a[1]:+4.1f}) {b[0]:+5.1f}({b[1]:+4.1f})")
    a,b=dec[63]; por=[tt(RES[(k,q,63)][0].loc[P2[0]:P2[1]],63)[0] for q in mks]; ig=sum(np.sign(x)==np.sign(a[0]) for x in por)
    if abs(a[1])>=2: SEL.append((k,np.sign(a[0])))
    print(f"{k:30s}"," | ".join(f),"| mercados 2018+",[round(x,1) for x in por],"PASA" if np.sign(a[0])==np.sign(b[0]) and abs(a[1])>=2 and abs(b[1])>=1.5 and ig>=3 else "")
print("ELEGIDOS EN BUSCA",SEL)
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
for q in mks: MK[q]["R"]=oper(MK[q],3,2)
def resumen(n,masks):
    f=[]
    for p in(P1,P2):
        d=pd.concat([(MK[q]["R"].where(masks[q]).mean(axis=1)-MK[q]["R"].mean(axis=1)) for q in mks],axis=1).mean(axis=1).loc[p[0]:p[1]]; a=np.concatenate([MK[q]["R"].where(masks[q]).loc[p[0]:p[1]].values.ravel() for q in mks]); a=a[~np.isnan(a)]
        x=tt(d,63); f.append(f"{100*np.mean(a>=1.99):4.0f}% llega a 2R, {100*np.mean(a<=-.99):3.0f}% stop, media {a.mean():+.2f}R, ventaja {x[0]/100:+.2f}R (t {x[1]:+.1f}), n {len(a)//1000}k")
    print(f"{n:44s}",f[0],"||",f[1]); return f
print("\n== OPERACIÓN TIPO: stop 3 ATR, objetivo 2R, 126 sesiones. 2008-17 || 2018+")
resumen("cualquier día",{q:MK[q]["ok"] for q in mks})
for k in K:
    for n,fn in(("alto",lambda z:z>.8),("bajo",lambda z:z<=.2)): resumen(f"{k} · {n}",{q:fn(MK[q]["RK"][k]) for q in mks})
print("\n== NOTA con lo elegido en busca (solo cuenta 2018+)")
for q in mks:
    Z=MK[q]; Z["S"]=sum((Z["RK"][k] if s>0 else 1-Z["RK"][k]) for k,s in SEL).rank(axis=1,pct=True) if SEL else Z["RK"]["momento 12-1"]; b=(Z["C"]>Z["m200"]).where(Z["ok"]); Z["br"]=b.mean(axis=1); Z["b50"]=(Z["C"]>Z["m50"]).where(Z["ok"]).mean(axis=1)
for a,b in((0,.2),(.2,.4),(.4,.6),(.6,.8),(.8,1.01),(.9,1.01)): resumen(f"nota {a}-{b}",{q:(MK[q]["S"]>a)&(MK[q]["S"]<=b) for q in mks})
rep=lambda q,s:pd.DataFrame(np.repeat(s.values[:,None],MK[q]["C"].shape[1],1),MK[q]["C"].index,MK[q]["C"].columns)
print("\n== MOMENTO DEL MERCADO (aquí 'media' en R es lo que importa, no la ventaja relativa)")
for n,fn in(("amplitud200 <30%",lambda Z:Z["br"]<.3),("30-50%",lambda Z:(Z["br"]>=.3)&(Z["br"]<.5)),("50-70%",lambda Z:(Z["br"]>=.5)&(Z["br"]<.7)),(">70%",lambda Z:Z["br"]>=.7),("amplitud50 <20% (pánico)",lambda Z:Z["b50"]<.2),("amplitud50 >80%",lambda Z:Z["b50"]>.8)): resumen(n,{q:rep(q,fn(MK[q]))&MK[q]["ok"] for q in mks})
print("\n== DENTRO DE NOTA ALTA (>.8): ¿qué momento?")
al={q:MK[q]["S"]>.8 for q in mks}; sub={"cae 5d (quintil)":lambda Z:Z["RK"]["cae 5 sesiones"]>.8,"sube 5d (quintil)":lambda Z:Z["RK"]["cae 5 sesiones"]<=.2,"RSI2 bajo":lambda Z:Z["RK"]["RSI2 bajo"]>.8,"en max anual":lambda Z:Z["C"]>=Z["C"].rolling(250,min_periods=225).max(),"a 5-15% del max":lambda Z:(lambda y:(y>=.85)&(y<=.95))(Z["C"]/Z["C"].rolling(250,min_periods=225).max()),"muy estirado (>30% s/200)":lambda Z:Z["C"]/Z["m200"]>1.3,"toca media 50":lambda Z:(lambda y:(y>=.98)&(y<=1.02))(Z["C"]/Z["m50"]),"mercado >50% sobre 200":lambda Z:rep(q,Z["br"]>.5),"mercado <50%":lambda Z:rep(q,Z["br"]<=.5)}
for n,fn in sub.items():
    ms={}
    for q in mks: ms[q]=al[q]&fn(MK[q])
    resumen(n,ms)
print("\n== STOP: ancho, sin objetivo, 126 sesiones, nota>.8 y cualquiera (2008+)")
for k in(1.5,2,3,4,5):
    R={q:oper(MK[q],k,None) for q in mks}; 
    for n,mm in(("todos",{q:MK[q]["ok"] for q in mks}),("nota>.8",al)):
        a=np.concatenate([R[q].where(mm[q]).values.ravel() for q in mks]); w=np.concatenate([(R[q]*k*MK[q]["A"]/MK[q]["O"].shift(-1)).where(mm[q]).values.ravel() for q in mks]); a=a[~np.isnan(a)]; w=w[~np.isnan(w)]
        print(f"{k} ATR {n:8s} salta {100*np.mean(a<=-.99):3.0f}%  media {a.mean():+.2f}R  {100*w.mean():+.2f}% por operación")
print("\n== ¿COMPRAR YA O ESPERAR UN RETROCESO? retorno a 126 sesiones desde hoy; espera hasta 21 sesiones con orden limitada; si no llega: (a) compra al final (b) se queda fuera")
for n,mm in(("todos",{q:MK[q]["ok"] for q in mks}),("nota>.8",al),("en max anual",{q:MK[q]["ok"]&(MK[q]["C"]>=MK[q]["C"].rolling(250,min_periods=225).max()) for q in mks})):
    for x in(.03,.05,.08):
        o=[]
        for q in mks:
            Z=MK[q];E=Z["O"].shift(-1);fi=Z["C"].shift(-126);li=Z["C"]*(1-x);mi=Z["L"].iloc[::-1].rolling(21,min_periods=10).min().iloc[::-1].shift(-1);t=mi<=li
            ya=fi/E-1;es=fi/np.minimum(li,E)-1;fa=fi/Z["O"].shift(-22)-1;M=mm[q]&fi.notna()&E.notna()&Z["O"].shift(-22).notna(); o.append(np.c_[ya.where(M).values.ravel(),t.where(M).values.astype(float).ravel(),es.where(t,fa).where(M).values.ravel(),es.where(t,0).where(M).values.ravel()])
        o=np.vstack(o);o=o[~np.isnan(o).any(axis=1)];print(f"{n:13s} -{x*100:.0f}%: llega {100*o[:,1].mean():3.0f}%  ya {100*o[:,0].mean():+.2f}%  espera(a) {100*o[:,2].mean():+.2f}%  espera(b) {100*o[:,3].mean():+.2f}%  las que no retrocedieron dieron {100*o[o[:,1]==0,0].mean():+.2f}%")
