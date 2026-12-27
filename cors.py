import json,urllib.request as u
C="XBT ETH SOL XRP ADA BNB XDG LINK TRX XLM LTC BCH AVAX HBAR DOT".split()
P=",".join(c+q for c in C for q in("USD","EUR"))
g=lambda x:json.loads(u.urlopen(u.Request("https://api.kraken.com/0/public/"+x,headers={"User-Agent":"Mozilla/5.0","Origin":"https://x.io"}),timeout=20).read())
r=g("Ticker?pair="+P);print("RES",r["error"],len(r.get("result",{})),{k:(v["c"][0],v["o"]) for k,v in r.get("result",{}).items()})
r=g("AssetPairs?pair="+P);print("PAR",r["error"],len(r.get("result",{})),{k:(v["altname"]) for k,v in r.get("result",{}).items()})
