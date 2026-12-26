import csv, yfinance as yf
v=[x for x in csv.DictReader(open("valores.csv",encoding="utf-8-sig")) if x["sector"]]
for x in v:
    try:
        s=yf.Ticker(x["ticker"]).history(period="3y",auto_adjust=False)["Stock Splits"]; s=s[s>0]
        if len(s): print("SPLIT",x["ticker"],x["nombre"],[(str(d.date()),round(float(k),4)) for d,k in s.items()],flush=True)
    except Exception as e: print("SPLIT",x["ticker"],"ERR",e)
import yfinance as yf
for i in ("US4385162056","NL0015002SN0","GB00BSZBP530"): print("NUEVO",i,[z["symbol"] for z in yf.Search(i).quotes])
