import yfinance as yf, pandas as pd, numpy as np, time
T="BTC ETH SOL XRP ADA BNB DOGE LINK TRX XLM LTC BCH AVAX HBAR DOT".split()
C={}
for t in T:
    for k in range(3):
        try:
            c=yf.Ticker(t+"-EUR").history(period="max")["Close"]; c.index=pd.DatetimeIndex(c.index).tz_localize(None).normalize(); C[t]=c[~c.index.duplicated()][:-1]; break
        except Exception as e: print(t,e); time.sleep(4)
P=pd.DataFrame(C).loc["2015":]; P=P.asfreq("D").ffill(limit=3)
r=P.pct_change(fill_method=None); r=r.where(r.abs()<1.5)      # precios falsos sueltos
m200=P.rolling(200).mean(); m50=P.rolling(50).mean(); btc=(P.BTC>m200.BTC)
hay=m200.notna()
def don(n,s):       # entra al superar el máximo de n días, sale al perder el mínimo de s
    e=P>=P.rolling(n).max(); x=P<=P.rolling(s).min(); y=pd.DataFrame(np.nan,P.index,P.columns); y[e]=1; y[x]=0; return y.ffill().fillna(0)>0
sig={
 "mantener":hay,
 "sobre su media 200":P>m200,
 "BTC sobre su media 200":hay.mul(btc,axis=0).astype(bool),
 "moneda y BTC sobre media 200":(P>m200).mul(btc,axis=0).astype(bool),
 "moneda y BTC, y media 50>200":((P>m200)&(m50>m200)).mul(btc,axis=0).astype(bool),
 "ruptura 20 dias, sale min 10":don(20,10)&hay,
 "ruptura 55 dias, sale min 20":don(55,20)&hay,
 "ruptura 20/10 con BTC sobre 200":(don(20,10)&hay).mul(btc,axis=0).astype(bool),
 "ruptura 55/20 con BTC sobre 200":(don(55,20)&hay).mul(btc,axis=0).astype(bool),
 "sube en 30 dias":(P>P.shift(30))&hay,
 "sube en 90 dias":(P>P.shift(90))&hay,
}
def met(x):
    x=x.fillna(0); q=(1+x).cumprod(); a=q.iloc[-1]**(365/len(x))-1; d=(q/np.maximum(q.cummax(),1)-1).min(); return a*100,d*100,x.mean()/x.std()*365**.5 if x.std()>0 else 0
TR={"2017-2021":("2017-07","2021-12-31"),"2022-2026":("2022-01-01","2026-12-31")}
print("\n== Cartera: un hueco igual por moneda existente, 0,3% por cambio. anual / peor caida / sharpe / % del tiempo dentro")
def est(s,cols=T,coste=.003):
    s=s[cols]; w=s.astype(float).div(hay[cols].sum(axis=1).replace(0,np.nan),axis=0).fillna(0); w1=w.shift().fillna(0)
    return (w1*r[cols].fillna(0)).sum(axis=1)-coste*w1.diff().abs().sum(axis=1).fillna(0), s
for n,s in sig.items():
    print(f"{n:34}",*[f"{a}: {met(x[i:j])[0]:7.1f} {met(x[i:j])[1]:6.1f} {met(x[i:j])[2]:5.2f} {100*(s[i:j]&hay[i:j]).sum().sum()/hay[i:j].sum().sum():4.0f}% |" for x,_ in [est(s)] for a,(i,j) in TR.items()])
print("\n== Solo BTC y ETH")
for n,s in sig.items():
    print(f"{n:34}",*[f"{a}: {met(x[i:j])[0]:7.1f} {met(x[i:j])[1]:6.1f} {met(x[i:j])[2]:5.2f} |" for x,_ in [est(s,["BTC","ETH"])] for a,(i,j) in TR.items()])
