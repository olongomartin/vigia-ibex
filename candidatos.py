import yfinance as yf, time
IS="""IE0008248803 IE0007286036 IE0007201266 IE00BYX5MD61 IE00BYX5N771 IE00B5456744 IE00BYWYC907 IE00BDZS0987 IE0007472990 IE00BH65QP47 IE00B1G3DH73 LU0996179007 LU0389811885 LU0389812933 ES0152769032 ES0152741031 ES0165242001 ES0165265002 IE00B04GQQ17 IE00BYX5P602 IE00BYX5N334 IE00BD0NCL49 IE00BD0NCN62 LU0996177720 LU0996180864 IE0002639775 IE0032620787
IE00BFMXXD54 IE0003XJA0J9 IE00B44Z5B48 IE00B6R52259 DE0002635307 LU0908500753 IE00BM67HT60 IE00BM67HK77 IE00BM67HM91 IE00BM67HL84 IE00BM67HQ30 IE00B3WJKG14 IE00BMC38736 IE000YYE6WK5 IE000M7V94E1 IE00B1XNHC34 IE00B8GKDB10 IE00BK5BR626 NL0011683594 IE00B5M1WJ87 IE00BP3QZ601 IE00BP3QZ825 IE00B8FHGS14 IE00BP3QZB59 IE00B4L5YX21 IE00BZCQB185 IE00BJ5JPG56 IE00B4WXJJ64 IE00B3F81R35 IE00B14X4Q57 IE00BSKRJZ44 IE00B66F4759 IE00B1FZS350 NL0009690239 IE00BSPLC413 IE00BSPLC298 JE00B1VS3002 DE000A0S9GB0 IE00BYZK4552 IE00BGV5VN51 IE00BYZK4669""".split()
SUF=(".DE",".AS",".MI",".MC",".F",".PA")
def mira(t,isin=""):
    try:
        k=yf.Ticker(t); h=k.history(period="max",auto_adjust=True)["Close"].dropna(); i=k.info
        hu=h.index.to_series().diff().dt.days.tail(500).max(); s=h.pct_change().abs()
        print("OK",isin,t,"|",i.get("longName") or i.get("shortName"),"|",i.get("currency"),i.get("quoteType"),"|",h.index[0].date(),len(h),h.index[-1].date(),round(h.iloc[-1],3),"| hueco",hu,"salto",round(s.max()*100,1),str(s.idxmax().date()),"| ter",i.get("annualReportExpenseRatio"),i.get("netExpenseRatio"),"| vol",i.get("averageVolume"),flush=True)
    except Exception as e: print("ERR",isin,t,type(e).__name__,str(e)[:80],flush=True)
for s in IS:
    try: q=[z["symbol"] for z in yf.Search(s,max_results=10).quotes]
    except Exception as e: print("BUSCA",s,e); continue
    print("ISIN",s,q,flush=True)
    for t in [z for z in q if z.endswith(SUF)][:2]: mira(t,s)
for t in "EUNL.DE SXR8.DE VUAA.DE WEBN.DE SPYY.DE IUSQ.DE EXSA.DE XDWT.DE XDWH.DE XDW0.DE XDWF.DE XDWU.DE QDVE.DE VVSM.DE DFEN.DE NUKL.DE IQQH.DE VGWD.DE VGWE.DE TDIV.AS SPYW.DE IS3Q.DE IS3R.DE IQQ0.DE IS3S.DE EUNN.DE QDV5.DE ICGA.DE EUNH.DE EUN5.DE IBGS.AS IBCA.DE IS04.DE EUNW.DE IQQ6.DE TRET.AS ZPRV.DE ZPRX.DE PHPD.MI 4GLD.DE 2B76.DE XAIX.DE 2B78.DE".split(): mira(t)
for t in "BNB DOGE LINK AVAX DOT LTC TRX XLM BCH HBAR SUI20947 TON11419 UNI7083 AAVE NEAR".split(): mira(t+"-EUR")
for n in ["MyInvestor S&P500","MyInvestor Nasdaq","Fondo Naranja Ibex 35","Fondo Naranja S&P 500","iShares Emerging Markets Index D EUR","Vanguard Japan Stock Index Investor EUR","Vanguard Pacific ex-Japan EUR"]:
    try: print("NOMBRE",n,[(z["symbol"],z.get("longname") or z.get("shortname")) for z in yf.Search(n,max_results=8).quotes],flush=True)
    except Exception as e: print(n,e)
