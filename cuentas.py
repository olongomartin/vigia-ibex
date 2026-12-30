"""Cuentas, dividendos, resultados y precio objetivo de una empresa a partir de lo que da Yahoo. Lo usan vigia.py y feed_instrumentos.py."""
import time

import numpy as np
import pandas as pd

DIVID = {}


def apunta_div(ticker, df, k=1):
    """Dividendos brutos por acción, ya corregidos por splits. k=100 en Londres, que los da en peniques."""
    if "Dividends" not in df:
        return
    s = df["Dividends"].dropna()
    s = s[s > 0] / k
    s.index = pd.DatetimeIndex(s.index).tz_localize(None).normalize()
    if k == 100 and len(s) > 3:     # a veces Yahoo mezcla un pago en libras entre los que van en peniques
        s = s.where(s > s.median() / 50, s * 100)
    DIVID[ticker] = (s, pd.Timestamp(df.index[0]).tz_localize(None))


def dividendos(ticker, precio, hoy):
    """r: % de lo pagado en 12 meses sobre el precio; t: ese importe; u: últimos pagos; a: suma por año. None = sin dato."""
    if ticker not in DIVID or not precio:
        return None
    s, desde = DIVID[ticker]
    s = s[s.index <= hoy]
    v = s[s.index > hoy - pd.DateOffset(years=1)]
    # El mismo pago anual adelantado unos días no cuenta dos veces
    v = v[[not ((v.index - i).days >= 350).any() for i in v.index]] if len(v) else v
    n = lambda x: float(f"{x:.4g}")
    if len(v) and v.sum() > precio * .4:
        return None
    anios = [y for y in range(hoy.year - 5, hoy.year + 1) if y > desde.year]
    return dict(r=round(float(v.sum()) / precio * 100, 2), t=n(v.sum()), u=[[str(i.date()), n(x)] for i, x in s.iloc[::-1].iloc[:6].items()],
                a=[[y, n(s[s.index.year == y].sum())] for y in anios] if len(s) and s.index[-1].year >= hoy.year - 5 else [])


def proximo_div(q, hoy):
    """Dividendo anunciado: [fecha desde la que ya no se cobra, importe o None, fecha de pago o None], y parte del beneficio que reparte."""
    n = lambda k: q.get(k) if isinstance(q.get(k), (int, float)) and np.isfinite(q.get(k)) and q.get(k) > 0 else None
    ex, imp, pag, pay = n("exDividendDate"), n("lastDividendValue"), n("dividendDate"), n("payoutRatio")
    dia = lambda x: str(pd.Timestamp(x, unit="s").date())
    sig = None
    if ex and dia(ex) > str(hoy.date()):
        if imp and q.get("lastDividendDate") != ex:
            imp = None
        p = (n("currentPrice") or 0) / (100 if q.get("currency") == "GBp" else 1)
        if imp and (not p or imp > p * .3):
            imp = None
        sig = [dia(ex), imp and round(imp, 4), dia(pag) if pag and pag >= ex else None]
    return dict(pdi=sig, pay=round(pay * 100) if pay else None)


def evaluar(q):
    """Cinco comprobaciones sencillas. None = Yahoo no da el dato o no aplica al sector."""
    n = lambda k: q.get(k) if isinstance(q.get(k), (int, float)) and np.isfinite(q.get(k)) else None
    roe, mar, cre, deu, pe = (n(k) for k in ("returnOnEquity", "profitMargins", "revenueGrowth", "debtToEquity", "forwardPE"))
    sector = q.get("sector")
    tope = 150 if sector in ("Utilities", "Real Estate") else 100
    ok = dict(roe=None if roe is None else roe >= .10, margen=None if mar is None else mar >= .05,
              crece=None if cre is None else cre > 0,
              deuda=None if deu is None or sector == "Financial Services" else deu < tope,
              precio=None if pe is None else 0 < pe <= 20)
    hay = [x for x in ok.values() if x is not None]
    r = sum(hay) / len(hay) if hay else 0
    nota = None if len(hay) < 4 else "buenos" if r >= .75 else "regulares" if r >= .5 else "flojos"
    pct = lambda x: None if x is None else round(x * 100, 1)
    trim = n("mostRecentQuarter")
    return dict(ok=ok, nota=nota, roe=pct(roe), margen=pct(mar), crece=pct(cre), deuda=None if deu is None else round(deu),
                pe=None if pe is None else round(pe, 1), div=n("dividendYield"),
                trim=str(pd.Timestamp(trim, unit="s").date()) if trim else None)


