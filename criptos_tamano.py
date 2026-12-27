"""Tercera vuelta: tamano segun lo que se mueve la moneda, fijado al comprar. Reglas que usan quienes operan cripto, frente a la de la app. Coste 0,6% por cambio. Se elige con 2017-2021 y se confirma con 2022-2026."""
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
    ap=don(55,20);print("RES3 ==",MON);print("RES3 mantener",lin(cart(hay.astype(float))));print("RES3 APP 55/20     ",lin(cart(ap)))
    fijo=lambda s,w:w.where((s>0)&~(s.shift().fillna(0)>0)).ffill().where(s>0,0).fillna(0)
    d20=((P-P.rolling(20).min())/P).clip(lower=.01)
    todo=lambda w,c0=.006,co=T:lin(cart(0,c0,co,w=w))+" || "+" ".join(f"g/c {met(cart(0,c0,co,w=w)[0][i:j])[0]/-met(cart(0,c0,co,w=w)[0][i:j])[1]:.2f}" for i,j in TR.values())
    print("RES3 APP hueco igual ",todo(ap*1.0)); print("RES3 APP mitad de todo",todo(ap*.5))
    mv=r.abs()
    for v in(30,90,180):
        vo=r.rolling(v).std()*365**.5
        for ob in(.3,.4,.5,.6,.8): print("RES3 vol",v,"objetivo",ob,todo(fijo(ap,(ob/vo).clip(upper=1))),"peso medio",round(float(fijo(ap,(ob/vo).clip(upper=1)).where(ap>0).stack().mean()),2))
    for q in(.015,.02,.025): print("RES3 movimiento medio 90 dias, objetivo",q,todo(fijo(ap,(q/mv.rolling(90).mean()).clip(upper=1))))
    w4=fijo(ap,(.4/(r.rolling(90).std()*365**.5)).clip(upper=1))
    for c0 in(.003,.0095,.015): print("RES3 coste",c0,"igual",todo(ap*1.0,c0),"VOL",todo(w4,c0))
    for nm,co in(("BTC ETH",["BTC","ETH"]),("sin SOL BNB DOGE",[t for t in T if t not in("SOL","BNB","DOGE")]),("solo pequenas",[t for t in T if t not in("BTC","ETH")])): print("RES3",nm,"igual",todo(ap*1.0,co=co),"VOL",todo(w4,co=co))
    print("RES3 por ano igual/vol",*[f"{y}: {((1+cart(ap)[0][str(y)]).prod()-1)*100:.0f}/{((1+cart(0,w=w4)[0][str(y)]).prod()-1)*100:.0f}" for y in range(2018,2027)])
    print("RES3 mueve 90d hoy",{t:(round(float(mv[t][-90:].mean()*100),2),round(float(r[t][-90:].std()*365**.5*100))) for t in T})
