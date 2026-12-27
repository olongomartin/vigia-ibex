import json,urllib.request as u,time
O="https://olongomartin.github.io"
def g(url):
    try:
        t=time.time();r=u.urlopen(u.Request(url,headers={"Origin":O,"User-Agent":"Mozilla/5.0"}),timeout=20);b=r.read();return r.headers.get("Access-Control-Allow-Origin"),r.headers.get("Cache-Control"),len(b),round(time.time()-t,2),json.loads(b)
    except Exception as e:return ("ERR",str(e),0,0,{})
C="BTC ETH SOL XRP ADA BNB DOGE DOT LINK AVAX LTC BCH TRX XLM ATOM UNI AAVE XMR".split()
for q in("USD","EUR"):
    a=g("https://api.kraken.com/0/public/Ticker?pair="+",".join(("XBT" if c=="BTC" else "XDG" if c=="DOGE" else c)+q for c in C));print("KR",q,a[:4],a[4].get("error"),list(a[4].get("result",{})))
    mal=[]
    for c in C:
        k=("XBT" if c=="BTC" else "XDG" if c=="DOGE" else c)+q;x=g("https://api.kraken.com/0/public/Ticker?pair="+k)[4]
        if x.get("error"):mal.append(c)
        elif c in("BTC","DOGE","LINK","BNB"):print(k,json.dumps(x["result"])[:330])
        time.sleep(.4)
    print("KR faltan",q,mal)
    m2=[]
    for c in C:
        x=g(f"https://api.exchange.coinbase.com/products/{c}-{q}/stats")
        if x[0]!="*":m2.append((c,x[0],x[1]))
        time.sleep(.15)
    print("CB faltan",q,m2)
x=g("https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=15");print("OHLC",x[:4],list(x[4].get("result",{}).items())[0][1][-2:] if x[4].get("result") else x)
x=g("https://api.exchange.coinbase.com/products/BTC-USD/stats");print("CB",x)
