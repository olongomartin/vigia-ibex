import yfinance as yf, pandas as pd
a=yf.Ticker("8PSG.DE").history(period="max",auto_adjust=True).Close;b=yf.Ticker("PPFB.DE").history(period="max",auto_adjust=True).Close
g=yf.Ticker("GC=F").history(period="max").Close;e=yf.Ticker("EURUSD=X").history(period="max").Close
for s in(a,b,g,e): s.index=s.index.tz_localize(None).normalize()
print("INI",a.index[0],len(a));r=a.pct_change();j=r[r.abs()>.05];print("SALTOS",len(j));[print("J",i.date(),round(a.shift()[i],2),round(a[i],2),round(v*100,1)) for i,v in j.items()]
o=(g/e).dropna();q=(a/o).dropna();print("RATIO anual");[print("R",y,round(x.min(),5),round(x.median(),5),round(x.max(),5),len(x)) for y,x in q.groupby(q.index.year)]
q2=(a/b).dropna();print("8PSG/PPFB");[print("P",y,round(x.min(),3),round(x.median(),3),round(x.max(),3)) for y,x in q2.groupby(q2.index.year)]
print(a["2023-12-15":"2023-12-29"].round(2).to_dict());print(b["2023-12-15":"2023-12-29"].round(3).to_dict())
d=o/o.cummax()-1;print("ORO EUR peor",round(d["2009":].min()*100,1),d["2009":].idxmin())
