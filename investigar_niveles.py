"""Soportes y resistencias. Definiciones, 16 combinaciones y criterio fijados antes de ver resultados.
Criterio: mejor Sharpe en la peor mitad de 2008-2023. Entra solo si supera a mantener ahí y también en 2024-2026."""
import csv, sys
import numpy as np, pandas as pd
import vigia as v
DEMO = "--demo" in sys.argv; CC, CV, MAXP = .0035, .0015, 10; CORTE, FIN = pd.Timestamp("2023-12-24"), pd.Timestamp("2100-01-01")
ds = {}
for i, f in enumerate(csv.DictReader(open("valores.csv", encoding="utf-8"))):
    if f["grupo"] == "Cripto": continue
    try: ds[f["ticker"]] = v.indicadores(v.inventar(i) if DEMO else v.descargar(f["ticker"]))
    except Exception as e: print("fallo", f["ticker"], e)
def senales(d):
    O, H, L, C = (d[k].values for k in ("Open", "High", "Low", "Close")); up = (d.Close > d.media).values
    vol = (d.Volume > d.Volume.rolling(20).mean().shift(1)).values; N = v.niveles(d); n = len(d)
    r = {k: np.zeros(n, bool) for k in ("ruptura", "ruptura +volumen", "vuelta al nivel", "rebote en soporte")}
    niv = {k: np.full(n, np.nan) for k in r}; roto = None
    for t in range(251, n):
        lv = [x for x, _ in N[t - 1]]
        rot = [x for x in lv if C[t - 1] <= x and C[t] > x * 1.005]
        if roto and (t - roto[1] > 30 or C[t] < roto[0] * .97): roto = None
        if roto and t > roto[1] + 1 and L[t] <= roto[0] * 1.01 and C[t] > roto[0] and C[t] > C[t - 1] and up[t]:
            r["vuelta al nivel"][t] = True; niv["vuelta al nivel"][t] = roto[0]
        if rot:
            x = max(rot); roto = (x, t)
            if up[t]:
                for k in ("ruptura", "ruptura +volumen"):
                    if k == "ruptura" or vol[t]: r[k][t] = True; niv[k][t] = x
        sop = [x for x in lv if x <= C[t - 1]]
        if sop and up[t] and L[t] <= max(sop) * 1.01 and C[t] > max(sop) and C[t] > C[t - 1]:
            r["rebote en soporte"][t] = True; niv["rebote en soporte"][t] = max(sop)
    return r, niv
sg = {t: senales(d) for t, d in ds.items()}
panel = lambda k: pd.DataFrame({t: d[k] for t, d in ds.items()}).sort_index()
O, H, L, C, ATR, MOM = (panel(k) for k in ("Open", "High", "Low", "Close", "atr", "fuerza")); idx = C.index
sale = panel("salida").eq(True).values; media = panel("media")
o, h, l, c, a, m = (x.values.astype(float) for x in (O, H, L, C, ATR, MOM)); cf = C.ffill().values
P = lambda j, k: pd.DataFrame({t: pd.Series(sg[t][j][k], ds[t].index) for t in ds}).reindex(idx)
ent = {k: (P(0, k).eq(True).values, P(1, k).values.astype(float)) for k in ("ruptura", "ruptura +volumen", "vuelta al nivel", "rebote en soporte")}
mx = panel("entrada").eq(True).values
# (tipo de stop, móvil en ATR, objetivo en R, vende bajo media)
sal = {"stop 4ATR, vende bajo media": ("atr", 0, 0, 1), "stop bajo nivel, vende bajo media": ("niv", 0, 0, 1), "stop bajo nivel, móvil 5ATR": ("niv", 5, 0, 0), "stop bajo nivel, objetivo 2R": ("niv", 0, 2, 0)}
def cartera(e, nv, st, tr, ob, bm):
    caja, pos, eq, ops, inv, pend = 1., {}, np.ones(len(idx)), [], np.zeros(len(idx)), set()
    def vende(t, j, p):
        nonlocal caja
        q = pos.pop(j); caja += q[0] * p * (1 - CV); pend.discard(j); ops.append((t, p * (1 - CV) / (q[1] * (1 + CC)) - 1))
    for t in range(1, len(idx)):
        if bm: pend |= {j for j in pos if sale[t-1, j]}
        for j in list(pend):
            if j in pos and o[t, j] == o[t, j]: vende(t, j, o[t, j])
        for j in sorted(np.flatnonzero(e[t-1]), key=lambda j: -np.nan_to_num(m[t-1, j], nan=-9)):
            if len(pos) >= MAXP or caja < eq[t-1] / MAXP * .5: break
            if j in pos or o[t, j] != o[t, j] or not a[t-1, j] > 0: continue
            p = o[t, j]; s = p - 4 * a[t-1, j] if st == "atr" else nv[t-1, j] - a[t-1, j]
            if s >= p: continue
            imp = min(eq[t-1] / MAXP, caja); caja -= imp; pos[j] = [imp / (p * (1 + CC)), p, s, p + ob * (p - s) if ob else np.inf]
        for j in list(pos):
            if l[t, j] != l[t, j]: continue
            _, _, s, g = pos[j]
            if l[t, j] <= s: vende(t, j, min(o[t, j], s))
            elif h[t, j] >= g: vende(t, j, max(o[t, j], g))
            elif tr: pos[j][2] = max(s, c[t, j] - tr * a[t, j])
        val = sum(p[0] * cf[t, j] for j, p in pos.items()); eq[t] = caja + val; inv[t] = val / eq[t]
    return pd.Series(eq, idx), ops, inv
def med(e):
    r = e.pct_change().dropna(); return 100 * ((e.iloc[-1] / e.iloc[0]) ** (252 / len(r)) - 1), 100 * (e / e.cummax() - 1).min(), r.mean() / r.std() * 252 ** .5
ini = idx[260]; mitad = ini + (CORTE - ini) / 2; T = lambda s, x, y: s[(s.index >= x) & (s.index < y)]
f = lambda e: "{:+6.1f}% caida {:6.1f}% sharpe {:5.2f}".format(*med(e)); peor = lambda e: min(med(T(e, ini, mitad))[2], med(T(e, mitad, CORTE))[2])
mant = (1 + C.pct_change(fill_method=None).where(media.notna()).mean(axis=1).fillna(0)).cumprod()
res = {f"{e} | {s}": cartera(*ent[e], *sal[s]) for e in ent for s in sal}; res["ACTUAL máximo 1 año | stop 4ATR"] = cartera(mx, mx * 0., "atr", 0, 0, 1)
def linea(k, x, y):
    eq, ops, inv = res[k]; ii = (idx >= x) & (idx < y); w = [r for t, r in ops if x <= idx[t] < y]
    return f"{f(T(eq, x, y))} | inv {100*inv[ii].mean():3.0f}% | {len(w)/ii.sum()*252:4.0f} ops/año acierto {100*np.mean([r>0 for r in w]) if w else 0:3.0f}% | {k}"
print("valores", len(ds), ini.date(), mitad.date(), idx[-1].date()); print("ENTRENAMIENTO\n", f"{peor(mant):5.2f}", f(T(mant, ini, CORTE)), "| mantener")
tab = sorted(((peor(q[0]), k) for k, q in res.items()), reverse=True)
for s, k in tab: print(f" {s:5.2f}", linea(k, ini, CORTE))
g = next(k for _, k in tab if not k.startswith("ACTUAL"))
print("RESERVADO\n", f(T(mant, CORTE, FIN)), "| mantener\n", linea(g, CORTE, FIN), "\n", linea("ACTUAL máximo 1 año | stop 4ATR", CORTE, FIN))
