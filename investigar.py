"""Compara reglas con cartera realista: máximo 10 posiciones del 10 %, orden en la apertura siguiente.
Criterio fijado de antemano: mejor Sharpe en la PEOR de las dos mitades del periodo de entrenamiento.
Solo la ganadora (y la regla actual, ya vista) se evalúa en el periodo reservado."""
import csv, itertools, sys
import numpy as np, pandas as pd
import vigia as v
DEMO = "--demo" in sys.argv
CC, CV, MAXP = .0035, .0015, 10
v.CFG["anios_datos"] = 20
CORTE = pd.Timestamp("2023-12-24")

datos = {}
for i, f in enumerate(csv.DictReader(open("valores.csv", encoding="utf-8"))):
    if f["grupo"] == "Cripto": continue
    try: datos[f["ticker"]] = v.inventar(i) if DEMO else v.descargar(f["ticker"])
    except Exception as e: print("fallo", f["ticker"], e)
def panel(fn): return pd.DataFrame({t: fn(d) for t, d in datos.items()}).sort_index()
def rsi(c, n):
    x = c.diff(); a, b = v.wilder(x.clip(lower=0), n), v.wilder(-x.clip(upper=0), n); return 100 * a / (a + b)
def atr(d):
    p = d.Close.shift(); return v.wilder(pd.concat([d.High - d.Low, (d.High - p).abs(), (d.Low - p).abs()], axis=1).max(axis=1), 14)
sma = lambda n: (lambda d: d.Close.rolling(n).mean())
O, H, L, C = (panel(lambda d, k=k: d[k]) for k in ("Open", "High", "Low", "Close"))
idx = C.index; NT = C.shape[1]
S200, S50, S5, ATR = panel(sma(200)), panel(sma(50)), panel(sma(5)), panel(atr)
R14, R14p = panel(lambda d: rsi(d.Close, 14)), panel(lambda d: rsi(d.Close, 14).shift()); R2 = panel(lambda d: rsi(d.Close, 2))
VOL = panel(lambda d: (d.Volume > d.Volume.rolling(20).mean().shift(1)).astype(float)) == 1
MOM = panel(lambda d: d.Close.shift(21) / d.Close.shift(252) - 1)
up = C > S200
ent = {}
for u, vol in itertools.product((40, 50), (1, 0)):
    ent[f"retroceso RSI{u}{' +volumen' if vol else ''}"] = up & (R14 >= u) & (R14p < u) & (VOL if vol else True)
for n in (55, 100, 250):
    ent[f"máximo de {n} días"] = up & (C >= panel(lambda d, n=n: d.Close.rolling(n).max()))
ent["cruce sobre media 200"] = up & panel(lambda d: (d.Close.shift() <= d.Close.rolling(200).mean().shift()).astype(float)).eq(1)
ent["cruce media 50/200"] = (S50 > S200) & panel(lambda d: (d.Close.rolling(50).mean().shift() <= d.Close.rolling(200).mean().shift()).astype(float)).eq(1)
bajo = C < S200
sal = {"stop2.5 obj2R rsi70 media": (2.5, 0, 2, bajo | (R14 > 70)), "stop2.5 obj3R media": (2.5, 0, 3, bajo),
       "stop4 media": (4, 0, 0, bajo), "stop móvil 3ATR": (3, 1, 0, None), "stop móvil 5ATR": (5, 1, 0, None), "solo media": (0, 0, 0, bajo)}
conf = {f"{e} | {s}": (ent[e], *sal[s]) for e in ent for s in sal}
for u, st in itertools.product((5, 10), (0, 4)):
    conf[f"RSI2<{u} | vende sobre media 5{' stop4' if st else ''}"] = (up & (R2 < u), st, 0, 0, C > S5)
for n, filtro in itertools.product((5, 10), (1, 0)):
    conf[f"momentum 12-1 mensual top{n}{' sobre media 200' if filtro else ''}"] = ("mom", n, filtro)

