"""¿Las puntuaciones altas de la barra de calor fueron mejor? Fórmula FIJADA ANTES DE VER RESULTADOS (parte técnica, 70 de 100 puntos;
los 30 de solidez no se pueden reconstruir hacia atrás):
  tendencia 30 x condiciones cumplidas / 8 · momento 25 (entrada en las 2 últimas sesiones 25, hace 2: 18; retroceso que ya gira 18, que no 10; solo tendencia sana 8)
  · precio no estirado 15 (hasta +10 % sobre la media de 200: 15; baja a 0 en +35 %; bajo la media: 5)
Se enseñará como «encaje» y se dirá si predijo algo: hace falta que 80+ supere a <40 en exceso a 63 sesiones en los 3 periodos y en 3 de 4 mercados."""
import csv, sys, numpy as np, pandas as pd, vigia as v
D = "--demo" in sys.argv; F = {}
for i, f in enumerate(csv.DictReader(open("valores.csv", encoding="utf-8"))):
    if f["sector"]: F.setdefault(f["mercado"], []).append((i, f))
B = [("<40", -1, 40), ("40-60", 40, 60), ("60-80", 60, 80), ("80+", 80, 101)]; T = (("2008", "2015"), ("2016", "2023"), ("2024", "2027"), ("2008", "2027")); pasa = {}
for mk, fs in F.items():
    ds = {}
    for i, f in fs:
        try: ds[f["ticker"]] = v.indicadores(v.inventar(i) if D else v.descargar(f["ticker"], mercado=mk))
        except Exception as e: print("FALLO", f["ticker"], e)
    P = lambda fn: pd.DataFrame({t: fn(d) for t, d in ds.items()}).sort_index(); C, O, H, L, V = (P(lambda d, k=k: d[k]) for k in ("Close", "Open", "High", "Low", "Volume"))
    ma = lambda n: P(lambda d: d.Close.rolling(n).mean()); a, b, e = ma(50), ma(150), ma(200); mn, mx = P(lambda d: d.Close.rolling(250).min()), P(lambda d: d.Close.rolling(250).max()); fz = P(lambda d: d.fuerza); r = fz.rank(axis=1, pct=True); ok = e.notna() & r.notna()
    e21 = P(lambda d: d.Close.rolling(200).mean().shift(21)); c = [C > a, C > b, C > e, b > e, a > b, e > e21, (C >= 1.3 * mn) & (C >= .75 * mx), r >= .7]; base = c[2] & c[3] & c[4] & c[5] & c[6] & c[7]
    toca = P(lambda d: (d.Low <= d.Close.rolling(50).mean() * 1.01).rolling(3).max()) == 1; r2 = P(lambda d: (lambda x: 100 * v.wilder(x.clip(lower=0), 2) / (v.wilder(x.clip(lower=0), 2) + v.wilder(-x.clip(upper=0), 2)))(d.Close.diff()))
    q = P(lambda d: ((d.High - d.Low) / d.Close).rolling(10).mean().shift() / ((d.High - d.Low) / d.Close).rolling(60).mean().shift()) < .75; vol = P(lambda d: (d.Volume > 1.2 * d.Volume.rolling(50).mean().shift()).astype(float)) == 1
    ent = (base & toca & (C > a) & (C > P(lambda d: d.High.shift()))) | (base & (r2 < 10)) | (base & c[0] & c[1] & (C >= P(lambda d: d.Close.rolling(50).max())) & q & vol) | P(lambda d: d.entrada).eq(True)
    Cf = C.ffill(); f = r > .5; r5 = Cf / Cf.shift(5) - 1; m = r5.median(axis=1); rel = r5.sub(m, axis=0); cae = Cf / Cf.rolling(60).max() - 1; ven = (C.shift(5) > e.shift(5)) & f; sana = (C > e) & (a > e) & f; malo = pd.DataFrame(np.repeat((m <= -.03).values[:, None], len(C.columns), 1), C.index, C.columns)
    baja = (ven & malo & (r5 < 0) & (rel >= -.03)) | (ven & ~malo & (rel <= -.07)) | (sana & (cae >= -.15) & (cae <= -.05)); gira = Cf > Cf.shift()
    e1 = ent | ent.shift().eq(True); e2 = ent.shift(2).eq(True); mom = pd.DataFrame(np.select([e1, e2, baja & gira, baja, base], [25, 18, 18, 10, 8], 0), C.index, C.columns)
    dist = 100 * (C / e - 1); est = (15 * (35 - dist) / 25).clip(0, 15).where(dist >= 0, 5); S = ((sum(x.astype(int) for x in c) * 30 / 8 + mom + est) / 70 * 100).where(ok); mek = []
    print(f"\n### {mk}: % de valores-día por tramo", {n: round(100 * float(((S >= x) & (S < y)).sum().sum() / S.notna().sum().sum())) for n, x, y in B})
    for h in (21, 63, 126):
        fut = (Cf.shift(-h) / O.shift(-1) - 1).where(ok); ex = fut.sub(fut.mean(axis=1), axis=0); peor = (Cf.iloc[::-1].rolling(h).min().iloc[::-1].shift(-1) / O.shift(-1) - 1).where(ok); print(f"-- {h} sesiones: exceso medio (t) | caída media por el camino")
        for n, x, y in B:
            g = ex.where((S >= x) & (S < y)); d_ = g.mean(axis=1); fila = []
            for p, z in T:
                w = d_.loc[p:z].dropna(); w = w.groupby(w.index.to_period("M")).mean(); fila.append((100 * w.mean(), w.mean() / w.std() * len(w) ** .5 / (h / 21) ** .5) if len(w) > 5 else (np.nan, 0))
            if h == 63: mek.append([k[0] for k in fila])
            print(f"{n:6s}", " | ".join(f"{k:+5.1f} ({t:+4.1f})" for k, t in fila), f"|| {100*np.nanmean(peor.where((S>=x)&(S<y)).values):5.1f}%")
    pasa[mk] = [round(mek[3][k] - mek[0][k], 1) for k in range(3)]
print("\n80+ menos <40 a 63 sesiones, por periodo:", pasa, "PASA" if sum(all(x > 0 for x in z) for z in pasa.values()) >= 3 else "NO PASA")
