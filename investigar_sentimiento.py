"""¿Anticipó algo el sentimiento? Rentabilidad del índice después, según el tramo. Fórmula en macro.py, fijada antes."""
import csv, sys, numpy as np, pandas as pd, vigia as v, macro
D = "--demo" in sys.argv; F, I = {}, {}
for i, f in enumerate(csv.DictReader(open("valores.csv", encoding="utf-8"))):
    if f["sector"]: F.setdefault(f["mercado"], []).append((i, f))
    elif f["ticker"][0] == "^": I[f["mercado"]] = (i, f["ticker"])
if not D: print("ULTIMOS", macro.ultimos())
for m, fs in F.items():
    ds = {f["ticker"]: (v.inventar(i) if D else v.descargar(f["ticker"], mercado=m)) for i, f in fs}; ix = v.inventar(I[m][0]) if D else v.descargar(I[m][1], mercado=m)
    print("\n###", m, macro.sentimiento(ds, ix)); n = macro.sentimiento(ds, ix, True); c = ix.Close
    for h in (21, 63, 126):
        fut = 100 * (c.shift(-h) / c - 1).reindex(n.index); peor = 100 * (c.iloc[::-1].rolling(h).min().iloc[::-1].shift(-1) / c - 1).reindex(n.index)
        for a, b in (("2008", "2015"), ("2016", "2023"), ("2024", "2027"), ("2008", "2027")):
            x, y, z = n[a:b], fut[a:b], peor[a:b]; print(h, a, b, " | ".join(f"{k} {100*q.mean():3.0f}% días {y[q].mean():+5.1f}% peor {z[q].mean():5.1f}%" for k, q in (("bajista", x <= 40), ("neutral", (x > 40) & (x < 60)), ("alcista", x >= 60))))
