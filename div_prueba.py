import yfinance as yf, time
t0=time.time()
for t in ["SAN.MC","TEF.MC","REP.MC","ITX.MC","TUB.MC","AAPL","NVDA","KO","GE","ULVR.L","HSBA.L","SHEL.L","BP.L","LLOY.L","NXT.L","ALV.DE","DTE.DE","SAP.DE","^IBEX","^GSPC","^FTSE","^GDAXI","BTC-EUR","BTC-USD","SOL-EUR"]:
    try:
        d=yf.Ticker(t).history(period="max",interval="1mo",auto_adjust=False)
        c=d["Close"].dropna();r=(c/c.shift()).dropna()
        a=d["Adj Close"].dropna()
        s=[(str(i.date()),round(float(x),2)) for i,x in r.items() if x>2 or x<.45]
        print("RES",t,len(d),d.Close.isna().sum(),str(c.index[0].date()),[round(float(x),4) for x in c.iloc[:3]],str(c.index[-1].date()),[round(float(x),3) for x in c.iloc[-3:]],"adj0",round(float(a.iloc[0]),5),"SALTOS",s[:6],"MAX",str(c.idxmax().date()),round(float(c.max()),2))
    except Exception as e:print("RES",t,"ERR",type(e).__name__,e)
print("RES seg",round(time.time()-t0))
