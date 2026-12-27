"""Reglas que usan quienes operan cripto, frente a la de la app. Coste 0,6% por cambio. Se elige con 2017-2021 y se confirma con 2022-2026."""
import yfinance as yf, pandas as pd, numpy as np, time, itertools, logging
logging.getLogger("yfinance").setLevel(logging.CRITICAL)
TR={"17-21":("2017-07","2021-12-31"),"22-26":("2022-01-01","2026-12-31")}
def met(x):
    x=x.fillna(0); q=(1+x).cumprod(); a=q.iloc[-1]**(365/len(x))-1; d=(q/np.maximum(q.cummax(),1)-1).min(); return a*100,d*100,x.mean()/x.std()*365**.5 if x.std()>0 else 0
for MON in ("USD","EUR"):
    T="BTC ETH SOL XRP ADA BNB DOGE LINK TRX XLM LTC BCH AVAX HBAR DOT".split()
    C={}
    for t in T:
        for k in range(3):
            try:
                c=yf.Ticker(t+"-"+MON).history(period="max")["Close"]; c.index=pd.DatetimeIndex(c.index).tz_localize(None).normalize(); C[t]=c[~c.index.duplicated()][:-1]; break
            except Exception as e: print(t,e); time.sleep(4)
    P=pd.DataFrame(C).loc["2015":]; P=P.asfreq("D").ffill(limit=3)
    r=P.pct_change(fill_method=None); r=r.where(r.abs()<1.5)      # precios falsos sueltos

    H=P*np.nan; L=P*np.nan
    m=lambda n:P.rolling(n).mean(); m200=m(200); hay=m200.notna(); b=P.BTC
    ban=pd.concat([b.rolling(140).mean(),b.ewm(span=147,adjust=False,min_periods=140).mean()],axis=1)
    reg={"BTC>200":b>m200.BTC,"BTC>banda 20 sem":b>ban.max(axis=1),"BTC>100":b>b.rolling(100).mean(),"BTC 50>200":b.rolling(50).mean()>m200.BTC,"sin filtro":b>0}
    def est1(e,x):
        y=pd.DataFrame(np.nan,P.index,P.columns); y[e]=1; y[x]=0; return y.ffill().fillna(0)
    don=lambda n,k:est1(P>=P.rolling(n).max(),P<=P.rolling(k).min())
    # Papel de Zarattini y otros: entra en maximos de n dias, stop movil en el centro del canal que nunca baja
    def cen(n):
        u=P.rolling(n).max().values; c=(P.rolling(n).max()+P.rolling(n).min()).values/2; p=P.values; o=np.zeros_like(p)
        for j in range(p.shape[1]):
            d=False; st=0
            for i in range(len(p)):
                if np.isnan(c[i,j]): continue
                if d:
                    st=max(st,c[i,j]); d=p[i,j]>st
                elif p[i,j]>=u[i,j]: d=True; st=c[i,j]
                o[i,j]=d
        return pd.DataFrame(o,P.index,P.columns)
    # Salida de tipo "chandelier": k veces el movimiento medio por debajo del maximo desde la entrada (ATR aproximado con cierres x1,6)
    atr=(P.diff().abs().rolling(22).mean()*1.6)
    def cha(n,k):
        u=P.rolling(n).max().values; a=atr.values; p=P.values; o=np.zeros_like(p)
        for j in range(p.shape[1]):
            d=False; h=0; st=0
            for i in range(len(p)):
                if np.isnan(u[i,j]) or np.isnan(a[i,j]): continue
                if d:
                    h=max(h,p[i,j]); st=max(st,h-k*a[i,j]); d=p[i,j]>st
                elif p[i,j]>=u[i,j]: d=True; h=p[i,j]; st=h-k*a[i,j]
                o[i,j]=d
        return pd.DataFrame(o,P.index,P.columns)
    LB=(5,10,20,30,60,90,150,250,360); CE={n:cen(n) for n in LB+(40,55,70)}
    ens=sum(CE[n] for n in LB)/len(LB); ens3=(don(20,10)+don(55,20)+don(100,50))/3
    vol=r.rolling(90).std()*365**.5
    G={
     "APP 55/20":don(55,20),"tortuga 20/10":don(20,10),"70/30":don(70,30),"40/20":don(40,20),"100/50":don(100,50),
     "centro 55":CE[55],"centro 40":CE[40],"centro 90":CE[90],"chandelier 55 x3":cha(55,3),"chandelier 20 x3":cha(20,3),"chandelier 55 x5":cha(55,5),
     "conjunto 9 plazos (papel)":ens,"conjunto 3 plazos":ens3,"mayoria de 3":(ens3>.5).astype(float),"mayoria de 9":(ens>=.5).astype(float),
     "media 50>200":((m(50)>m200)&(P>m200)).astype(float),"sobre su banda 20 sem":(P>pd.concat([m(140),P.ewm(span=147,adjust=False,min_periods=140).mean()]).groupby(level=0).max()).astype(float),
     "sube en 28 dias":(P>P.shift(28)).astype(float),"solo regimen":hay.astype(float)}
    n=hay.sum(axis=1).replace(0,np.nan)
    def cart(s,f,c0=.006,cols=T,vt=None,banda=0):
        w=(s*hay).mul(reg[f].astype(float),axis=0)[cols]
        if vt: w=w*(vt/vol[cols]).clip(upper=1).fillna(0).rolling(1).mean()
        w=w.div(hay[cols].sum(axis=1).replace(0,np.nan),axis=0).fillna(0)
        if banda:       # no toca el peso si cambia poco: ahorra comisiones
            v=w.values.copy(); 
            for i in range(1,len(v)):
                q=(np.abs(v[i]-v[i-1])<banda*np.maximum(v[i-1],1e-9))&(v[i]>0); v[i]=np.where(q,v[i-1],v[i])
            w=pd.DataFrame(v,w.index,w.columns)
        w1=w.shift().fillna(0); return (w1*r[cols].fillna(0)).sum(axis=1)-c0*w1.diff().abs().sum(axis=1).fillna(0),w1
    def lin(x):
        y,w=x; return " | ".join(f"{a} {met(y[i:j])[0]:6.1f} {met(y[i:j])[1]:6.1f} {met(y[i:j])[2]:5.2f} cam {w[i:j].diff().abs().sum(axis=1).sum()/(len(w[i:j])/365):4.1f}" for a,(i,j) in TR.items())
    print("RES ==",MON,P.index[-1].date(),"anual / peor caida / sharpe / cambios al ano")
    print("RES",f"{'MANTENER':28}{'':18}",lin(cart(hay.astype(float),"sin filtro")))
    for k in G:
        for f in reg:
            if f!="BTC>200" and k not in("APP 55/20","centro 55","conjunto 9 plazos (papel)","conjunto 3 plazos","mayoria de 3","solo regimen","chandelier 55 x3","tortuga 20/10"): continue
            print("RES",f"{k:28}{f:18}",lin(cart(G[k],f)))
    print("RES -- con tamano segun volatilidad (objetivo 40%, 60%)")
    for k in("APP 55/20","centro 55","conjunto 3 plazos","conjunto 9 plazos (papel)"):
        for vt in(.4,.6): print("RES",f"{k:28}BTC>200 vol {vt:<6}",lin(cart(G[k],"BTC>200",vt=vt,banda=.2)))
    print("RES -- solo BTC y ETH / sin SOL BNB DOGE")
    for k,f in itertools.product(("APP 55/20","centro 55","conjunto 3 plazos","mayoria de 3","conjunto 9 plazos (papel)","chandelier 55 x3"),("BTC>200","BTC>banda 20 sem")):
        print("RES",f"{k:28}{f:18}",lin(cart(G[k],f,cols=["BTC","ETH"])),"||",lin(cart(G[k],f,cols=[t for t in T if t not in("SOL","BNB","DOGE")])))
    print("RES -- cada ano, regla de la app y candidatas")
    for y in range(2018,2027): print("RES",y,*[f"{k[:12]}/{f[:9]} {((1+cart(G[k],f)[0][str(y)]).prod()-1)*100:6.1f} |" for k,f in(("APP 55/20","BTC>200"),("APP 55/20","BTC>banda 20 sem"),("centro 55","BTC>200"),("conjunto 3 plazos","BTC>200"),("conjunto 9 plazos (papel)","BTC>200"),("solo regimen","sin filtro"))])