o, h, l, c, a, m = (x.values for x in (O, H, L, C, ATR, MOM)); cf = C.ffill().values; upv = up.values
mes = np.r_[False, idx.month[1:] != idx.month[:-1]]
def cartera(k):
    momo = isinstance(k[0], str)
    if momo: n, filtro = k[1:]; st = tr = ob = 0; se = None; maxp = n
    else: e, st, tr, ob, se = k; e = e.values; se = None if se is None else se.values; maxp = MAXP
    caja, pos, eq, ops, inv, pend = 1., {}, np.ones(len(idx)), [], np.zeros(len(idx)), set()
    for t in range(1, len(idx)):
        def vende(j, p):
            nonlocal caja
            q, px, *_ = pos.pop(j); caja += q * p * (1 - CV); ops.append((t, p * (1 - CV) / (px * (1 + CC)) - 1)); pend.discard(j)
        cand = []
        if momo:
            if mes[t]:
                r = np.where(np.isnan(m[t-1]) | np.isnan(c[t-1]) | (filtro & ~upv[t-1]), -np.inf, m[t-1])
                orden = [j for j in np.argsort(-r) if r[j] > -np.inf]
                pend |= {j for j in pos if j not in orden[:int(n * 1.5)]}; cand = orden[:n]
        else:
            if se is not None: pend |= {j for j in pos if se[t-1, j]}
            cand = [j for j in np.flatnonzero(e[t-1])]; cand.sort(key=lambda j: -(m[t-1, j] if m[t-1, j] == m[t-1, j] else -9))
        for j in list(pend):
            if j in pos and o[t, j] == o[t, j]: vende(j, o[t, j])
        for j in cand:
            if len(pos) >= maxp: break
            if j in pos or o[t, j] != o[t, j] or (st and not a[t-1, j] > 0): continue
            imp = min(eq[t-1] / maxp, caja)
            if imp < eq[t-1] / maxp * .5: break
            p = o[t, j]; q = imp / (p * (1 + CC)); caja -= imp; s = p - st * a[t-1, j] if st else -1
            pos[j] = [q, p, s, p + ob * (p - s) if ob else np.inf]
        for j in list(pos):
            if l[t, j] != l[t, j]: continue
            _, _, s, g = pos[j]
            if l[t, j] <= s: vende(j, min(o[t, j], s))
            elif h[t, j] >= g: vende(j, max(o[t, j], g))
            elif tr: pos[j][2] = max(s, c[t, j] - st * a[t, j])
        val = sum(p[0] * cf[t, j] for j, p in pos.items()); eq[t] = caja + val; inv[t] = val / eq[t]
    return pd.Series(eq, idx), ops, inv
def med(eq):
    r = eq.pct_change().dropna(); an = len(r) / 252
    return dict(anual=100 * ((eq.iloc[-1] / eq.iloc[0]) ** (1 / an) - 1), caida=100 * (eq / eq.cummax() - 1).min(), sharpe=r.mean() / r.std() * 252 ** .5 if r.std() > 0 else -9)
f = lambda d: f"{d['anual']:+6.1f}% caida {d['caida']:6.1f}% sharpe {d['sharpe']:5.2f}"
ini = idx[260]; mitad = ini + (CORTE - ini) / 2
tramo = lambda s, x, y: s[(s.index >= x) & (s.index < y)]
FIN = pd.Timestamp("2100-01-01")
rm = C.pct_change(fill_method=None).where(S200.notna()).mean(axis=1).fillna(0); mant = (1 + rm).cumprod()
print("valores", NT, "inicio", ini.date(), "mitad", mitad.date(), "fin", idx[-1].date(), "| con datos al inicio", int(C.loc[ini].notna().sum()))
res = {k: cartera(x) for k, x in conf.items()}
tab = sorted(((min(med(tramo(q[0], ini, mitad))["sharpe"], med(tramo(q[0], mitad, CORTE))["sharpe"]), k) for k, q in res.items()), reverse=True)
print("\nENTRENAMIENTO", len(conf), "combinaciones\n mantener", f(med(tramo(mant, ini, CORTE))), "| peor mitad", round(min(med(tramo(mant, ini, mitad))["sharpe"], med(tramo(mant, mitad, CORTE))["sharpe"]), 2))
def linea(k, x, y):
    eq, ops, inv = res[k]; ii = (idx >= x) & (idx < y); w = [r for t, r in ops if x <= idx[t] < y]; an = ii.sum() / 252
    return f"{f(med(tramo(eq, x, y)))} | invertido {100*inv[ii].mean():3.0f}% | {len(w)/an:4.0f} ops/año acierto {100*np.mean([r>0 for r in w]) if w else 0:3.0f}% | {k}"
for s, k in tab[:12] + tab[-3:]: print(f"{s:5.2f}", linea(k, ini, CORTE))
actual = "retroceso RSI40 +volumen | stop2.5 obj2R rsi70 media"
print("actual, puesto", [k for _, k in tab].index(actual) + 1, linea(actual, ini, CORTE))
g = tab[0][1]
print("\nRESERVADO\n mantener", f(med(tramo(mant, CORTE, FIN)))); print(" ganadora", linea(g, CORTE, FIN)); print(" actual  ", linea(actual, CORTE, FIN))
