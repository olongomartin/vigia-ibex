"""Entradas clásicas dentro de la plantilla de tendencia de Minervini, con y sin F-Score de Piotroski.
Definiciones fijadas antes de ver resultados. Listón para avisar: en cartera, mejor Sharpe que la regla actual en la peor
mitad de 2008-2023 y no peor que mantener en 2024-2026."""
import csv, sys
import numpy as np, pandas as pd
import vigia as v
D = "--demo" in sys.argv; ds, tk = {}, []
for i, f in enumerate(csv.DictReader(open("valores.csv", encoding="utf-8"))):
    if not f["sector"]: continue
    tk.append(f["ticker"])
    try: ds[f["ticker"]] = v.indicadores(v.inventar(i) if D else v.descargar(f["ticker"]))
    except Exception as e: print("fallo", f["ticker"], e)
P = lambda fn: pd.DataFrame({t: fn(d) for t, d in ds.items()}).sort_index()
sma = lambda n: P(lambda d: d.Close.rolling(n).mean())
C, O, L, H = (P(lambda d, k=k: d[k]) for k in ("Close", "Open", "Low", "High")); Cf = C.ffill()
s50, s150, s200 = sma(50), sma(150), sma(200); s200a = P(lambda d: d.Close.rolling(200).mean().shift(21))
mx, mn = P(lambda d: d.Close.rolling(250).max()), P(lambda d: d.Close.rolling(250).min())
rs = P(lambda d: d.fuerza).rank(axis=1, pct=True)
T = (C > s50) & (C > s150) & (C > s200) & (s150 > s200) & (s50 > s150) & (s200 > s200a) & (C >= 1.3 * mn) & (C >= .75 * mx) & (rs >= .7)
Tb = (C > s200) & (s150 > s200) & (s50 > s150) & (s200 > s200a) & (C >= 1.3 * mn) & (C >= .75 * mx) & (rs >= .7)   # sin exigir precio > media 50 (para retrocesos)
rng = P(lambda d: (d.High - d.Low) / d.Close); calma = (P(lambda d: ((d.High - d.Low) / d.Close).rolling(10).mean().shift()) < .75 * P(lambda d: ((d.High - d.Low) / d.Close).rolling(60).mean().shift()))
vol = P(lambda d: (d.Volume > 1.2 * d.Volume.rolling(50).mean().shift()).astype(float)) == 1
r2 = P(lambda d: (lambda x: 100 * v.wilder(x.clip(lower=0), 2) / (v.wilder(x.clip(lower=0), 2) + v.wilder(-x.clip(upper=0), 2)))(d.Close.diff()))
toca = P(lambda d: (d.Low <= d.Close.rolling(50).mean() * 1.01).rolling(3).max()) == 1
E = {"plantilla de tendencia": T, "ruptura tras calma (VCP)": T & (C >= P(lambda d: d.Close.rolling(50).max())) & calma & vol,
     "apoyo en media de 50": Tb & toca & (C > s50) & (C > P(lambda d: d.High.shift())), "RSI2<10 en tendencia": Tb & (r2 < 10), "máximo de un año (actual)": P(lambda d: d.entrada).eq(True)}
# ---- F-Score de Piotroski con el dato disponible 120 días tras el cierre del ejercicio
Q = pd.DataFrame(np.nan, index=C.index, columns=C.columns); det = {}
if D:
    r = np.random.default_rng(1)
    for t in C: Q.loc["2022":, t] = r.uniform(.2, 1)
else:
    import yfinance as yf
    def fila(df, *ks):
        for k in ks:
            if k in df.index: return df.loc[k].astype(float)
        return pd.Series(np.nan, index=df.columns)
    for t in tk:
        try:
            y = yf.Ticker(t); a, b, c = (x.sort_index(axis=1) for x in (y.income_stmt, y.balance_sheet, y.cashflow)); cols = a.columns.intersection(b.columns)
            ni, rev, gp = fila(a, "Net Income"), fila(a, "Total Revenue"), fila(a, "Gross Profit"); ta, ltd, ca, cl, sh = fila(b, "Total Assets"), fila(b, "Long Term Debt"), fila(b, "Current Assets"), fila(b, "Current Liabilities"), fila(b, "Ordinary Shares Number", "Share Issued"); cfo = fila(c, "Operating Cash Flow")
            x = pd.DataFrame(dict(ni=ni, rev=rev, gp=gp, ta=ta, ltd=ltd, ca=ca, cl=cl, sh=sh, cfo=cfo)).loc[lambda z: z.ta.notna() & z.ni.notna()].sort_index(); out = []
            for k in range(1, len(x)):
                n, p = x.iloc[k], x.iloc[k-1]; q = lambda ok, *z: np.nan if any(pd.isna(w) for w in z) else float(ok)
                s = [q(n.ni > 0, n.ni), q(n.cfo > 0, n.cfo), q(n.ni/n.ta > p.ni/p.ta, n.ni, p.ni), q(n.cfo > n.ni, n.cfo, n.ni), q(n.ltd/n.ta <= p.ltd/p.ta, n.ltd, p.ltd), q(n.ca/n.cl > p.ca/p.cl, n.ca, n.cl, p.ca, p.cl), q(n.sh <= p.sh * 1.01, n.sh, p.sh), q(n.gp/n.rev > p.gp/p.rev, n.gp, n.rev, p.gp, p.rev), q(n.rev/n.ta > p.rev/p.ta, n.rev, p.rev)]
                hay = [z for z in s if z == z]; 
                if len(hay) >= 5: Q.loc[x.index[k] + pd.Timedelta(days=120):, t] = sum(hay) / len(hay)
                out.append((str(x.index[k].date()), f"{int(sum(hay))}/{len(hay)}"))
            det[t] = out
        except Exception as e: print("cuentas", t, type(e).__name__, e)
    print("F-Score", det)
