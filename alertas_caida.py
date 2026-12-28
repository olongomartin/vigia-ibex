"""Avisos de caída: ¿cuántas veces saltarían y qué pasó después? Criterio FIJADO ANTES DE VER RESULTADOS:
vale el umbral más bajo que salte de media 12 veces al año o menos por mercado (juntando caída del día y caída desde máximos).
Caída del día: mínimo de la sesión frente al cierre anterior (la app mira durante el día). Desde máximos: cierre frente al máximo de 63 sesiones,
una vez por episodio; se rearma al recuperar la mitad. Lo de después se mide desde el cierre del día del aviso."""
import numpy as np, pandas as pd, yfinance as yf
T = {"IBEX": "^IBEX", "SP500": "^GSPC", "FTSE": "^FTSE", "DAX": "^GDAXI", "BTC": "BTC-USD"}
def episodios(dd, u):
    out, on = [], False
    for x in dd:
        if not on and x <= -u: out.append(True); on = True
        else:
            out.append(False)
            if on and x > -u / 2: on = False
    return pd.Series(out, dd.index)
for n, t in T.items():
    d = yf.Ticker(t).history(period="max", auto_adjust=False)[["High", "Low", "Close"]].dropna().loc["2007":]
    c = d.Close; prev = c.shift(); bajo = d[["Low", "Close"]].min(axis=1) / prev - 1; dd = c / c.rolling(63).max() - 1; ma = c.rolling(200).mean()
    años = (c.index[-1] - c.index[0]).days / 365.25; U = (5, 7, 10) if n == "BTC" else (1.5, 2, 2.5, 3); W = (15, 20, 30) if n == "BTC" else (5, 7, 10)
    fut = {h: c.shift(-h) / c - 1 for h in (5, 21, 63)}; mas = c[::-1].rolling(21).min()[::-1].shift(-1) / c - 1
    print(f"\n### {n} {c.index[0].date()} a {c.index[-1].date()} | cualquier día: " + " ".join(f"{h}s {100*f.mean():+.1f}%" for h, f in fut.items()) + f" | cierra más abajo en 21s: {100*(mas[mas.notna()]<0).mean():.0f}% , peor {100*mas.mean():.1f}%")
    def ver(q, s):
        for z, k in (("todos", s), ("sobre media 200", s & (c > ma)), ("bajo media 200", s & (c < ma))):
            print(f"{q:14s} {z:16s} n {int(k.sum()):4d} al año {k.sum()/años:5.1f} | " + " ".join(f"{h}s {100*f[k].mean():+5.1f}% (sube {100*(f[k].dropna()>0).mean():3.0f}%)" for h, f in fut.items()) + f" | más abajo {100*(mas[k].dropna()<0).mean():3.0f}% peor {100*mas[k].mean():5.1f}%")
    for u in U: ver(f"dia {u}%", bajo <= -u / 100)
    for w in W: ver(f"maximo {w}%", episodios(dd.fillna(0), w / 100))
    for u in U:
        print(f"JUNTOS día {u}: " + ", ".join(f"máx {w}: {((bajo<=-u/100)|episodios(dd.fillna(0),w/100)).sum()/años:.1f}/año (último año {((bajo<=-u/100)|episodios(dd.fillna(0),w/100)).iloc[-252:].sum()})" for w in W))
