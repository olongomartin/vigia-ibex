"""La ruptura "de manual" (O'Neil) frente a la regla actual, en los cuatro mercados.
FIJADO ANTES DE VER RESULTADOS
Entradas (todas con precio > media 200 y media 50 > media 200):
  A completa   cierre sobre el máximo anual anterior, tras 25 sesiones o más sin superarlo y sin caer más del 35 %, volumen >= 1,4 x media 50, y a 5 % o menos del nivel
  B sin volumen      A sin exigir volumen
  C sin pausa        A sin exigir las 25 sesiones de pausa
  D vuelta al nivel  tras A, en 2-30 sesiones: baja al nivel roto (1 %), cierra encima y sube ese día
  E resistencia corta  como A, con el máximo de 65 sesiones y a 15 % o menos del máximo anual
Salidas: app (stop 4 ATR, venta bajo la media de 200) y O'Neil (stop 8 %, objetivo +20 %, venta bajo la media de 200)
LISTÓN para cambiar la regla: Sharpe mayor que la regla actual en 2008-2015, 2016-2023 y 2024-2026, y peor caída no más de 5 puntos mayor, en 3 de 4 mercados.
Son 10 combinaciones sobre datos ya vistos: aun pasando el listón no sería una prueba limpia."""
import csv, sys, numpy as np, pandas as pd, vigia as v
D = "--demo" in sys.argv; F = {}
for i, f in enumerate(csv.DictReader(open("valores.csv", encoding="utf-8"))):
    if f["sector"]: F.setdefault(f["mercado"], []).append((i, f))
CC, CV, N = v.CFG["coste_compra_pct"] / 100, v.CFG["coste_venta_pct"] / 100, 10
def cartera(P, E, oneil):
    """Copia de vigia.cartera con stop fijo y objetivo opcionales. Si un día toca stop y objetivo, cuenta el stop."""
    o, h, l, a, m, c = (P[k].values.astype(float) for k in ("Open", "High", "Low", "atr", "fuerza", "Close")); e, s = E.values, P["salida"].eq(True).values
    cf = P["Close"].ffill().values; caja, pos, pend, eq, ops, inv = 1.0, {}, set(), np.ones(len(o)), [], np.zeros(len(o))
    def fuera(j, p, t):
        nonlocal caja
        q, st, ob, coste, t0 = pos.pop(j); caja += q * p * (1 - CV); ops.append((t0, t - t0, q * p * (1 - CV) / coste - 1)); pend.discard(j)
    for t in range(1, len(o)):
        pend |= {j for j in pos if s[t-1, j]}
        for j in [j for j in pend if o[t, j] == o[t, j]]: fuera(j, o[t, j], t)
        for j in sorted(np.flatnonzero(e[t-1]), key=lambda j: -np.nan_to_num(m[t-1, j], nan=-9)):
            if len(pos) >= N or caja < eq[t-1] / N * .5: break
            if j in pos or o[t, j] != o[t, j] or not a[t-1, j] > 0: continue
            imp = min(eq[t-1] / N, caja); caja -= imp
            pos[j] = (imp / (o[t, j] * (1 + CC)), o[t, j] * .92 if oneil else o[t, j] - 4 * a[t-1, j], o[t, j] * 1.2 if oneil else np.inf, imp, t)
        for j in list(pos):
            if l[t, j] <= pos[j][1]: fuera(j, min(o[t, j], pos[j][1]), t)
            elif h[t, j] >= pos[j][2]: fuera(j, max(o[t, j], pos[j][2]), t)
        val = sum(p[0] * cf[t, j] for j, p in pos.items()); eq[t] = caja + val; inv[t] = val / eq[t]
    return pd.Series(eq, P["Close"].index).pct_change().fillna(0).iloc[260:], ops, inv[260:].mean()
def med(r):
    if len(r) < 60 or r.std() == 0: return 0, 0, 0
    e = (1 + r).cumprod(); return 100 * (e.iloc[-1] ** (252 / len(r)) - 1), 100 * (e / np.maximum(e.cummax(), 1) - 1).min(), r.mean() / r.std() * 252 ** .5
