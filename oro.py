import yfinance as yf, pandas as pd
def h(t):
    s=yf.Ticker(t).history(period="max",auto_adjust=True).Close.dropna()
    if len(s): s.index=s.index.tz_localize(None).normalize()
    return s
e=h("EURUSD=X");F={"oro":"GC=F","plata":"SI=F","platino":"PL=F","cobre":"HG=F"}
E={k:(h(v)/e).dropna() for k,v in F.items()}
def rev(t,s,ref=None):
    r=s.pct_change();par=(r==0).rolling(6).sum().max();x=[]
    # salto que se deshace en 10 sesiones
    for i in range(1,len(s)-1):
        if abs(r.iloc[i])>.08:
            v=s.iloc[i+1:i+11];
            if ((v/s.iloc[i-1]-1).abs()<abs(r.iloc[i])*.4).any(): x.append((str(s.index[i].date()),round(r.iloc[i]*100)))
    d=s/s.cummax()-1;o=""
    if ref is not None:
        q=(s/ref).dropna();m=q.rolling(121,center=True,min_periods=30).median();ds=(q/m-1).abs();dr=(ref/ref[s.index[0]:].cummax()-1)[s.index[0]:];o=f"malos>6%={int((ds>.06).sum())} ult={ds[ds>.06].index.max()} deriva={round(q.iloc[:60].median()/q.iloc[-60:].median(),2)} refpeor={round(dr.min()*100,1)}"
    print("T",t,s.index[0].date(),len(s),"rev",len(x),x[:3],x[-3:],"parado",par,"peor",round(d.min()*100,1),d.idxmin().date(),o,"ult",round(s.iloc[-1],2),flush=True)
for t in ["8PSG.DE","SGLD.MI","SGLD.AS","SGLD.L","PPFB.DE","SGLN.L","4GLD.DE","PHAU.MI","GC=F"]:
    try: rev(t,h(t),E["oro"] if t!="GC=F" else None)
    except Exception as x: print("T",t,x)
for t,k in [("PHAG.MI","plata"),("PHPT.MI","platino")]: rev(t,h(t),E[k])
for l in open("p.csv"): 
    t=l.split("|")[0]
    if t in("ticker",) : continue
    try: rev(t,h(t))
    except Exception as x: print("T",t,x)
