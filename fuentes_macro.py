import urllib.request, json
U = {"imf_pib": "https://www.imf.org/external/datamapper/api/v1/NGDP_RPCH/ESP/USA/DEU/GBR?periods=2025,2026,2027,2028", "imf_ipc": "https://www.imf.org/external/datamapper/api/v1/PCPIPCH/ESP/USA/DEU/GBR?periods=2025,2026,2027,2028", "imf_paro": "https://www.imf.org/external/datamapper/api/v1/LUR/ESP/USA/DEU/GBR?periods=2026,2027",
 "bce_dfr": "https://data-api.ecb.europa.eu/service/data/FM/B.U2.EUR.4F.KR.DFR.LEV?lastNObservations=400&format=csvdata", "bce_ipc": "https://data-api.ecb.europa.eu/service/data/ICP/M.ES+DE.N.000000.4.ANR?lastNObservations=8&format=csvdata",
 "euro_ipc": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_manr?geo=ES&geo=DE&coicop=CP00&lastTimePeriod=8&format=JSON", "euro_ipc2": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_minr?geo=ES&geo=DE&coicop18=TOTAL&unit=RCH_A&lastTimePeriod=8&format=JSON",
 "euro_pib": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/namq_10_gdp?geo=ES&geo=DE&na_item=B1GQ&unit=CLV_PCH_SM&s_adj=SCA&lastTimePeriod=4&format=JSON",
 "fed": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFEDTARU&cosd=2025-09-01", "us_ipc": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCSL&cosd=2025-01-01", "us_pib": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=GDPC1&cosd=2025-01-01",
 "boe": "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01/Sep/2025&Dateto=now&SeriesCodes=IUDBEDR&CSVF=TN&UsingCodes=Y", "ons_ipc": "https://www.ons.gov.uk/generator?format=csv&uri=/economy/inflationandpriceindices/timeseries/d7g7/mm23", "ons_pib": "https://www.ons.gov.uk/generator?format=csv&uri=/economy/grossdomesticproductgdp/timeseries/ihyr/pn2"}
for k, u in U.items():
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (vigia-ibex; uso personal)"}), timeout=40).read().decode("utf-8", "replace"); print("\n==", k, len(r)); print(r[:900] if k.startswith(("imf", "euro")) else r[:200] + " ... " + r[-700:])
    except Exception as e: print("\n== FALLO", k, type(e).__name__, e)
import yfinance as yf
for t in ("^VIX", "^V1XI", "V1X.DE", "^V2TX", "^VFTSE", "^TNX", "^IRX", "ES10Y", "BZ=F", "HG=F"):
    try: h = yf.Ticker(t).history(period="1mo").Close.dropna(); print(t, len(h), h.index[-1].date() if len(h) else "", h.iloc[-1] if len(h) else "")
    except Exception as e: print("FALLO", t, e)