T = (("2000", "2015"), ("2016", "2023"), ("2024", "2027")); f_ = lambda x: "{:+5.1f}/{:5.1f}/{:4.2f}".format(*x); pasa = {}; glob = {}
for mk, fs in F.items():
    ds = {}
    for i, f in fs:
        try: ds[f["ticker"]] = v.indicadores(v.inventar(i) if D else v.descargar(f["ticker"], mercado=mk))
        except Exception as e: print("FALLO", f["ticker"], e)
    E = {k: {} for k in ("actual", "A completa", "B sin volumen", "C sin pausa", "D vuelta al nivel", "E resist. corta")}
    for t, d in ds.items():
        c, vol = d.Close, d.Volume; base = (c > d.media) & (c.rolling(50).mean() > d.media); vv = vol >= 1.4 * vol.rolling(50).mean().shift()
        def rompe(n, pausa):
            niv = c.rolling(n).max().shift(); ok = (c > niv) & (c <= 1.05 * niv) & base
            if pausa:
                edad = c.shift().rolling(n).apply(lambda x: len(x) - 1 - np.flatnonzero(x == x.max())[-1], raw=True); mn = c.shift().rolling(n, min_periods=n).apply(lambda x: x[np.flatnonzero(x == x.max())[-1]:].min() / x.max(), raw=True)
                ok &= (edad >= 24) & (mn >= .65)
            return niv, ok
        niv, b = rompe(250, 1); _, s = rompe(250, 0); _, corta = rompe(65, 1)
        A = b & vv; n_ = niv.where(A).ffill(limit=30); recien = A.rolling(2).max().eq(1)
        E["actual"][t] = d.entrada; E["A completa"][t] = A; E["B sin volumen"][t] = b; E["C sin pausa"][t] = s & vv
        E["D vuelta al nivel"][t] = n_.notna() & ~recien & (d.Low <= n_ * 1.01) & (c > n_) & (c > c.shift()) & (c > d.media)
        E["E resist. corta"][t] = corta & vv & (c >= .85 * d.maximo)
    P = {k: pd.DataFrame({t: d[k] for t, d in ds.items()}).sort_index() for k in ("Open", "High", "Low", "Close", "atr", "fuerza", "salida")}
    orig, hold = v.cartera(ds); anios = len(orig) / 252
    print(f"\n### {mk} {len(ds)} valores | anual/peor caída/Sharpe en 2008-15 | 2016-23 | 2024-26 | TODO | ops/año, acierto, media por operación, invertido")
    print(f"{'mantener':26s}", " | ".join(f_(med(hold[a:b])) for a, b in T + (("2000", "2027"),)))
    ref = None
    for sal in (0, 1):
        for k, x in E.items():
            m = pd.DataFrame(x).reindex(P["Close"].index).eq(True); r, ops, inv = cartera(P, m, sal); q = [med(r[a:b]) for a, b in T + (("2000", "2027"),)]
            if ref is None: ref = q; assert abs(r - orig).max() < 1e-9, "la copia no coincide con el motor de la app"
            ok = all(q[i][2] > ref[i][2] for i in range(3)) and q[3][1] >= ref[3][1] - 5; n = k + (" +O'Neil" if sal else " +app"); pasa.setdefault(n, []).append(mk if ok else "-")
            w = np.array([z[2] for z in ops]) if ops else np.zeros(1); print(f"{n:26s}", " | ".join(map(f_, q)), f"| {len(ops)/anios:4.1f} {100*(w>0).mean():3.0f}% {100*w.mean():+5.1f}% {100*inv:3.0f}%", "PASA" if ok else "")
    # Qué hace el precio tras cada tipo de señal nueva, frente a la media de la lista ese mismo día
    Cf, O = P["Close"].ffill(), P["Open"]
    for k, x in E.items():
        m = pd.DataFrame(x).reindex(Cf.index).eq(True); m &= ~m.astype(float).shift().rolling(20, min_periods=1).max().fillna(0).astype(bool); sal = []
        for h in (21, 63, 126):
            fut = (Cf.shift(-h) / O.shift(-1) - 1).where(P["salida"].notna() & Cf.rolling(200).mean().notna()); ex = fut.sub(fut.mean(axis=1), axis=0).where(m).iloc[260:].mean(axis=1).dropna(); me = ex.groupby(ex.index.to_period("M")).mean()
            sal.append(f"{h}s {100*me.mean():+4.1f} t{me.mean()/me.std()*len(me)**.5/(h/21)**.5:+4.1f}" if len(me) > 5 else "pocos")
        print(f"   señal {k:18s} n {int(m.iloc[260:].sum().sum()):5d}", " | ".join(sal), "| hoy", [t for t in m if m[t].iloc[-3:].any()][:8])
print("\nLISTÓN", {k: x for k, x in pasa.items()})
