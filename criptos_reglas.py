import yfinance as yf, pandas as pd, numpy as np, time
MON="USD"  # EUR o USD
T="BTC ETH SOL XRP ADA BNB DOGE LINK TRX XLM LTC BCH AVAX HBAR DOT".split()
C={}
for t in T:
    for k in range(3):
        try:
            c=yf.Ticker(t+"-"+MON).history(period="max")["Close"]; c.index=pd.DatetimeIndex(c.index).tz_localize(None).normalize(); C[t]=c[~c.index.duplicated()][:-1]; break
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

print("\n== Regla 55/20 con BTC: sensibilidad al coste por cambio y a los parametros")
def f(c0,s,cols=T):
    x,_=est(s,cols,c0); return " | ".join(f"{a}: {met(x[i:j])[0]:6.1f} {met(x[i:j])[1]:6.1f} {met(x[i:j])[2]:5.2f}" for a,(i,j) in TR.items())
B=lambda n,k:(don(n,k)&hay).mul(btc,axis=0).astype(bool)
for c0 in (0,.003,.006,.0095,.015): print("coste",c0,f(c0,B(55,20)))
for n,k in ((20,10),(30,15),(40,20),(55,20),(55,30),(70,30),(90,40),(100,50)): print("param",n,k,"coste .6%",f(.006,B(n,k)))
print("mantener .6",f(.006,hay))
print("sin BNB ni SOL ni DOGE",f(.006,B(55,20),[t for t in T if t not in("BNB","SOL","DOGE")])); print("mantener esas",f(.006,hay,[t for t in T if t not in("BNB","SOL","DOGE")]))
print("\n== Operaciones sueltas 55/20 con BTC, coste .6% por lado")
q=B(55,20)
for a,(i,j) in TR.items():
    R=[];M=[]
    for t in T:
        s=q[t].astype(int); en=s.index[(s.diff()==1)]
        for d in en:
            if not (pd.Timestamp(i)<=d<=pd.Timestamp(j)): continue
            sa=s[d:]; sa=sa.index[sa==0]; z=sa[0] if len(sa) else s.index[-1]
            x=P[t][d:z]; R.append(x.iloc[-1]/x.iloc[0]*(1-.012)-1); M.append((z-d).days)
    R=pd.Series(R); print(a,"n",len(R),"aciertan",round((R>0).mean()*100),"% media",round(R.mean()*100,1),"mediana",round(R.median()*100,1),"gana",round(R[R>0].mean()*100,1),"pierde",round(R[R<=0].mean()*100,1),"peor",round(R.min()*100,1),"dias medios",np.mean(M).round(),"quitando las 5 mejores",round(R.sort_values()[:-5].mean()*100,1))
for y in range(2018,2027):
    x,_=est(q,T,.006); h,_=est(hay,T,.006); i=str(y); print(y,"regla",round(met(x[i:i])[0] if len(x[i:i])>360 else ((1+x[i:i]).prod()-1)*100,1),"mantener",round(((1+h[i:i]).prod()-1)*100,1),"dentro",round(100*q[i:i].sum().sum()/hay[i:i].sum().sum()),"%")