print("\n== Por moneda, 2022-2026: caida menor / anual mayor que mantener")
for n in list(sig)[1:]:
    z=[]
    for t in T:
        if hay[t].loc["2022":].sum()<400: continue
        a=met(est(sig[n],[t])[0]["2022":]); b=met(est(hay,[t])[0]["2022":]); z.append((a[1]>b[1],a[0]>b[0]))
    print(f"{n:34} caida menor {sum(x[0] for x in z)}/{len(z)}  anual mayor {sum(x[1] for x in z)}/{len(z)}")
# Que pasa despues de cada situacion (sucesos separados 30 dias por moneda). t agrupado por mes
f30=P.shift(-30)/P-1; f90=P.shift(-90)/P-1; mn=(P[::-1].rolling(90,min_periods=90).min()[::-1].shift(-1)/P-1)
pau=pd.DataFrame({t:P[t].rolling(55).max().shift() for t in T}); nm=(P>pau)
hm=P.rolling(55).max(); dias=pd.DataFrame({t:P[t].rolling(56).apply(lambda v:len(v)-1-np.argmax(v[:-1]),raw=True) for t in T})
d90=P/P.rolling(90).max()-1; gira=(P>P.shift(3))&(P.shift(3)<P.shift(10)); ba=lambda s:s.mul(btc,axis=0).astype(bool)
EV={"cualquier dia":hay,"dia, BTC sobre 200":hay.mul(btc,axis=0).astype(bool),"dia, BTC bajo 200":hay.mul(~btc,axis=0).astype(bool),
"moneda sobre 200":P>m200,"moneda bajo 200":(P<m200)&hay,"ambas sobre 200":ba(P>m200),
"ruptura 55d tras pausa>=20, ambas":ba(nm&(dias>=20)&(P>m200)),"ruptura 55d sin pausa, ambas":ba(nm&(dias<20)&(P>m200)),"ruptura tras pausa, BTC bajo 200":(nm&(dias>=20)).mul(~btc,axis=0).astype(bool)&hay,
"retroceso 15-40% que gira, ambas":ba((d90<-.15)&(d90>-.40)&gira&(P>m200)),"retroceso 15-40% que aun cae, ambas":ba((d90<-.15)&(d90>-.40)&~(P>P.shift(3))&(P>m200)),
"mas de 100% sobre su media":P>2*m200}
print("\n== Despues: n | media y mediana 30d | media y mediana 90d | % que cae >25% en 90d | exceso 30d sobre la media del mes (t por meses)")
for a,(i,j) in TR.items():
    print(a)
    base=f30.loc[i:j].where(hay.loc[i:j]); mesb=base.stack().dropna(); mesb=mesb.groupby(mesb.index.get_level_values(0).to_period("M")).mean()
    for n,s in EV.items():
        L=[]
        for t in T:
            ult=None
            for d in s.index[s[t].fillna(False)]:
                if not (pd.Timestamp(i)<=d<=pd.Timestamp(j)): continue
                if ult is None or (d-ult).days>=30: L.append((d,t)); ult=d
        if len(L)<15: print(f"  {n:38} n={len(L)}"); continue
        g=lambda F:pd.Series([F.at[d,t] for d,t in L],index=[d for d,_ in L]).dropna()
        a3,a9,mi=g(f30),g(f90),g(mn); ex=(a3-mesb.reindex(a3.index.to_period("M")).values); e=ex.groupby(ex.index.to_period("M")).mean(); tt=e.mean()/e.std()*len(e)**.5
        print(f"  {n:38} n={len(a3):4} | {a3.mean()*100:6.1f} {a3.median()*100:6.1f} | {a9.mean()*100:6.1f} {a9.median()*100:6.1f} | {(mi<-.25).mean()*100:4.0f}% | {e.mean()*100:5.1f} (t {tt:4.1f}, {len(e)} meses)")
print("\nHOY",{t:(round(P[t].iloc[-1]/m200[t].iloc[-1]*100-100,1),round(d90[t].iloc[-1]*100)) for t in T},"BTC sobre 200",bool(btc.iloc[-1]))
