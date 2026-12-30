import yfinance as yf, json, time
t0=time.time()
K="currency financialCurrency country city website fullTimeEmployees industry sector marketCap sharesOutstanding impliedSharesOutstanding currentPrice regularMarketPrice navPrice forwardPE forwardEps trailingEps dividendYield trailingAnnualDividendRate payoutRatio beta quoteType longName totalAssets netAssets netExpenseRatio annualReportExpenseRatio fundFamily category fundInceptionDate yield legalType firstTradeDateMilliseconds exchange fullExchangeName".split()
for t in "ITX.MC HSBA.L CPG.L IHG.L NVDA SAP.DE CSPX.AS IWDA.AS LYXIB.MC PPFB.DE 0P0001CLDK.F 0P0001MRGY.F BTC-EUR ^IBEX".split():
    y=yf.Ticker(t)
    try:
        q=y.info; print("INFO",t,json.dumps({k:q[k] for k in K if q.get(k) is not None},default=str))
    except Exception as e: print("INFO",t,type(e).__name__)
    try: print("ISIN",t,y.isin)
    except Exception as e: print("ISIN",t,type(e).__name__)
    if t[0] in "CILP0" and t not in("ITX.MC","CPG.L","IHG.L"):
        try:
            f=y.funds_data; print("TOP",t,f.top_holdings.reset_index().values.tolist()[:10]); print("SEC",t,f.sector_weightings, f.asset_classes)
        except Exception as e: print("TOP",t,type(e).__name__,str(e)[:100])
d=yf.download(["ITX.MC","HSBA.L","AAPL"],period="6y",interval="1d",actions=True,auto_adjust=False,group_by="ticker",progress=False)
for t in ["ITX.MC","HSBA.L","AAPL"]: s=d[t]["Dividends"].dropna(); print("DIV",t,s[s>0].tail(4).to_dict())
print(round(time.time()-t0),"s")
