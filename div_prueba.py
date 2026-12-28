import yfinance as yf, json
for t in ["SAN.MC","TEF.MC","IBE.MC","ITX.MC","ANA.MC","AAPL","NVDA","AMZN","KO","ULVR.L","HSBA.L","SHEL.L","ALV.DE","SAP.DE","VUSA.AS","IWDA.AS","0P0001CLDK.F"]:
    try:
        k=yf.Ticker(t);d=k.history(period="5y",auto_adjust=True)
        v=d["Dividends"];v=v[v>0] if "Dividends" in d else []
        print("RES",t,"HIST",[(str(i.date()),round(float(x),4)) for i,x in v.items()][-6:])
        q=k.info
        print("RES",t,"INFO",{a:q.get(a) for a in ("currency","currentPrice","dividendRate","dividendYield","trailingAnnualDividendRate","trailingAnnualDividendYield","payoutRatio","exDividendDate","dividendDate","lastDividendValue","lastDividendDate","fiveYearAvgDividendYield")})
        try:print("RES",t,"CAL",{a:str(b) for a,b in (k.calendar or {}).items() if "ivid" in a})
        except Exception as e:print("RES",t,"CALERR",e)
    except Exception as e:print("RES",t,"ERR",e)
