import yfinance as yf, time
F = """IE00B03HD191 IE00BYX5NX33 LU0996182563 IE00B42W3S00 IE0031786696 LU0996177134 IE00BYX5M476 IE0032126645 IE00BYX5MX67 IE0007987708 IE00B18GC888 FR0000989626 FR0000447823 FR0010609115 FR0010213355 LU0128494944 LU0080237943 LU0568620560 LU0261953490 LU0423950210 IE00B18GCB14 LU0389811885""".split()
E = "EUNL.DE VWCE.DE SXR8.DE VUAA.DE SXRV.DE IS3N.DE EXSA.DE LYP6.DE SXRT.DE IUSN.DE EXS1.DE LYXIB.MC XEON.DE EUNA.DE IBCI.DE EUNH.DE 4GLD.DE PPFB.DE SGLN.L SSLN.L VZLC.DE SXRS.DE OD7F.DE OD7C.DE OD7Z.DE CRUD.MI COPA.MI SLVR.DE IS0D.DE EXXY.DE".split()
def ver(t, extra=""):
    try:
        k = yf.Ticker(t); h = k.history(period="max", auto_adjust=True); m = k.history_metadata or {}
        try: i = k.info
        except Exception: i = {}
        c = h.Close.dropna(); print(f"{extra} {t} | {i.get('longName') or m.get('longName')} | {m.get('currency')} | {len(c)} {c.index[0].date()} {c.index[-1].date()} {c.iloc[-1]:.4f} | ter {i.get('netExpenseRatio')} {i.get('annualReportExpenseRatio')} | act {i.get('totalAssets')} | {i.get('quoteType')} | mayor salto {c.pct_change().abs().max():.2f} vol0 {(h.Volume == 0).mean():.2f}")
    except Exception as e: print(extra, t, "FALLO", type(e).__name__)
for isin in F:
    try: q = yf.Search(isin, max_results=6, news_count=0).quotes
    except Exception as e: print(isin, "busca", type(e).__name__); q = []
    if not q: print(isin, "SIN RESULTADO")
    for z in q[:4]: ver(z["symbol"], isin)
    time.sleep(.5)
for t in E: ver(t)