bueno = Q >= .65; hayQ = Q.notna(); print("primer día con 20 valores puntuados", hayQ.sum(axis=1).ge(20).idxmax())
ok = s200.notna() & rs.notna()
def linea(m, h, a, b, extra=None):
    fut = (Cf.shift(-h) / O.shift(-1) - 1).where(ok if extra is None else ok & extra); e = fut.sub(fut.mean(axis=1), axis=0).where(m).loc[a:b]; dia = e.mean(axis=1).dropna()
    if len(dia) < 5: return "pocos casos".ljust(44)
    mes = dia.groupby(dia.index.to_period("M")).mean(); x = fut.where(m).loc[a:b].values; x = x[~np.isnan(x)]
    return f"n {len(x):4d} media {100*x.mean():+5.1f} exc {100*mes.mean():+5.1f} t {mes.mean()/mes.std()*len(mes)**.5/(h/21)**.5:+4.1f} sube {100*(x>0).mean():3.0f}%"
uno = lambda m: m & ~m.shift().rolling(20, min_periods=1).max().fillna(0).astype(bool)
for h in (63, 126):
    print(f"\n== {h} sesiones: 2008-2015 | 2016-2023 | 2024-2026")
    for k, m in E.items(): print(f"{k:28s}", " | ".join(linea(uno(m), h, a, b) for a, b in (("2008", "2015"), ("2016", "2023-12-23"), ("2023-12-24", "2027"))))
    print("-- con F-Score, desde 2022 (comparado con los valores puntuados)")
    mens = pd.DataFrame(False, index=C.index, columns=C.columns); mens.iloc[::21] = True
    for k, m in {"solo F-Score alto": bueno & mens, "solo F-Score bajo": ~bueno & hayQ & mens}.items(): print(f"{k:28s}", linea(m, h, "2022", "2027", hayQ))
    for k, m in E.items(): print(f"{k:28s} F alto: {linea(uno(m) & bueno, h, '2022', '2027', hayQ)} | F bajo: {linea(uno(m) & ~bueno, h, '2022', '2027', hayQ)}")
# ---- cartera con las salidas de la app (stop 4 ATR, venta bajo la media de 200)
def med(r):
    e = (1 + r).cumprod(); return 100 * (e.iloc[-1] ** (252 / len(r)) - 1), 100 * (e / np.maximum(e.cummax(), 1) - 1).min(), r.mean() / r.std() * 252 ** .5 if r.std() > 0 else 0
F = lambda r: "{:+5.1f}% caida {:5.1f}% sharpe {:4.2f}".format(*med(r)); K = pd.Timestamp("2023-12-24"); base = None
print("\n== CARTERA 2008-2023 | peor mitad | 2024-2026 | F alto desde 2022 | sin filtro desde 2022")
for k, m in E.items():
    fila_ = []
    for mm in (m, m & bueno):
        x = {t: d.assign(entrada=mm[t].reindex(d.index).fillna(False).astype(bool)) for t, d in ds.items()}; fila_.append(v.cartera(x))
    (e, c), (eq, _) = fila_; a = e[e.index < K]; mid = a.index[len(a)//2]
    if base is None: base = 1; b = c[c.index < K]; print(f"{'mantener':28s}", F(b), f"| {min(med(b[b.index<mid])[2], med(b[b.index>=mid])[2]):4.2f} |", F(c[c.index >= K]), "|", F(c["2022-06":]))
    print(f"{k:28s}", F(a), f"| {min(med(a[a.index<mid])[2], med(a[a.index>=mid])[2]):4.2f} |", F(e[e.index >= K]), "|", F(eq["2022-06":]), "|", F(e["2022-06":]))
u = C.index[-1]; print("\nHOY", {k: [t for t in C if m.loc[u, t]] for k, m in E.items()}, "F", Q.loc[u].round(2).to_dict())
