"""Valores fuertes en bajada. Definiciones fijadas antes de ver resultados.
Avisará por Telegram solo si a 126 sesiones supera a la lista en los tres periodos."""
import csv, sys
import numpy as np, pandas as pd
import vigia as v
DEMO = "--demo" in sys.argv; ds, tks = {}, []
for i, f in enumerate(csv.DictReader(open("valores.csv", encoding="utf-8"))):
    if f["grupo"] == "Cripto": continue
    tks.append(f["ticker"])
    try: ds[f["ticker"]] = v.indicadores(v.inventar(i) if DEMO else v.descargar(f["ticker"]))
    except Exception as e: print("fallo", f["ticker"], e)
panel = lambda k: pd.DataFrame({t: d[k] for t, d in ds.items()}).sort_index()
O, C, M, F = panel("Open"), panel("Close"), panel("media"), panel("fuerza")
Cf = C.ffill(); M50 = pd.DataFrame({t: d.Close.rolling(50).mean() for t, d in ds.items()}).reindex(C.index)
fuerte = F.rank(axis=1, pct=True) > .5
r5 = Cf / Cf.shift(5) - 1; mer = r5.median(axis=1); d1 = Cf / Cf.shift() - 1
cae = Cf / Cf.rolling(60).max() - 1
S = {}
# A: tendencia intacta, fuerte frente a la lista, ha caído un 5-15 % desde su máximo de 3 meses y hoy sube
S["retroceso en valor fuerte"] = (C > M) & (M50 > M) & fuerte & (cae <= -.05) & (cae >= -.15) & (d1 > 0)
# B: la lista cae un 3 % o más en 5 sesiones; el valor venía sobre su media, es fuerte y no cae 3 puntos más que el resto
S["caída de mercado en valor fuerte"] = (Cf.shift(5) > M.shift(5)) & fuerte & (r5 < 0) & r5.sub(mer, axis=0).ge(-.03) & pd.DataFrame({t: mer <= -.03 for t in C}, index=C.index)
S["caída de mercado, valor cualquiera"] = pd.DataFrame({t: mer <= -.03 for t in C}, index=C.index) & M.notna()
# C: el contraste: cae solo, sin que caiga el mercado
S["caída propia en valor fuerte"] = (Cf.shift(5) > M.shift(5)) & fuerte & r5.sub(mer, axis=0).le(-.07) & pd.DataFrame({t: mer > -.03 for t in C}, index=C.index)
S["máximo de un año"] = panel("entrada").eq(True)
ok = M.notna() & F.notna(); per = (("2008", "2015-12-31"), ("2016", "2023-12-23"), ("2023-12-24", "2027"))
for h in (21, 63, 126, 252):
    fut = (Cf.shift(-h) / O.shift(-1) - 1).where(ok); exc = fut.sub(fut.mean(axis=1), axis=0); print(f"\n== {h} sesiones")
    for n, m in S.items():
        m = m & ok & ~(m & ok).shift().rolling(20, min_periods=1).max().fillna(0).astype(bool); out = []
        for a, b in per:
            e, x = exc.where(m).loc[a:b], fut.where(m).loc[a:b]; dia = e.mean(axis=1).dropna()
            if len(dia) < 3: out.append("  pocos casos"); continue
            mes = dia.groupby(dia.index.to_period("M")).mean(); vv = x.values[~np.isnan(x.values)]
            out.append(f"n {len(vv):4d} media {100*vv.mean():+5.1f}% exc {100*mes.mean():+5.1f} t {mes.mean()/mes.std()*len(mes)**.5/(h/21)**.5:+4.1f} sube {100*(vv>0).mean():3.0f}% p10 {100*np.percentile(vv,10):+4.0f}%")
        print(f"{n:34s} | " + " | ".join(out))
    print(f"{'lista (media)':34s} | " + " | ".join(f"media {100*np.nanmean(fut.loc[a:b].values):+5.1f}% sube {100*np.nanmean((fut.loc[a:b].values>0)[~np.isnan(fut.loc[a:b].values)]):3.0f}%" for a, b in per))
dur = [(b - a, r) for d in ds.values() for a, b, r in v.simular(d.iloc[249:])[1]]
for n, q in (("ganadoras", [x for x, r in dur if r > 0]), ("perdedoras", [x for x, r in dur if r <= 0])): print("duración regla máximos", n, len(q), "mediana", np.median(q), "p25-p75", np.percentile(q, [25, 75]))
print("hoy", {n: [t for t in m if m[t].iloc[-1]] for n, m in S.items()}, "mercado 5d", round(100 * mer.iloc[-1], 1))
if not DEMO:
    import yfinance as yf
    K = ("trailingPE", "forwardPE", "priceToBook", "returnOnEquity", "profitMargins", "debtToEquity", "revenueGrowth", "earningsGrowth", "dividendYield", "freeCashflow", "marketCap", "sector", "earningsTimestamp", "mostRecentQuarter")
    hay = {k: 0 for k in K}
    for t in tks:
        try: q = yf.Ticker(t).info
        except Exception as e: print("info", t, type(e).__name__); continue
        for k in K: hay[k] += q.get(k) is not None
        if t in ("IBE.MC", "SAN.MC", "IDR.MC", "GRF.MC", "COL.MC", "FER.MC"): print(t, {k: q.get(k) for k in K})
    print("cobertura de", len(tks), hay)
