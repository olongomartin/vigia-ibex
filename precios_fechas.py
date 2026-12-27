import json,urllib.request,yfinance as yf
d=json.load(urllib.request.urlopen("https://olongomartin.github.io/vigia-ibex/datos.json"));v=json.load(urllib.request.urlopen("https://olongomartin.github.io/vigia-ibex/precios.json"))
F=["2025-12-27","2025-12-31","2026-06-27","2026-09-27","2026-11-27","2026-12-20","2026-12-27"]
todo={x["ticker"]:x for x in d["prods"]+d["criptos"]}
for t in("8PSG.DE","0P0001CLDK.F","0P00015OFP.F","BTC-EUR","ETH-EUR"):
    x=todo[t];f=x["f"];c=x["c"];r=[]
    for q in F:
        k=[i for i in range(len(f)) if f[i]<=q and c[i] is not None];r.append((f[k[-1]],c[k[-1]]) if k else ("antes de",f[0],c[0]))
    print("RES app",t,r,"cierre",x["cierre"],x["fecha"],"vivo",(v["p"].get(t) or [])[:2],flush=True)
    h=yf.Ticker(t).history(start="2025-12-15",auto_adjust=True).Close.dropna();h.index=[str(z.date()) for z in h.index]
    print("RES yahoo",t,[(h[h.index<=q].index[-1],round(float(h[h.index<=q].iloc[-1]),4)) for q in F])
x=todo["8PSG.DE"];print("RES oro mensual",[(x["f"][i],x["c"][i]) for i in range(0,len(x["f"]),5)])
