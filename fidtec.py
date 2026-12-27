import yfinance as yf
for q in ("0P00015OFP.F","0P00015OFP"):
    try:
        t=yf.Ticker(q);h=t.history(period="max",auto_adjust=True).Close.dropna();i=t.info
        r=h.pct_change().abs()
        print("RES",q,i.get("longName"),i.get("currency"),i.get("annualReportExpenseRatio"),len(h),h.index[0].date(),{str(k.date()):round(v,3) for k,v in h.tail(4).items()},"saltos",int((r>.09).sum()),"max",round(r.max(),3),"huecos",int((h.index.to_series().diff().dt.days>7).sum()))
    except Exception as e: print("RES",q,repr(e)[:200])
try: print("RES busca",[(z.get("symbol"),z.get("longname")) for z in yf.Search("LU1213836080").quotes])
except Exception as e: print("RES",e)
