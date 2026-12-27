"""Sentimiento de cada mercado (con los precios) y últimos datos macro oficiales. Las previsiones están en macro.json."""
import csv, io, json, urllib.request
import numpy as np, pandas as pd

MESES = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


def sentimiento(ds, indice, todo=False):
    """0 a 100: media de cinco medidas. Fórmula fijada antes de probarla. Describe el momento, no lo que viene."""
    P = lambda f: pd.DataFrame({t: f(d) for t, d in ds.items()}).sort_index().ffill(limit=5)
    c = P(lambda d: d.Close)
    amp = lambda n: 100 * (lambda m: (c > m).where(m.notna() & c.notna()).mean(axis=1))(c.rolling(n, min_periods=n - 5).mean())
    i = indice.Close
    m200, r = i.rolling(200).mean(), i.pct_change()
    vol = r.rolling(20).std()
    esc = lambda x: (50 + 5 * x).clip(0, 100)       # de -10 % a +10 % pasa a 0-100
    x = pd.DataFrame(dict(amp200=amp(200), amp50=amp(50), dist=100 * (i / m200 - 1), mom=100 * (i / i.shift(63) - 1),
                          vol=100 * vol.rolling(250, min_periods=200).rank(pct=True))).ffill(limit=5).dropna()
    n = (x.amp200 + x.amp50 + esc(x.dist) + esc(x.mom) + 100 - x.vol) / 5
    if todo:
        return n
    u, antes = x.iloc[-1], n.iloc[-22]
    return dict(n=round(float(n.iloc[-1])), antes=round(float(antes)), **{k: round(float(v), 1) for k, v in u.items()})


def leer(u, datos=None):
    r = urllib.request.Request(u, data=datos, headers={"User-Agent": "Mozilla/5.0 (vigia-ibex; uso personal)", "Content-Type": "application/json"})
    return urllib.request.urlopen(r, timeout=40).read().decode("utf-8", "replace")


def eurostat(ds, q):
    j = json.loads(leer(f"https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{ds}?geo=ES&geo=DE&{q}&lastTimePeriod=4&format=JSON"))
    geo, tie = (j["dimension"][k]["category"]["index"] for k in ("geo", "time"))
    out = {}
    for g, a in geo.items():
        for t, b in sorted(tie.items()):
            v = j["value"].get(str(a * len(tie) + b))
            if v is not None:
                out[g.lower()] = [v, t]
    return out


def ons(ruta, trimestre=False):
    ult = None
    for f in csv.reader(io.StringIO(leer("https://www.ons.gov.uk/generator?format=csv&uri=" + ruta))):
        p = f[0].split()
        if len(f) == 2 and len(p) == 2 and p[0].isdigit() and (p[1][0] == "Q" if trimestre else p[1] in MESES):
            ult = [float(f[1]), f"{p[0]}-{p[1]}" if trimestre else f"{p[0]}-{MESES[p[1]]:02d}"]
    return ult


def bls():
    j = json.loads(leer("https://api.bls.gov/publicAPI/v2/timeseries/data/CUUR0000SA0"))
    d = {f"{x['year']}-{x['period'][1:]}": float(x["value"]) for x in j["Results"]["series"][0]["data"] if x["period"] != "M13" and x["value"] != "-"}
    t = max(d)
    return [round(100 * (d[t] / d[f"{int(t[:4]) - 1}{t[4:]}"] - 1), 1), t]


def fed():
    x = json.loads(leer("https://markets.newyorkfed.org/api/rates/unsecured/effr/last/1.json"))["refRates"][0]
    return [x["targetRateTo"], x["effectiveDate"], x["targetRateFrom"]]


def bce():
    f = list(csv.DictReader(io.StringIO(leer("https://data-api.ecb.europa.eu/service/data/FM/B.U2.EUR.4F.KR.DFR.LEV?lastNObservations=1&format=csvdata"))))[-1]
    return [float(f["OBS_VALUE"]), f["TIME_PERIOD"]]


def boe():
    f = [x for x in csv.reader(io.StringIO(leer("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01/Sep/2025&Dateto=now&SeriesCodes=IUDBEDR&CSVF=TN&UsingCodes=Y"))) if len(x) == 2][-1]
    return [float(f[1]), str(pd.Timestamp(f[0]).date())]


def ultimos():
    """Lo que no responda se queda sin dato: la app lo dice y sigue."""
    r = {m: {} for m in ("es", "us", "de", "uk")}
    def pon(nombre, f):
        try:
            return f()
        except Exception as e:
            print(f"::warning::Macro {nombre}: {type(e).__name__}")
            return None
    for k, f in (("ipc", lambda: eurostat("prc_hicp_minr", "coicop18=TOTAL&unit=RCH_A")), ("pib", lambda: eurostat("namq_10_gdp", "na_item=B1GQ&unit=CLV_PCH_SM&s_adj=SCA"))):
        for m, v in (pon("Eurostat " + k, f) or {}).items():
            r[m][k] = v
    t = pon("BCE", bce)
    for m, k, v in (("es", "tipo", t), ("de", "tipo", t), ("uk", "tipo", pon("BoE", boe)), ("us", "tipo", pon("Fed", fed)), ("us", "ipc", pon("BLS", bls)),
                    ("uk", "ipc", pon("ONS ipc", lambda: ons("/economy/inflationandpriceindices/timeseries/d7g7/mm23"))),
                    ("uk", "pib", pon("ONS pib", lambda: ons("/economy/grossdomesticproductgdp/timeseries/ihyr/pn2", True)))):
        if v:
            r[m][k] = v
    return r
