"""La regla y el rebote en la media de 50, sin tocar nada, en mercados donde nunca se han mirado."""
import csv, numpy as np, pandas as pd, vigia as v, yfinance as yf
F = {}
for f in csv.DictReader(open("mercados.csv", encoding="utf-8")): F.setdefault(f["mercado"], []).append(f)
def med(r): e = (1 + r).cumprod(); return "{:+5.1f}% caida {:5.1f}% sharpe {:4.2f}".format(100 * (e.iloc[-1] ** (252 / len(r)) - 1), 100 * (e / np.maximum(e.cummax(), 1) - 1).min(), r.mean() / r.std() * 252 ** .5)
for m, fs in F.items():
    ds = {}
    for f in fs:
        try: ds[f["ticker"]] = v.indicadores(v.descargar(f["ticker"]))
        except Exception as e: print("FALLO", f["ticker"], f["nombre"], e)
    rs = pd.DataFrame({t: d.fuerza for t, d in ds.items()}).sort_index().rank(axis=1, pct=True); reb = {}
    for t, d in ds.items():
        c = d.Close; a, b, e = (c.rolling(n).mean() for n in (50, 150, 200)); r = rs[t].reindex(d.index)
        base = (c > e) & (b > e) & (a > b) & (e > e.shift(21)) & (c >= 1.3 * c.rolling(250).min()) & (c >= .75 * c.rolling(250).max()) & (r >= .7)
        reb[t] = d.assign(entrada=base & ((d.Low <= a * 1.01).rolling(3).max() == 1) & (c > a) & (c > d.High.shift()))
    x, h = v.cartera(ds); y, _ = v.cartera(reb)
    print(f"\n### {m}: {len(ds)} valores, desde {x.index[0].date()}")
    for a, b in (("2000", "2015"), ("2016", "2023"), ("2024", "2027"), ("2000", "2027")): print(f"{a}-{b} mantener {med(h[a:b])} | regla {med(x[a:b])} | rebote50 {med(y[a:b])}")
    print("en máximos hoy", sum(bool(d.entrada.iloc[-1]) for d in ds.values()), "nuevas/día últimos 60:", round(np.mean([sum(bool(d.nueva.iloc[-i]) for d in ds.values()) for i in range(1, 61)]), 2), "cruces bajo media/día:", round(np.mean([sum(bool(d.salida.iloc[-i] and not d.salida.iloc[-i-1]) for d in ds.values()) for i in range(1, 61)]), 2))
for t in ("EURUSD=X", "EURGBP=X", "^GSPC", "^GDAXI", "^FTSE"):
    q = yf.Ticker(t).history(period="5d"); print(t, len(q), q.Close.iloc[-1], q.index[-1])
for t in ("SHEL.L", "AZN.L", "IHG.L", "SAP.DE", "AIR.DE", "AAPL"): print(t, yf.Ticker(t).fast_info["currency"], yf.Ticker(t).fast_info["lastPrice"])
