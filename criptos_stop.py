"""Segunda vuelta: salida con stop movil. Reglas que usan quienes operan cripto, frente a la de la app. Coste 0,6% por cambio. Se elige con 2017-2021 y se confirma con 2022-2026."""
import yfinance as yf, pandas as pd, numpy as np, time, itertools, logging
logging.getLogger("yfinance").setLevel(logging.CRITICAL)
TR={"17-21":("2017-07","2021-12-31"),"22-26":("2022-01-01","2026-12-31")}
def met(x):
    x=x.fillna(0); q=(1+x).cumprod(); a=q.iloc[-1]**(365/len(x))-1; d=(q/np.maximum(q.cummax(),1)-1).min(); return a*100,d*100,x.mean()/x.std()*365**.5 if x.std()>0 else 0
for MON in ("USD","EUR"):
    T="BTC ETH SOL XRP ADA BNB DOGE LINK TRX XLM LTC BCH AVAX HBAR DOT".split()
    C={};HH={};LL={}
    for t in T:
        for k in range(3):
            try:
                z=yf.Ticker(t+"-"+MON).history(period="max"); z.index=pd.DatetimeIndex(z.index).tz_localize(None).normalize(); z=z[~z.index.duplicated()][:-1]; C[t]=z.Close;HH[t]=z.High;LL[t]=z.Low; break
            except Exception as e: print(t,e); time.sleep(4)
    P=pd.DataFrame(C).loc["2015":]; P=P.asfreq("D").ffill(limit=3)
    r=P.pct_change(fill_method=None); r=r.where(r.abs()<1.5)      # precios falsos sueltos

    H=pd.DataFrame(HH).reindex(P.index).ffill(limit=3); L=pd.DataFrame(LL).reindex(P.index).ffill(limit=3); pc=P.shift()
    H=H.clip(upper=P.combine(pc,np.fmax)*1.5); L=L.clip(lower=P.combine(pc,np.fmin)*.5)      # mechas imposibles de Yahoo
    tr=pd.DataFrame(np.fmax(np.fmax((H-L).values,(H-pc).abs().values),(L-pc).abs().values),P.index,P.columns)
    m200=P.rolling(200).mean(); hay=m200.notna(); reg=(P.BTC>m200.BTC).astype(float); U={}
    def est1(e,x):
        y=pd.DataFrame(np.nan,P.index,P.columns); y[e]=1; y[x]=0; return y.ffill().fillna(0)
    don=lambda n,k:est1(P>=P.rolling(n).max(),P<=P.rolling(k).min())*reg.values[:,None]*hay
    def cha(n,k,w=22,baja=False,cie=True):      # stop = cierre mas alto desde la entrada - k ATR; no baja nunca. Se sale tambien si Bitcoin pierde su media
        u=P.rolling(n).max().values;a=tr.rolling(w).mean().values;p=P.values;o=np.zeros_like(p);S=np.full_like(p,np.nan);R=reg.values;hy=hay.values
        for j in range(p.shape[1]):
            d=False;h=st=0
            for i in range(len(p)):
                if np.isnan(u[i,j]) or np.isnan(a[i,j]) or not hy[i,j]: d=False;continue
                if d:
                    h=max(h,p[i,j]);q=h-k*a[i,j];st=q if baja else max(st,q)
                    d=p[i,j]>st and R[i]>0
                if not d and p[i,j]>=u[i,j] and R[i]>0: d=True;h=p[i,j];st=h-k*a[i,j]
                o[i,j]=d;S[i,j]=st if d else np.nan
        return pd.DataFrame(o,P.index,P.columns),pd.DataFrame(S,P.index,P.columns)
    def cart(s,c0=.006,cols=T,w=None):
        w=(s if w is None else w)[cols].div(hay[cols].sum(axis=1).replace(0,np.nan),axis=0).fillna(0);w1=w.shift().fillna(0);return (w1*r[cols].fillna(0)).sum(axis=1)-c0*w1.diff().abs().sum(axis=1).fillna(0),w1
    def lin(x):
        y,w=x;return " | ".join(f"{a} {met(y[i:j])[0]:6.1f} {met(y[i:j])[1]:6.1f} {met(y[i:j])[2]:5.2f} cam {w[i:j].diff().abs().sum(axis=1).sum()/(len(w[i:j])/365):4.1f}" for a,(i,j) in TR.items())
    ap=don(55,20);print("RES2 ==",MON);print("RES2 mantener",lin(cart(hay.astype(float))));print("RES2 APP 55/20     ",lin(cart(ap)))
    for n in(40,55,70):
        for k in(2,2.5,3,3.5,4,5): print("RES2 stop",n,"x",k,lin(cart(cha(n,k)[0])))
    for w in(14,20,30): print("RES2 stop 55 x3 ATR",w,lin(cart(cha(55,3,w)[0])))
    c3,S3=cha(55,3);amb=((ap>0)&(c3>0)).astype(float)
    print("RES2 lo primero que salte (stop o min 20)",lin(cart(amb)))
    for c0 in(.003,.0095,.015): print("RES2 coste",c0,"APP",lin(cart(ap,c0)),"STOP",lin(cart(c3,c0)))
    for nm,co in(("BTC",["BTC"]),("BTC ETH",["BTC","ETH"]),("sin SOL BNB DOGE",[t for t in T if t not in("SOL","BNB","DOGE")]),("solo pequenas",[t for t in T if t not in("BTC","ETH")])): print("RES2",nm,"APP",lin(cart(ap,cols=co)),"STOP",lin(cart(c3,cols=co)))
    # tamano al entrar para que la distancia a la salida cueste lo mismo; tope: un hueco normal
    def tam(s,dist,ob):
        en=(s>0)&~(s.shift().fillna(0)>0);w=(ob/dist).clip(upper=1).where(en);return w.ffill().where(s>0,0).fillna(0)
    d3=((P-S3)/P).clip(lower=.01);d20=((P-P.rolling(20).min())/P).clip(lower=.01)
    print("RES2 distancia mediana al entrar stop",*[round(float(d3[t][(c3[t]>0)&~(c3[t].shift()>0)].median()*100)) for t in T],"| min20",*[round(float(d20[t][(ap[t]>0)&~(ap[t].shift()>0)].median()*100)) for t in T])
    for ob in(.10,.15): print("RES2 tamano riesgo",ob,"APP",lin(cart(0,w=tam(ap,d20,ob))),"STOP",lin(cart(0,w=tam(c3,d3,ob))))
    for nm,q in(("APP",ap),("STOP",c3)):
        for a,(i,j) in TR.items():
            R=[];M=[];G=[]
            for t in T:
                s=(q[t]>0).astype(int)
                for d in s.index[s.diff()==1]:
                    if not(pd.Timestamp(i)<=d<=pd.Timestamp(j)):continue
                    z=s[d:];z=z.index[z==0];z=z[0] if len(z) else s.index[-1];x=P[t][d:z];R.append(x.iloc[-1]/x.iloc[0]*(1-.012)-1);M.append((z-d).days);G.append(x.max()/x.iloc[0]-1)
            R=pd.Series(R);print("RES2 oper",nm,a,"n",len(R),"aciertan",round((R>0).mean()*100),"media",round(R.mean()*100,1),"mediana",round(R.median()*100,1),"gana",round(R[R>0].mean()*100,1),"pierde",round(R[R<=0].mean()*100,1),"peor",round(R.min()*100,1),"dias",round(np.mean(M)),"sin 5 mejores",round(R.sort_values()[:-5].mean()*100,1))
    print("RES2 por ano",*[f"{y}: {((1+cart(ap)[0][str(y)]).prod()-1)*100:.0f}/{((1+cart(c3)[0][str(y)]).prod()-1)*100:.0f}" for y in range(2018,2027)])
    for a,(i,j) in TR.items(): print("RES2 caida menor por moneda",a,[(t,round(met(cart(ap,cols=[t])[0][i:j])[1]),round(met(cart(c3,cols=[t])[0][i:j])[1]),round(met(cart(ap,cols=[t])[0][i:j])[0]),round(met(cart(c3,cols=[t])[0][i:j])[0])) for t in T if hay[t][i:j].sum()>400])
