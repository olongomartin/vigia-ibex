"""¿La puntuación Hot (definida antes de mirar) anticipa rentabilidad a 63 sesiones frente a la media de la lista?"""
import csv, sys
import numpy as np, pandas as pd
import vigia as v
D = "--demo" in sys.argv; ds = {}
for i, f in enumerate(csv.DictReader(open("valores.csv", encoding="utf-8"))):
    if f["grupo"] == "Cripto": continue
    try: ds[f["ticker"]] = v.indicadores(v.inventar(i) if D else v.descargar(f["ticker"]))
    except Exception as e: print("fallo", f["ticker"], e)
p = puntos = v.puntuar(ds); n = sum(m.astype(int) for m in p.values())
panel = lambda k: pd.DataFrame({t: d[k] for t, d in ds.items()}).sort_index()
O, C = panel("Open"), panel("Close").ffill()
ok = panel("media").notna() & panel("fuerza").notna()
ent = panel("entrada").eq(True)
for h in (21, 63):
    fut = C.shift(-h) / O.shift(-1) - 1
    exc = fut.where(ok).sub(fut.where(ok).mean(axis=1), axis=0)
    for a, b in (("2008", "2015"), ("2016", "2023-12-23"), ("2023-12-24", "2027")):
        fechas = C.loc[a:b].index[::h]
        print(f"\n{h} sesiones | {a} a {b} | {len(fechas)} fechas | media lista {100*np.nanmean(fut.where(ok).loc[fechas].values):+.2f}%")
        for nom, m in [*[(f"{k} puntos", n == k) for k in range(6)], ("Hot >=4", n >= 4), ("en máximos", ent), (">=4 sin estar en máximos", (n >= 4) & ~ent)]:
            e = exc.where(m & ok).loc[fechas]; dd = e.mean(axis=1).dropna(); x = fut.where(m & ok).loc[fechas].values
            if len(dd) > 3: print(f"  {nom:26s} casos {int(e.notna().sum().sum()):5d}  media {100*np.nanmean(x):+6.2f}%  exceso {100*dd.mean():+6.2f}%  t {dd.mean()/dd.std()*len(dd)**.5:+5.2f}  suben {100*np.nanmean(np.where(np.isnan(x),np.nan,x>0)):3.0f}%")