def fscore(a, b, c):
    """F-Score de Piotroski con las dos últimas cuentas anuales. Devuelve puntos, comprobaciones con dato y fecha."""
    def fila(df, *ks):
        k = next((k for k in ks if k in df.index), None)
        return df.loc[k].astype(float) if k else pd.Series(np.nan, index=df.columns)
    x = pd.DataFrame(dict(ni=fila(a, "Net Income"), rev=fila(a, "Total Revenue"), gp=fila(a, "Gross Profit"), ta=fila(b, "Total Assets"),
                          ltd=fila(b, "Long Term Debt"), ca=fila(b, "Current Assets"), cl=fila(b, "Current Liabilities"),
                          sh=fila(b, "Ordinary Shares Number", "Share Issued"), cfo=fila(c, "Operating Cash Flow")))
    x = x[x.ta.notna() & x.ni.notna()].sort_index()
    if len(x) < 2 or (x.index[-1] - x.index[-2]).days > 400:
        return None
    p, n = x.iloc[-2], x.iloc[-1]
    q = lambda ok, *z: None if any(pd.isna(w) for w in z) else bool(ok)
    s = [q(n.ni > 0, n.ni), q(n.cfo > 0, n.cfo), q(n.ni / n.ta > p.ni / p.ta, n.ni, p.ni), q(n.cfo > n.ni, n.cfo, n.ni),
         q(n.ltd / n.ta <= p.ltd / p.ta, n.ltd, p.ltd), q(n.ca / n.cl > p.ca / p.cl, n.ca, n.cl, p.ca, p.cl), q(n.sh <= p.sh * 1.01, n.sh, p.sh),
         q(n.gp / n.rev > p.gp / p.rev, n.gp, n.rev, p.gp, p.rev), q(n.rev / n.ta > p.rev / p.ta, n.rev, p.rev)]
    hay = [z for z in s if z is not None]
    return dict(s=s, p=sum(hay), n=len(hay), f=str(x.index[-1].date())) if len(hay) >= 5 else None


def objetivo(q):
    """Precio objetivo de los analistas: [medio, mínimo, máximo, cuántos], en la moneda que enseña la app."""
    v = [q.get(k) for k in ("targetMeanPrice", "targetLowPrice", "targetHighPrice", "numberOfAnalystOpinions", "currentPrice")]
    if not all(isinstance(x, (int, float)) and np.isfinite(x) and x > 0 for x in v):
        return None
    m, a, b, n, p = v
    if q.get("currency") == "GBp":      # Londres va en peniques, aunque a veces Yahoo da el objetivo en libras
        p /= 100
        if m / p > 20:
            m, a, b = m / 100, a / 100, b / 100
    return [round(m, 3), round(a, 3), round(b, 3), int(n)] if .2 < m / p < 5 and a <= m <= b else None


def resultados(q):
    """Próxima presentación de resultados: [fecha, ¿es estimada?]. None si Yahoo no da una fecha futura."""
    ya = time.time() - 43200
    f = [q.get(k) for k in ("earningsTimestampStart", "earningsTimestamp", "earningsTimestampEnd")]
    f = [x for x in f if isinstance(x, (int, float)) and ya < x < ya + 200 * 86400]
    return [str(pd.Timestamp(min(f), unit="s").date()), bool(q.get("isEarningsDateEstimate"))] if f else None
