"""Estudio suelto: qué distancia de stop encaja con cada plazo. No toca la app ni publica nada: escribe tablas en el registro.
Compra en la apertura siguiente a cada fecha (una al mes por valor), y sale al saltar el stop o al cumplirse el plazo."""
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

import vigia

PLAZOS = {"corto 2 meses": 42, "corto 3 meses": 63, "medio 6 meses": 126, "medio 12 meses": 252, "largo 3 años": 756}
KS = [2, 3, 4, 5, 6, 8, 10, 12, 15, 20]


def salidas(o, h, l, c, atr, i, H, k, sube):
    """Precio de salida relativo al de compra, por entrada, y si saltó. i: día de la señal; se compra en la apertura de i+1."""
    w = i[:, None] + 1 + np.arange(H)[None, :]
    O, Lo, C, e = o[w], l[w], c[w], o[i + 1]
    ini = (e - k * atr[i])[:, None]
    if sube:        # solo sube, con los cierres y el movimiento diario conocidos el día anterior
        s = np.maximum.accumulate(np.maximum.accumulate(C, 1) - k * atr[w], 1)
        S = np.maximum(ini, np.concatenate([np.full((len(i), 1), -np.inf), s[:, :-1]], 1))
    else:
        S = np.repeat(ini, H, 1)
    t = Lo <= S
    salta, j, f = t.any(1), t.argmax(1), np.arange(len(i))
    p = np.where(salta, np.minimum(O[f, j], S[f, j]), C[:, -1])
    return p / e - 1, salta, C[:, -1] / e - 1


def valor(t, df):
    d = vigia.indicadores(df)
    a = [d[x].to_numpy(float) for x in ("Open", "High", "Low", "Close", "atr")]
    r = []
    for n, H in PLAZOS.items():
        i = np.arange(260, len(d) - H - 1, 21)
        i = i[np.isfinite(a[4][i]) & (a[4][i] > 0)] if len(i) else i
        if not len(i):
            continue
        b = dict(t=t, plazo=n, f=d.index[i], tend=d.h_tendencia.to_numpy()[i], vol=a[4][i] / a[3][i])
        for k in KS:
            for sube in (False, True):
                x, s, fin = salidas(*a, i, H, k, sube)
                r.append(pd.DataFrame(dict(b, k=k, sube=sube, r=x, salta=s, fin=fin)))
    return r


def tabla(x, tit):
    print(f"\n## {tit} ({x[(x.k == KS[0]) & ~x.sube].shape[0]} compras)")
    print("stop       tipo   salta%  mejor_aguantar%  media%  mediana%  peor5%  gana%   dist%")
    y = x[(x.k == KS[0]) & ~x.sube].fin
    print(f"sin stop   -          0                -  {100*y.mean():6.2f}    {100*y.median():6.2f}  {100*y[y <= y.quantile(.05)].mean():6.1f}  {100*(y > 0).mean():5.1f}")
    for sube in (False, True):
        for k in KS:
            z = x[(x.k == k) & (x.sube == sube)]
            s = z[z.salta]
            print(f"{k:>2} veces   {'sube' if sube else 'fijo'}  {100*z.salta.mean():6.1f}           {100*(s.fin > s.r).mean():6.1f}  {100*z.r.mean():6.2f}    {100*z.r.median():6.2f}  {100*z.r[z.r <= z.r.quantile(.05)].mean():6.1f}  {100*(z.r > 0).mean():5.1f}  {100*k*z.vol.mean():5.1f}")


def main():
    v = pd.read_csv("valores.csv")
    if "--demo" in sys.argv:
        ds = {t: vigia.inventar(i) for i, t in enumerate(v.ticker[:12])}
    else:
        def baja(z):
            try:
                return z[0], vigia.descargar(z[0], mercado=z[1])
            except Exception as e:
                print("sin datos:", z[0], e)
        with ThreadPoolExecutor(4) as p:
            ds = dict(filter(None, p.map(baja, zip(v.ticker, v.mercado))))
    mer = dict(zip(v.ticker, v.mercado))
    x = pd.concat([q for t, d in ds.items() for q in valor(t, d)], ignore_index=True)
    x["mer"] = x.t.map(mer)
    print(len(ds), "valores, compras desde", x.f.min().date(), "hasta", x.f.max().date())
    for n in PLAZOS:
        y = x[x.plazo == n]
        tabla(y, n)
        tabla(y[y.tend], n + ", comprando sobre su media de 200")
        tabla(y[y.f < "2016"], n + ", antes de 2016")
        tabla(y[y.f >= "2016"], n + ", desde 2016")
        tabla(y[y.mer == "es"], n + ", España")


if __name__ == "__main__":
    main()
