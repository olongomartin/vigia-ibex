import csv, time, yfinance as yf
def ok(i):
    if len(i)!=12 or not i[:2].isalpha() or not i.isalnum(): return False
    d="".join(str(int(c,36)) for c in i); s=0
    for k,c in enumerate(reversed(d)):
        n=int(c)*(2 if k%2 else 1); s+=n//10+n%10
    return s%10==0
v=[x for x in csv.DictReader(open("valores.csv",encoding="utf-8-sig")) if x["sector"]]
for x in v:
    t=x["ticker"]; i=""; q=[]
    for k in range(3):
        try: i=yf.Ticker(t).isin or ""; break
        except Exception as e: i="ERR"+type(e).__name__; time.sleep(2)
    if ok(i):
        for k in range(3):
            try: q=[(z["symbol"],z.get("longname") or z.get("shortname")) for z in yf.Search(i,max_results=10).quotes]; break
            except Exception: time.sleep(2)
    print("ISIN",t,"|",x["nombre"],"|",i,"|",ok(i),"|",any(a==t for a,_ in q),"|",q[:4],flush=True)
