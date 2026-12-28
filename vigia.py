"""Vigía IBEX: calcula señales y backtest y prepara la web en sitio/. No envía órdenes.
Uso: python vigia.py          datos reales de Yahoo Finance
     python vigia.py --precios   solo últimos precios, durante la sesión
     python vigia.py --pruebas CARPETA   monta esa versión de la app en sitio/pruebas
     python vigia.py --demo   precios inventados, sin conexión ni avisos"""
import csv, hashlib, json, os, shutil, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import caidas
import fuente2
import macro
import montar
import numpy as np
import pandas as pd

DIR = Path(__file__).parent
CFG = json.loads((DIR / "config.json").read_text(encoding="utf-8"))
MADRID = ZoneInfo("Europe/Madrid")
DEMO = "--demo" in sys.argv


# ---------- datos ----------
def limpiar(df, ahora=None, cripto=False, mercado="es"):
    """Quita huecos y la vela de hoy si la sesión aún no ha cerrado."""
    df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
    df = df[df.Volume > 0].copy()
    df.index = pd.DatetimeIndex(df.index).tz_localize(None).normalize()
    ahora = ahora or datetime.now(ZoneInfo("UTC") if cripto else MADRID)     # el día de cripto cierra a las 00:00 UTC
    if cripto or (ahora.hour, ahora.minute) < ((22, 15) if mercado == "us" else (18, 0)):
        df = df[df.index < pd.Timestamp(ahora.date())]
    return df


MONEDA = {}
SIMBOLO = {"EUR": "€", "USD": "$", "GBP": "£", "GBp": "£"}


def completar(df, tk):
    """Yahoo tarda en dar la vela diaria de cripto: los días cerrados que falten se montan con las horas."""
    hoy = pd.Timestamp(datetime.now(ZoneInfo("UTC")).date())
    if df.index[-1] >= hoy - pd.Timedelta(days=1):
        return df
    try:
        h = tk.history(period="5d", interval="1h", auto_adjust=True)
        h.index = h.index.tz_convert("UTC").tz_localize(None)
        h = h[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
        d = h.groupby(h.index.normalize()).agg(dict(Open="first", High="max", Low="min", Close="last", Volume="sum"))
        n = h.groupby(h.index.normalize()).size()
        falta = d[(d.index > df.index[-1]) & (d.index < hoy) & (n >= 20)]
        print("Velas de cripto completadas", tk.ticker, [(str(i.date()), int(n[i])) for i in falta.index])
        return pd.concat([df, falta])
    except Exception as e:
        print(f"::warning::Horas de {tk.ticker}: {type(e).__name__}")
        return df


def ultimo_cierre(df, tk, mercado, moneda=None, ahora=None):
    """A veces Yahoo quita unas horas la última vela diaria. Si ya cerró, se monta con el resumen de esa sesión."""
    m, ahora = tk.history_metadata or {}, ahora or datetime.now(MADRID)
    try:
        h = m["regularMarketTime"]      # yfinance lo da como fecha; Yahoo, en segundos
        h = h.tz_convert(MADRID) if isinstance(h, pd.Timestamp) else datetime.fromtimestamp(h, MADRID)
        dia = pd.Timestamp(h.date())
        cerrada = h.date() < ahora.date() or (ahora.hour, ahora.minute) >= ((22, 15) if mercado == "us" else (18, 0))
        if dia <= df.index[-1] or not cerrada:
            return df
        k = 100 if m.get("currency") == "GBp" else 1
        p = m["regularMarketPrice"] / k
        ant = float(df.Close.iloc[-1])
        alto, bajo = (m.get(x) or p * k for x in ("regularMarketDayHigh", "regularMarketDayLow"))
        alto, bajo = max(alto / k, p), min(bajo / k, p)
        fila = pd.DataFrame(dict(Open=min(max(ant, bajo), alto), High=alto, Low=bajo, Close=p, Volume=m.get("regularMarketVolume") or df.Volume.iloc[-1]), index=[dia])
        COMPLETADAS.append(tk.ticker)
        return pd.concat([df, fila])
    except (KeyError, TypeError, ValueError) as e:
        print(f"::warning::Último cierre de {tk.ticker}: {type(e).__name__}")
        return df


COMPLETADAS = []
DIVID = {}


def apunta_div(ticker, df, k=1):
    """Dividendos brutos por acción, ya corregidos por splits. k=100 en Londres, que los da en peniques."""
    if "Dividends" not in df:
        return
    s = df["Dividends"].dropna()
    s = s[s > 0] / k
    s.index = pd.DatetimeIndex(s.index).tz_localize(None).normalize()
    if k == 100 and len(s) > 3:     # a veces Yahoo mezcla un pago en libras entre los que van en peniques
        s = s.where(s > s.median() / 50, s * 100)
    DIVID[ticker] = (s, pd.Timestamp(df.index[0]).tz_localize(None))


def dividendos(ticker, precio, hoy):
    """r: % de lo pagado en 12 meses sobre el precio; t: ese importe; u: últimos pagos; a: suma por año. None = sin dato."""
    if ticker not in DIVID or not precio:
        return None
    s, desde = DIVID[ticker]
    s = s[s.index <= hoy]
    v = s[s.index > hoy - pd.DateOffset(years=1)]
    # El mismo pago anual adelantado unos días no cuenta dos veces
    v = v[[not ((v.index - i).days >= 350).any() for i in v.index]] if len(v) else v
    n = lambda x: float(f"{x:.4g}")
    if len(v) and v.sum() > precio * .4:
        return None
    anios = [y for y in range(hoy.year - 5, hoy.year + 1) if y > desde.year]
    return dict(r=round(float(v.sum()) / precio * 100, 2), t=n(v.sum()), u=[[str(i.date()), n(x)] for i, x in s.iloc[::-1].iloc[:6].items()],
                a=[[y, n(s[s.index.year == y].sum())] for y in anios] if len(s) and s.index[-1].year >= hoy.year - 5 else [])


def proximo_div(q, hoy):
    """Dividendo anunciado: [fecha desde la que ya no se cobra, importe o None, fecha de pago o None], y parte del beneficio que reparte."""
    n = lambda k: q.get(k) if isinstance(q.get(k), (int, float)) and np.isfinite(q.get(k)) and q.get(k) > 0 else None
    ex, imp, pag, pay = n("exDividendDate"), n("lastDividendValue"), n("dividendDate"), n("payoutRatio")
    dia = lambda x: str(pd.Timestamp(x, unit="s").date())
    sig = None
    if ex and dia(ex) > str(hoy.date()):
        if imp and q.get("lastDividendDate") != ex:
            imp = None
        p = (n("currentPrice") or 0) / (100 if q.get("currency") == "GBp" else 1)
        if imp and (not p or imp > p * .3):
            imp = None
        sig = [dia(ex), imp and round(imp, 4), dia(pag) if pag and pag >= ex else None]
    return dict(pdi=sig, pay=round(pay * 100) if pay else None)


def descargar(ticker, cripto=False, mercado="es"):
    import yfinance as yf
    indice = ticker.startswith("^")
    # Precios ajustados por dividendos y splits; el último cierre es el real.
    for intento in range(3):
        try:
            tk = yf.Ticker(ticker)
            df = tk.history(period=f"{CFG['anios_datos']}y", auto_adjust=True)
            if len(df) and not indice:
                mon = (tk.history_metadata or {}).get("currency", "EUR")
                if mon == "GBp":        # Londres cotiza en peniques
                    df[["Open", "High", "Low", "Close"]] /= 100
                MONEDA[ticker] = SIMBOLO[mon]
                apunta_div(ticker, df, 100 if mon == "GBp" else 1)
            if indice:              # Yahoo no siempre da volumen de los índices
                df["Volume"] = 1
            if len(df):
                df = limpiar(df, cripto=cripto, mercado=mercado)
                return completar(df, tk) if cripto else ultimo_cierre(df, tk, mercado, MONEDA.get(ticker))
            error = "sin precios (¿ticker correcto?)"
        except Exception as e:
            error = type(e).__name__
        time.sleep(5 * (intento + 1))
    raise ValueError(error)


def inventar(i):
    r = np.random.default_rng(100 + i)
    idx = pd.bdate_range(end=pd.Timestamp(datetime.now(MADRID).date()), periods=252 * 12)
    vol = r.uniform(.010, .020)
    c = r.uniform(5, 60) * np.exp(np.cumsum(r.normal(r.uniform(-.0001, .0005), vol, len(idx))))
    o = c * np.exp(r.normal(0, vol / 3, len(idx)))
    h = np.maximum(o, c) * (1 + abs(r.normal(0, vol / 2, len(idx))))
    l = np.minimum(o, c) * (1 - abs(r.normal(0, vol / 2, len(idx))))
    return pd.DataFrame(dict(Open=o, High=h, Low=l, Close=c, Volume=r.lognormal(14, .4, len(idx))), index=idx)


def inventa_div(t, precio, veces):
    h = pd.Timestamp(datetime.now(MADRID).date())
    f = [h - pd.Timedelta(days=20 + round(k * 365 / veces)) for k in range(6 * veces)][::-1]
    DIVID[t] = (pd.Series([precio * .03 / veces * (1 + k / 40) for k in range(len(f))], index=pd.DatetimeIndex(f), dtype=float), h - pd.Timedelta(days=4000))


# ---------- indicadores y reglas ----------
def wilder(s, n):
    return s.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def indicadores(df):
    d = df.copy()
    d["media"] = d.Close.rolling(CFG["media_larga"]).mean()
    d["maximo"] = d.Close.rolling(CFG["maximo_sesiones"]).max()
    previo = d.Close.shift()
    tr = pd.concat([d.High - d.Low, (d.High - previo).abs(), (d.Low - previo).abs()], axis=1).max(axis=1)
    d["atr"] = wilder(tr, CFG["atr_periodo"])
    d["fuerza"] = d.Close.shift(21) / d.Close.shift(252) - 1      # ordena si hay más señales que huecos
    d["entrada"] = (d.Close >= d.maximo) & (d.Close > d.media)
    d["nueva"] = d.entrada & ~d.entrada.shift().rolling(20, min_periods=1).max().fillna(0).astype(bool)
    d["salida"] = d.Close < d.media
    # Condiciones de la sección Hot (la quinta, fuerza relativa, compara entre valores)
    d["h_tendencia"] = d.Close > d.media
    d["h_cruce"] = d.Close.rolling(50).mean() > d.media
    d["h_maximo"] = d.Close >= d.maximo * (1 - CFG["cerca_pct"] / 100)
    d["h_volumen"] = d.Volume.rolling(20).mean() > d.Volume.rolling(100).mean()
    return d


def agrupar(precios):
    """Une giros separados por menos del margen. Solo valen los niveles con 2 toques o más."""
    grupos = []
    for x in sorted(precios):
        if grupos and x <= grupos[-1][0] * (1 + CFG["nivel_margen_pct"] / 100):
            grupos[-1].append(x)
        else:
            grupos.append([x])
    return [(sum(g) / len(g), len(g)) for g in grupos if len(g) >= 2]


def niveles(d):
    """Niveles conocidos al cierre de cada sesión: giros del último año, confirmados 10 sesiones después."""
    k, n = CFG["nivel_giro"], CFG["maximo_sesiones"]
    H, L = d.High.values, d.Low.values
    giros, listas, act, ultimo = [], [[]] * len(d), None, []
    for t in range(2 * k, len(d)):
        i = t - k
        nuevos = [(i, x) for x, es in ((H[i], H[i] == H[i - k:t + 1].max()), (L[i], L[i] == L[i - k:t + 1].min())) if es]
        antes = len(giros)
        giros = [g for g in giros if g[0] > t - n] + nuevos
        if nuevos or len(giros) != antes or act is None:
            act = agrupar([g[1] for g in giros])
        listas[t] = act
    return listas


def nivel_hoy(d):
    """Soporte y resistencia más cercanos y qué ha pasado hoy con ellos. Solo informa: no es una señal."""
    d = d.iloc[-(CFG["maximo_sesiones"] + 80):]
    N, L, C = niveles(d), d.Low.values, d.Close.values
    n, up = len(d), (d.Close > d.media).values
    roto, ev = None, None
    for t in range(n - 40, n):
        lv, ev = [x for x, _ in N[t - 1]], None
        rompe = [x for x in lv if C[t - 1] <= x and C[t] > x * 1.005]
        sop = max((x for x in lv if x <= C[t - 1]), default=None)
        if roto and (t - roto[1] > 30 or C[t] < roto[0] * .97):
            roto = None
        if sop and C[t] < sop * .995:
            ev = ("pierde", sop)
        elif sop and up[t] and L[t] <= sop * 1.01 and C[t] > sop and C[t] > C[t - 1]:
            ev = ("rebote", sop)
        if roto and t > roto[1] + 1 and up[t] and L[t] <= roto[0] * 1.01 and C[t] > roto[0] and C[t] > C[t - 1]:
            ev = ("vuelta", roto[0])
        if rompe:
            roto = (max(rompe), t)
            if up[t]:
                ev = ("ruptura", max(rompe))
    c, f = C[-1], lambda x: x and [round(float(x[0]), 3), x[1]]
    vol = bool(d.Volume.iloc[-1] > d.Volume.iloc[-21:-1].mean())
    return dict(res=f(min((x for x in N[-1] if x[0] > c), default=None)), sop=f(max((x for x in N[-1] if x[0] <= c), default=None)),
                ev=ev and [ev[0], round(float(ev[1]), 3), vol])


# ---------- backtest ----------
def simular(d):
    """Señal al cierre, ejecución en la apertura siguiente. Un hueco bajista
    ejecuta el stop en la apertura, no en el nivel teórico."""
    O, L, C = d.Open.values, d.Low.values, d.Close.values
    ent, sal, atr = d.entrada.values, d.salida.values, d.atr.values
    cc, cv = CFG["coste_compra_pct"] / 100, CFG["coste_venta_pct"] / 100
    ret, ops = np.zeros(len(d)), []
    dentro, stop, px, t0 = False, 0.0, 0.0, 0
    for t in range(1, len(d)):
        base, f = C[t - 1], 1.0
        if dentro and sal[t - 1]:
            f = O[t] / base * (1 - cv)
            ops.append((t0, t, O[t] * (1 - cv) / (px * (1 + cc)) - 1))
            dentro = False
        elif not dentro and ent[t - 1]:
            dentro, px, t0, base = True, O[t], t, O[t]
            stop, f = px - CFG["atr_stop"] * atr[t - 1], 1 / (1 + cc)
        if dentro:
            if L[t] <= stop:
                s = min(O[t], stop)
                f *= s / base * (1 - cv)
                ops.append((t0, t, s * (1 - cv) / (px * (1 + cc)) - 1))
                dentro = False
            else:
                f *= C[t] / base
        ret[t] = f - 1
    return pd.Series(ret, index=d.index), ops


def medir(r):
    if len(r) < 60:
        return None
    eq = (1 + r).cumprod()
    anios = len(r) / 252
    caida = (eq / np.maximum(eq.cummax(), 1) - 1).min()
    return dict(anual=round((eq.iloc[-1] ** (1 / anios) - 1) * 100, 1), caida=round(caida * 100, 1))


def tramos(est, comp):
    a, b = pd.Timestamp(CFG["corte"]), pd.Timestamp(CFG["en_vivo"])
    x = est.index
    par = lambda f: dict(regla=medir(est[f]), mantener=medir(comp[f]))
    vivo = x > b
    total = lambda r: round(float((1 + r[vivo]).prod() - 1) * 100, 1)
    return dict(antes=par(x < a), reservado=par((x >= a) & (x <= b)),
                vivo=dict(dias=int(vivo.sum()), regla=total(est), mantener=total(comp)))


def cartera(ds):
    """Cartera realista: huecos iguales, efectivo al 0 % y prioridad a la mayor fuerza."""
    P = {k: pd.DataFrame({t: d[k] for t, d in ds.items()}).sort_index()
         for k in ("Open", "Low", "Close", "atr", "fuerza", "entrada", "salida")}
    o, l, a, m = (P[k].values.astype(float) for k in ("Open", "Low", "atr", "fuerza"))
    e, s = P["entrada"].eq(True).values, P["salida"].eq(True).values
    cf, idx, n = P["Close"].ffill().values, P["Close"].index, CFG["max_posiciones"]
    cc, cv = CFG["coste_compra_pct"] / 100, CFG["coste_venta_pct"] / 100
    caja, pos, pend, eq = 1.0, {}, set(), np.ones(len(idx))
    for t in range(1, len(idx)):
        pend |= {j for j in pos if s[t - 1, j]}
        for j in [j for j in pend if o[t, j] == o[t, j]]:
            caja += pos.pop(j)[0] * o[t, j] * (1 - cv)
            pend.discard(j)
        cand = sorted(np.flatnonzero(e[t - 1]), key=lambda j: -np.nan_to_num(m[t - 1, j], nan=-9))
        for j in cand:
            if len(pos) >= n or caja < eq[t - 1] / n * .5:
                break
            if j in pos or o[t, j] != o[t, j] or not a[t - 1, j] > 0:
                continue
            imp = min(eq[t - 1] / n, caja)
            caja -= imp
            pos[j] = (imp / (o[t, j] * (1 + cc)), o[t, j] - CFG["atr_stop"] * a[t - 1, j])
        for j in [j for j, p in pos.items() if l[t, j] <= p[1]]:
            q, st = pos.pop(j)
            caja += q * min(o[t, j], st) * (1 - cv)
            pend.discard(j)
        eq[t] = caja + sum(p[0] * cf[t, j] for j, p in pos.items())
    est = pd.Series(eq, idx).pct_change().fillna(0)
    media = P["Close"].rolling(CFG["media_larga"], min_periods=CFG["media_larga"] // 2).count() >= CFG["media_larga"] // 2
    comp = P["Close"].pct_change(fill_method=None).where(media).mean(axis=1).fillna(0)
    return est.iloc[260:], comp.iloc[260:]


def puntuar(ds):
    """Cinco condiciones por valor y día. La fuerza exige estar en el tercio más alto de la lista."""
    panel = lambda k: pd.DataFrame({t: d[k] for t, d in ds.items()}).sort_index()
    p = {k: panel("h_" + k).eq(True) for k in ("tendencia", "cruce", "maximo", "volumen")}
    p["fuerza"] = panel("fuerza").rank(axis=1, pct=True) > 2 / 3
    return p


def bajadas(ds):
    """Valores fuertes que bajan, por motivo. Solo informa: en el histórico no mejoró con claridad a la lista."""
    panel = lambda k: pd.DataFrame({t: d[k] for t, d in ds.items()}).sort_index()
    C, M = panel("Close").ffill(), panel("media")
    fuerte = panel("fuerza").rank(axis=1, pct=True).iloc[-1] > .5
    r5 = C.iloc[-1] / C.iloc[-6] - 1
    mercado = r5.median()
    cae = C.iloc[-1] / C.iloc[-60:].max() - 1
    venia = (C.iloc[-6] > M.iloc[-6]) & fuerte
    sana = (C.iloc[-1] > M.iloc[-1]) & panel("h_cruce").iloc[-1].eq(True) & fuerte
    res = {}
    for t in C:
        if venia[t] and mercado <= -.03 and r5[t] < 0 and r5[t] - mercado >= -.03: tipo = "mercado"
        elif venia[t] and mercado > -.03 and r5[t] - mercado <= -.07: tipo = "propia"
        elif sana[t] and -.15 <= cae[t] <= -.05: tipo = "retroceso"
        else: continue
        res[t] = dict(tipo=tipo, cae=round(cae[t] * 100, 1), r5=round(r5[t] * 100, 1), gira=bool(C[t].iloc[-1] > C[t].iloc[-2]))
    return res, round(mercado * 100, 1)


def metodo(ds):
    """Plantilla de tendencia de Minervini y entradas clásicas de las 3 últimas sesiones. Solo informa."""
    ult = max(d.index[-1] for d in ds.values())
    rs = pd.DataFrame({t: d.fuerza for t, d in ds.items()}).sort_index().rank(axis=1, pct=True)
    res = {}
    for t, d in ds.items():
        if d.index[-1] != ult:
            continue
        C, H, L = d.Close, d.High, d.Low
        m50, m150, m200 = (C.rolling(n).mean() for n in (50, 150, 200))
        mn, mx = C.rolling(250).min(), C.rolling(250).max()
        r = rs[t].reindex(d.index)
        cond = [C > m50, C > m150, C > m200, m150 > m200, m50 > m150, m200 > m200.shift(21), (C >= 1.3 * mn) & (C >= .75 * mx), r >= .7]
        base = cond[2] & cond[3] & cond[4] & cond[5] & cond[6] & cond[7]        # sin exigir precio sobre la media de 50
        plena = base & cond[0] & cond[1]
        dif = C.diff()
        sube, baja = wilder(dif.clip(lower=0), 2), wilder(-dif.clip(upper=0), 2)
        rango = (H - L) / C
        calma = rango.rolling(10).mean().shift() < .75 * rango.rolling(60).mean().shift()
        ent = dict(apoyo=base & ((L <= m50 * 1.01).rolling(3).max() == 1) & (C > m50) & (C > H.shift()),
                   breve=base & (100 * sube / (sube + baja) < 10),
                   calma=plena & (C >= C.rolling(50).max()) & calma & (d.Volume > 1.2 * d.Volume.rolling(50).mean().shift()),
                   maximo=d.entrada)
        hoy = {k: next((i for i in range(3) if bool(e.iloc[-1 - i])), None) for k, e in ent.items()}
        ap = ent["apoyo"] & ~ent["apoyo"].shift().rolling(10, min_periods=1).max().fillna(0).astype(bool)
        d["apoyo"] = ap
        res[t] = dict(l=[None if pd.isna(y) else round(float(y), 3 if C.iloc[-1] < 10 else 2) for y in m50.iloc[-260:]],
                      r=[i for i, y in enumerate(ap.iloc[-260:]) if y], t=[bool(c.iloc[-1]) for c in cond], e={k: i for k, i in hoy.items() if i is not None},
                      m50=round(float(m50.iloc[-1]), 3), mx=round(float(mx.iloc[-1]), 3))
    return res


# ---------- fundamentales
def evaluar(q):
    """Cinco comprobaciones sencillas. None = Yahoo no da el dato o no aplica al sector."""
    n = lambda k: q.get(k) if isinstance(q.get(k), (int, float)) and np.isfinite(q.get(k)) else None
    roe, mar, cre, deu, pe = (n(k) for k in ("returnOnEquity", "profitMargins", "revenueGrowth", "debtToEquity", "forwardPE"))
    sector = q.get("sector")
    tope = 150 if sector in ("Utilities", "Real Estate") else 100
    ok = dict(roe=None if roe is None else roe >= .10, margen=None if mar is None else mar >= .05,
              crece=None if cre is None else cre > 0,
              deuda=None if deu is None or sector == "Financial Services" else deu < tope,
              precio=None if pe is None else 0 < pe <= 20)
    hay = [x for x in ok.values() if x is not None]
    r = sum(hay) / len(hay) if hay else 0
    nota = None if len(hay) < 4 else "buenos" if r >= .75 else "regulares" if r >= .5 else "flojos"
    pct = lambda x: None if x is None else round(x * 100, 1)
    trim = n("mostRecentQuarter")
    return dict(ok=ok, nota=nota, roe=pct(roe), margen=pct(mar), crece=pct(cre), deuda=None if deu is None else round(deu),
                pe=None if pe is None else round(pe, 1), div=n("dividendYield"),
                trim=str(pd.Timestamp(trim, unit="s").date()) if trim else None)


def fscore(a, b, c):
    """F-Score de Piotroski con las dos últimas cuentas anuales. Devuelve puntos, comprobaciones con dato y fecha."""
    def fila(df, *ks):
        k = next((k for k in ks if k in df.index), None)
        return df.loc[k].astype(float) if k else pd.Series(np.nan, index=df.columns)
    x = pd.DataFrame(dict(ni=fila(a, "Net Income"), rev=fila(a, "Total Revenue"), gp=fila(a, "Gross Profit"), ta=fila(b, "Total Assets"),
                          ltd=fila(b, "Long Term Debt"), ca=fila(b, "Current Assets"), cl=fila(b, "Current Liabilities"),
                          sh=fila(b, "Ordinary Shares Number", "Share Issued"), cfo=fila(c, "Operating Cash Flow")))
    x = x[x.ta.notna() & x.ni.notna()].sort_index()
    if len(x) < 2 or (x.index[-1] - x.index[-2]).days > 400:
        return None
    p, n = x.iloc[-2], x.iloc[-1]
    q = lambda ok, *z: None if any(pd.isna(w) for w in z) else bool(ok)
    s = [q(n.ni > 0, n.ni), q(n.cfo > 0, n.cfo), q(n.ni / n.ta > p.ni / p.ta, n.ni, p.ni), q(n.cfo > n.ni, n.cfo, n.ni),
         q(n.ltd / n.ta <= p.ltd / p.ta, n.ltd, p.ltd), q(n.ca / n.cl > p.ca / p.cl, n.ca, n.cl, p.ca, p.cl), q(n.sh <= p.sh * 1.01, n.sh, p.sh),
         q(n.gp / n.rev > p.gp / p.rev, n.gp, n.rev, p.gp, p.rev), q(n.rev / n.ta > p.rev / p.ta, n.rev, p.rev)]
    hay = [z for z in s if z is not None]
    return dict(s=s, p=sum(hay), n=len(hay), f=str(x.index[-1].date())) if len(hay) >= 5 else None


def objetivo(q):
    """Precio objetivo de los analistas: [medio, mínimo, máximo, cuántos], en la moneda que enseña la app."""
    v = [q.get(k) for k in ("targetMeanPrice", "targetLowPrice", "targetHighPrice", "numberOfAnalystOpinions", "currentPrice")]
    if not all(isinstance(x, (int, float)) and np.isfinite(x) and x > 0 for x in v):
        return None
    m, a, b, n, p = v
    if q.get("currency") == "GBp":      # Londres va en peniques, aunque a veces Yahoo da el objetivo en libras
        p /= 100
        if m / p > 20:
            m, a, b = m / 100, a / 100, b / 100
    return [round(m, 3), round(a, 3), round(b, 3), int(n)] if .2 < m / p < 5 and a <= m <= b else None


def resultados(q):
    """Próxima presentación de resultados: [fecha, ¿es estimada?]. None si Yahoo no da una fecha futura."""
    ya = time.time() - 43200
    f = [q.get(k) for k in ("earningsTimestampStart", "earningsTimestamp", "earningsTimestampEnd")]
    f = [x for x in f if isinstance(x, (int, float)) and ya < x < ya + 200 * 86400]
    return [str(pd.Timestamp(min(f), unit="s").date()), bool(q.get("isEarningsDateEstimate"))] if f else None


def fundamentales(tickers):
    """Se renuevan cada 3 días. Si Yahoo falla, se conservan los últimos."""
    if DEMO:
        r = np.random.default_rng(5)
        return {t: evaluar(dict(returnOnEquity=r.uniform(0, .25), profitMargins=r.uniform(0, .2), revenueGrowth=r.uniform(-.1, .2),
                                debtToEquity=r.uniform(20, 180), forwardPE=r.uniform(8, 30), dividendYield=round(r.uniform(0, 6), 2),
                                sector="Industrials", mostRecentQuarter=1790726400)) | dict(fs=(lambda z: dict(s=z, p=sum(z), n=9, f="2025-12-31"))([bool(q) for q in r.uniform(0, 1, 9) > .35])) for t in tickers}
    import yfinance as yf
    f, t0, cuentas = DIR / "fundamentales.json", time.time(), 0
    guardado = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    hoy = pd.Timestamp(datetime.now(MADRID).date())
    for t in tickers:
        if t in guardado and "pdi" in guardado[t] and (hoy - pd.Timestamp(guardado[t]["dia"])).days < 3 or time.time() - t0 > 400:
            continue
        try:
            q = yf.Ticker(t).info
            if q.get("marketCap"):
                guardado[t] = {**{k: x for k, x in guardado.get(t, {}).items() if k in ("fs", "dfs")}, **evaluar(q), "obj": objetivo(q), "res": resultados(q), **proximo_div(q, hoy), "dia": str(hoy.date())}
        except Exception as e:
            print(f"fundamentales {t}: {type(e).__name__}")
    for t in guardado:          # las cuentas anuales cambian poco: se miran cada 20 días
        if "dfs" in guardado[t] and (hoy - pd.Timestamp(guardado[t]["dfs"])).days < 20 or cuentas >= 80 or time.time() - t0 > 700:
            continue
        cuentas += 1
        try:
            y = yf.Ticker(t)
            guardado[t].update(fs=fscore(y.income_stmt, y.balance_sheet, y.cashflow), dfs=str(hoy.date()))
        except Exception as e:
            print(f"cuentas {t}: {type(e).__name__}")
    f.write_text(json.dumps(guardado, ensure_ascii=False, indent=0), encoding="utf-8")
    return guardado


# ---------- análisis ----------
def ruptura(d):
    """La última ruptura del máximo anual (20 sesiones): lo que miran los manuales. Solo informa."""
    k = [i for i in range(len(d) - 20, len(d)) if d.nueva.iloc[i]]
    if not k:
        return None
    k, c = k[-1], d.Close
    previo = c.iloc[k - CFG["maximo_sesiones"]:k]
    nivel = float(previo.max())
    pausa = len(previo) - 1 - int(np.flatnonzero(previo.values == previo.max())[-1])      # sesiones seguidas sin superarlo
    vol = float(d.Volume.iloc[k] / d.Volume.iloc[k - 50:k].mean() - 1) * 100
    return dict(hace=len(d) - 1 - k, nivel=round(nivel, 3), pausa=pausa, vol=round(vol), lejos=round(float(c.iloc[-1] / nivel - 1) * 100, 1))


def analizar(ticker, nombre, df):
    if len(df) < CFG["maximo_sesiones"] + 60:
        raise ValueError(f"solo {len(df)} sesiones de histórico")
    completo = indicadores(df)
    d = completo.iloc[CFG["maximo_sesiones"] - 1:]     # ambos comparados desde que la regla puede operar
    est, ops = simular(d)
    comp = d.Close.pct_change().fillna(0)
    u, n = d.iloc[-1], d.iloc[-260:]
    dmax = float(u.Close / u.maximo - 1) * 100
    if u.entrada: estado = "señal"
    elif u.Close > u.media and dmax >= -CFG["cerca_pct"]: estado = "cerca"
    elif u.Close > u.media: estado = "tendencia"
    else: estado = "fuera"
    dec = 3 if u.Close < 10 else 2
    lista = lambda s: [None if pd.isna(x) else round(float(x), dec) for x in s]
    return dict(ticker=ticker, nombre=nombre, estado=estado, nueva=bool(u.nueva), sale=bool(u.salida), cruza=bool(u.salida and not d.salida.iloc[-2]),
                fecha=str(d.index[-1].date()), cierre=round(float(u.Close), 3),
                dia=round(float(u.Close / d.Close.iloc[-2] - 1) * 100, 2),
                dist=round(float(u.Close / u.media - 1) * 100, 1), dmax=round(dmax, 1),
                fuerza=None if pd.isna(u.fuerza) else round(float(u.fuerza) * 100, 1),
                stop=round(max(float(u.Close - CFG["atr_stop"] * u.atr), .001), 3),
                n_ops=len(ops), acierto=round(100 * np.mean([o[2] > 0 for o in ops])) if ops else None,
                rup=ruptura(completo), bt=tramos(est, comp), niv=nivel_hoy(completo), f=[str(x.date()) for x in n.index], c=lista(n.Close), m=lista(n.media),
                e=[i for i, x in enumerate(n.nueva) if x]), completo


def regla_cripto(c, btc):
    """Dentro si cierra en su máximo de 55 días con Bitcoin sobre su media de 200; fuera si pierde el mínimo de 20 días o Bitcoin su media.
    Elegida en la rama investigacion (criptos_reglas.py): recortó las caídas en 2017-2021 y en 2022-2026, también con otros plazos y costes.
    En criptos_oficio.py y criptos_stop.py se probó lo que más usan otros (banda de 20 semanas, varios plazos, stop móvil, cruce 50/200): nada mejoró de forma estable."""
    sobre = (btc > btc.rolling(200).mean()).reindex(c.index, method="ffill").fillna(False)
    est = pd.Series(np.nan, c.index)
    est[c >= c.rolling(55).max()] = 1
    est[c <= c.rolling(20).min()] = 0
    return (est.ffill().fillna(0) > 0) & sobre & c.rolling(200).mean().notna(), sobre


def en_dolares(t):
    return t.replace("-EUR", "-USD")


MUEVE_REF = .015      # con este movimiento medio al día o menos se pone la parte entera; igual que tamC() en la web


def cripto(df, nombre, ticker, btc=None):
    """Moneda, sus medias y la regla de cripto. La prueba cobra un 0,6 % por cambio."""
    c = df.Close
    m = c.rolling(CFG["media_larga"]).mean()
    if ticker.startswith("BTC"):
        btc = c
    q, sobre = regla_cripto(c, btc) if btc is not None else (c > c + 1, None)
    r = c.pct_change().fillna(0)
    # Tamaño fijado al entrar: menos cuanto más se mueve la moneda (criptos_tamano.py). Mejoró en los dos periodos y en las dos monedas
    peso = (MUEVE_REF / r.abs().rolling(90).mean()).clip(upper=1).where(q & ~q.shift(fill_value=False)).ffill().where(q, 0).shift().fillna(0)
    est = (1 + r * peso) * (1 - .006 * peso.diff().abs().fillna(0)) - 1

    def med(x):
        eq = (1 + x).cumprod()
        return dict(anual=round((eq.iloc[-1] ** (365.25 / len(x)) - 1) * 100, 1),
                    caida=round((eq / np.maximum(eq.cummax(), 1) - 1).min() * 100, 1))
    vale = m.notna()
    tramo = lambda f: dict(regla=med(est[f & vale]), mantener=med(r[f & vale])) if (f & vale).sum() > 200 else None
    signo = c > m
    cambio = signo.ne(signo.shift())
    n = df.index[-366:]
    p = float(c.iloc[-1])
    dec = 0 if p > 1000 else 2 if p > 10 else 4 if p > .1 else 6
    cor = None if btc is None or btc is c else round(float(r[-365:].corr(btc.pct_change().reindex(r.index[-365:]))), 2)
    ini = q.ne(q.shift())
    regla = None if btc is None else dict(on=bool(q.iloc[-1]), desde=str(c.index[ini][-1].date()), hace=int((c.index[-1] - c.index[ini][-1]).days), ent=round(float(c[ini].iloc[-1]), max(dec, 2)), btc=bool(sobre.iloc[-1]),
                                       bd=round(float(btc.iloc[-1] / btc.rolling(200).mean().iloc[-1] - 1) * 100, 1), max=round(float(c.iloc[-55:].max()), max(dec, 2)), min=round(float(c.iloc[-20:].min()), max(dec, 2)))
    m50 = c.rolling(50).mean()
    lista = lambda x, k: [None if pd.isna(y) else round(float(y), k) for y in x[n]]
    return dict(nombre=nombre, ticker=ticker, fecha=str(df.index[-1].date()), cierre=round(p, max(dec, 2)), mueve=round(float(r[-90:].abs().mean()) * 100, 1), cor=cor, r=regla,
                dia=round(float(c.iloc[-1] / c.iloc[-2] - 1) * 100, 2), dist=round(float(c.iloc[-1] / m.iloc[-1] - 1) * 100, 1),
                media=round(float(m.iloc[-1]), dec), desde=str(df.index[cambio][-1].date()), dmax=round(float(c.iloc[-1] / c.max() - 1) * 100, 1),
                f=[str(x.date()) for x in n], c=lista(c, dec), m=lista(m, dec), opo=dict(l=lista(m50, dec), r=[]), e=[], niv=dict(res=None, sop=None),
                bt=[[str(c.index[vale][0].year) + "-2020", tramo(c.index < "2021")], ["2021-" + str(c.index[-1].year), tramo(c.index >= "2021")]])


SERIES = {}          # cierres completos de cada cripto, para «Probar reglas»


def monedas(valores):
    """Todas las criptos, en euros y en dólares. Devuelve (monedas, fallos)."""
    sal, fallos, btc, btcu = [], [], None, None
    for i, v in enumerate(valores):
        t, nombre = v["ticker"].strip(), v["nombre"].strip()
        if v["grupo"].strip() != "Cripto":
            continue
        try:
            df = inventar(i) if DEMO else descargar(t, True)
            k = cripto(df, nombre, t, btc)
            SERIES[t] = df.Close
            btc = df.Close if t.startswith("BTC") else btc
            sal.append(k)
        except Exception as e:
            fallos.append(f"{nombre} ({t}): {e}")
            continue
        try:            # lo mismo en dólares, con su propia serie: medias, récord y regla no son una simple conversión
            dfu = df * (1.1 + .1 * np.sin(np.arange(len(df)) / 90)[:, None]) if DEMO else descargar(en_dolares(t), True)
            u = cripto(dfu, nombre, t, btcu)
            SERIES[en_dolares(t)] = dfu.Close
            btcu = dfu.Close if t.startswith("BTC") else btcu
            k["usd"] = {q: y for q, y in u.items() if q not in ("nombre", "ticker") and y != k[q]}
        except Exception as e:
            print(f"{nombre} en dólares: {e}")
    return sal, fallos


def renueva_criptos(ant, valores):
    """Las criptos cierran cada día a medianoche UTC, también en fin de semana. Si falta el último cierre, rehace solo su parte."""
    ayer = str((datetime.now(timezone.utc) - timedelta(days=1)).date())
    viejas = {k["ticker"]: k for k in ant.get("criptos", [])}
    if viejas and min(k["fecha"] for k in viejas.values()) >= ayer:
        return False
    nuevas, fallos = monedas(valores)
    print("CRIPTO recalculadas", len(nuevas), sorted({k["fecha"] for k in nuevas}), fallos)
    if not nuevas or not nuevas[0]["ticker"].startswith("BTC") or "usd" not in nuevas[0]:
        return False            # sin Bitcoin no hay regla: se queda lo anterior y se reintenta a la hora siguiente
    viejas.update({k["ticker"]: k for k in nuevas})
    orden = [v["ticker"].strip() for v in valores]
    ant["criptos"] = [viejas[t] for t in orden if t in viejas]
    ant["genc"] = datetime.now(MADRID).isoformat(timespec="minutes")
    return True


LAB_DESDE, LAB_STOPS = "2014-01-01", (3, 4, 5, 6)


def prueba_entradas(ds, indice):
    """Qué pasó con cada recomendación pasada de un mercado: compra en la apertura siguiente, vende bajo su media de 200 o en el stop.
    Cada fila: valor, tipo (0 ruptura, 1 rebote en la media de 50), fecha, pausa, índice sobre su media y, por cada stop, [resultado %, ventaja sobre la lista en esos días, días, abierta]."""
    P = pd.DataFrame({t: d.Close for t, d in ds.items()}).sort_index()
    lista = (1 + P.pct_change(fill_method=None).mean(axis=1).fillna(0)).cumprod()
    ix = (indice.Close > indice.Close.rolling(200).mean()) if indice is not None else None
    cc, cv, n, sal = CFG["coste_compra_pct"] / 100, CFG["coste_venta_pct"] / 100, CFG["maximo_sesiones"], []
    for t, d in ds.items():
        O, L, C, A, S, F = d.Open.values, d.Low.values, d.Close.values, d.atr.values, d.salida.values, d.index
        E = lista.reindex(F).values
        ev = [(int(k), 0) for k in np.flatnonzero(d.nueva.values)] + [(int(k), 1) for k in np.flatnonzero(d.apoyo.values)] if "apoyo" in d else [(int(k), 0) for k in np.flatnonzero(d.nueva.values)]
        for k, tipo in sorted(ev):
            if str(F[k].date()) < LAB_DESDE or k < n or k + 1 >= len(C) or not A[k] > 0:
                continue
            pausa = 0
            if tipo == 0:
                pv = C[k - n:k]
                pausa = len(pv) - 1 - int(np.flatnonzero(pv == pv.max())[-1])
                if C[k] / pv.max() > 1.05:       # ya lejos del nivel: la app no la enseña
                    continue
            res = []
            for a in LAB_STOPS:
                px, stop, fin, v = O[k + 1], O[k + 1] - a * A[k], len(C) - 1, None
                for i in range(k + 1, len(C)):
                    if i > k + 1 and S[i - 1]:
                        fin, v = i, O[i]
                        break
                    if L[i] <= stop:
                        fin, v = i, min(O[i], stop)
                        break
                r = ((v * (1 - cv) if v else C[-1]) / (px * (1 + cc)) - 1) * 100
                res.append([round(float(r), 1), round(float(r - (E[fin] / E[k] - 1) * 100), 1), int((F[fin] - F[k]).days), int(v is None)])
            b = ix[:F[k]].iloc[-1] if ix is not None and len(ix[:F[k]]) else True
            sal.append([t, tipo, str(F[k].date()), pausa, int(b), res])
    return sal


def serie_lab(c):
    """Cierres diarios seguidos de una cripto: [primer día, precios con 5 cifras]."""
    c = c[c.index >= "2015-01-01"].asfreq("D").ffill()
    return [str(c.index[0].date()), [float(f"{x:.5g}") for x in c]]


def escribe_lab(dss=None, idx=None):
    """Datos de «Probar reglas». Las criptos se renuevan cada día; las acciones, en el análisis completo."""
    f = DIR / "sitio/lab.json"
    try:
        lab = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        lab = {}
    if dss is not None:
        lab["acc"] = {m: prueba_entradas(ds, idx.get(m)) for m, ds in dss.items()}
    if SERIES:
        lab["cri"] = {t: serie_lab(c) for t, c in SERIES.items()}
    lab["hora"] = datetime.now(MADRID).isoformat(timespec="minutes")
    if DEMO:
        return lab
    f.write_text(json.dumps(lab, separators=(",", ":")), encoding="utf-8")
    print("LAB", {m: len(x) for m, x in lab.get("acc", {}).items()}, len(lab.get("cri", {})), f.stat().st_size // 1024, "KB")


LARGO = {}


def por_meses(c, salto=None):
    """Un cierre al mes: {d: primer mes, c: precios}. Con salto, empieza tras el último cambio imposible, que es un fallo del dato."""
    c = c.dropna()
    c = c[c > 0]
    c = c.groupby(c.index.to_period("M")).last()
    if salto and len(c) > 1:
        r = c / c.shift()
        malos = r.index[(r > salto) | (r < 1 / salto)]
        if len(malos):
            c = c[malos[-1]:]
    if len(c) < 14:
        return None
    c = c.reindex(pd.period_range(c.index[0], c.index[-1], freq="M")).ffill()
    return dict(d=str(c.index[0]), c=[float(f"{x:.4g}") if x < 1000 else round(float(x), 1) for x in c])


def escribe_max(tickers):
    """Cotización desde que hay datos, para el botón MÁX. Se renueva cada semana y la app la pide solo si se usa."""
    f, t0, hoy = DIR / "sitio/max.json", time.time(), datetime.now(MADRID).date()
    try:
        m = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        m = {}
    for t, c in LARGO.items():
        q = por_meses(c)
        if q:
            m[t] = dict(q, h=str(hoy))
    fallos = 0
    if not DEMO:
        import yfinance as yf
        for t in tickers:
            if t in m and (hoy - pd.Timestamp(m[t]["h"]).date()).days < 7 or time.time() - t0 > 240:
                continue
            try:
                tk = yf.Ticker(t)
                c = tk.history(period="max", interval="1mo", auto_adjust=False)["Close"]
                c.index = pd.DatetimeIndex([str(x.date()) for x in c.index])
                q = por_meses(c / (100 if (tk.history_metadata or {}).get("currency") == "GBp" else 1), None if t.startswith("^") else 40 if t.endswith(("-EUR", "-USD")) else 2.9)
                if q:
                    m[t] = dict(q, h=str(hoy))
            except Exception as e:
                fallos += 1
                print(f"histórico {t}: {type(e).__name__}")
    else:
        for i, t in enumerate(tickers):
            m[t] = dict(por_meses(inventar(i).Close if i % 9 else inventar(i).Close.iloc[-900:]), h=str(hoy))
        return m
    m = {t: q for t, q in m.items() if (hoy - pd.Timestamp(q["h"]).date()).days < 60}
    f.write_text(json.dumps(m, separators=(",", ":")), encoding="utf-8")
    print("MAX", len(m), "fallos", fallos, "segundos", round(time.time() - t0), f.stat().st_size // 1024, "KB")


def lee_productos():
    with open(DIR / "productos.csv", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="|", quoting=csv.QUOTE_NONE))


def sin_picos(c):
    """Quita precios sueltos imposibles: saltan más de un 12 % y al día siguiente vuelven a donde estaban."""
    r, v = c.pct_change(), c.shift(-1) / c.shift() - 1
    return c[~((r.abs() > .12) & (v.abs() < .04))]


def producto(p, c):
    """Fondo o ETF en euros. Las rentabilidades ya descuentan su comisión anual."""
    c = sin_picos(c)
    # Un índice no salta más de un 15 % en un día: si pasa, el histórico anterior no es fiable y se descarta
    if p["grupo"] not in ("metales", "materias") and not DEMO:
        malos = c.index[c.pct_change().abs() > .15]
        if len(malos) and len(c[malos[-1]:]) > 520:
            c = c[malos[-1]:]
    m, r, fin = c.rolling(CFG["media_larga"]).mean(), c.pct_change().fillna(0), c.index[-1]
    dec = 4 if c.iloc[-1] < 10 else 2
    def anual(n):
        a = c[:fin - pd.DateOffset(years=n)]
        return round(float((c.iloc[-1] / a.iloc[-1]) ** (1 / n) - 1) * 100, 1) if len(a) and (fin - a.index[-1]).days < 365 * n + 20 else None
    caida = c / c.cummax() - 1
    fondo = caida.idxmin()
    # Regla de comparación: dentro solo si el cierre anterior superó su media de 200, 0,2 % por cambio
    dentro = (c > m).astype(float).shift().fillna(0)
    est = (1 + r * dentro) * (1 - .002 * dentro.diff().abs().fillna(0)) - 1
    vale = m.notna()
    n, lista = c.index[-260:], lambda x: [None if pd.isna(y) else round(float(y), dec) for y in x[c.index[-260:]]]
    sem = c.resample("W-FRI").last().dropna().iloc[-522:]
    u = {k: p[k] for k in ("ticker", "nombre", "clase", "grupo", "isin", "indice")}
    return dict(u, ter=float(p["ter"]) if p["ter"] else None, des=[p["es"], p["en"]], mon="€", fecha=str(fin.date()), cierre=round(float(c.iloc[-1]), 4),
                dia=round(float(c.iloc[-1] / c.iloc[-2] - 1) * 100, 2), dist=round(float(c.iloc[-1] / m.iloc[-1] - 1) * 100, 1), desde=str(c.index[0].date()),
                a={k: anual(k) for k in (1, 3, 5, 10)}, vol=round(float(r.iloc[-252:].std() * 252 ** .5) * 100, 1), dmax=round(float(caida.iloc[-1]) * 100, 1),
                peor=[round(float(caida.min()) * 100, 1), str(fondo.date())],
                f=[str(x.date()) for x in n], c=lista(c), m=lista(m), opo=dict(l=lista(c.rolling(50).mean()), r=[]), e=[], niv=dict(res=None, sop=None),
                s=[str(sem.index[0].date()), [round(float(x), dec) for x in sem]], bt=dict(regla=medir(est[vale]), mantener=medir(r[vale])) if vale.sum() > 500 else None)


def empalma(c, series):
    """Histórico de otras cotizaciones cuando el propio viene mal. Manda la primera; las siguientes solo rellenan lo anterior."""
    ult, h = c.iloc[-1], series[0]
    propio = str(h.index[0].date())
    for s in series[1:]:
        antes = s[s.index < h.index[0]]
        if len(antes) and h.index[0] in s.index:
            h = pd.concat([antes * (h.iloc[0] / s[h.index[0]]), h])
    d = c.index[-1]
    if d not in h.index or abs(ult / h[d] - 1) > .03:
        raise ValueError("el histórico alternativo no cuadra con el precio")
    return h[:d] * (ult / h[d]), propio


def productos(fallos):
    res = []
    for i, p in enumerate(lee_productos()):
        try:
            if DEMO:
                c = inventar(900 + i).Close
            else:
                df = yf_historico(p["ticker"])
                if df.index[-1] < pd.Timestamp(datetime.now(MADRID).date()) - pd.Timedelta(days=12):
                    raise ValueError("precio parado desde " + str(df.index[-1].date()))
                c = df.Close
            propio = None
            if p.get("historico") and not DEMO:
                c, propio = empalma(c, [yf_historico(t).Close for t in p["historico"].split()])
            x = producto(p, c)
            LARGO[p["ticker"]] = c
            if DEMO and p["clase"] == "etf" and i % 4 == 0:
                inventa_div(p["ticker"], x["cierre"], 4)
            dv = dividendos(p["ticker"], x["cierre"], pd.Timestamp(datetime.now(MADRID).date()))
            if dv:
                x["dv"] = dv
            res.append(dict(x, **({"propio": propio} if propio else {})))
        except Exception as e:
            fallos.append(f"{p['nombre']}: {e}")
    return res


def yf_historico(t):
    import yfinance as yf
    for k in range(3):
        try:
            df = yf.Ticker(t).history(period="max", auto_adjust=True)
            apunta_div(t, df)
            df = df[df.Close > 0].dropna(subset=["Close"])
            df.index = pd.DatetimeIndex(df.index).tz_localize(None).normalize()
            df = df[~df.index.duplicated(keep="last")]
            ahora = datetime.now(MADRID)
            if ahora.hour < 18:
                df = df[df.index < pd.Timestamp(ahora.date())]
            if len(df) > 260:
                return df
        except Exception as e:
            print(f"{t}: {type(e).__name__}")
        time.sleep(4 * (k + 1))
    raise ValueError("sin histórico suficiente")


def resumen_indice(df, nombre, ticker):
    n, c = df.iloc[-260:], df.Close
    caida, hoy = c / c.cummax() - 1, c.index[-1]
    # Años completos: rentabilidad media anual. Nada si no hay histórico suficiente
    an = {a: round(((c.iloc[-1] / c[:hoy - pd.DateOffset(years=a)].iloc[-1]) ** (1 / a) - 1) * 100, 1) for a in (3, 5, 10) if c.index[0] <= hoy - pd.DateOffset(years=a)}
    return dict(nombre=nombre, t=ticker, desde=str(c.index[0].date()), an=an, peor=[round(float(caida.min()) * 100, 1), str(caida.idxmin().date())],
                max=[round(float(c.max()), 1), str(c.idxmax().date())], ahora=round(float(caida.iloc[-1]) * 100, 1),
                m=[None if pd.isna(x) else round(float(x), 1) for x in c.rolling(200).mean().iloc[-260:]],
                m50=[None if pd.isna(x) else round(float(x), 1) for x in c.rolling(50).mean().iloc[-260:]], fecha=str(n.index[-1].date()), cierre=round(float(n.Close.iloc[-1]), 1),
                dia=round(float(n.Close.iloc[-1] / n.Close.iloc[-2] - 1) * 100, 2),
                f=[str(x.date()) for x in n.index], c=[round(float(x), 1) for x in n.Close])


def montar_web(origen=DIR / "web", destino=DIR / "sitio"):
    montar.monta(origen, destino)


def comprime(o, cal):
    """Series largas en diferencias, que pesan mucho menos ya comprimidas. La app las deshace en desempaca() sin perder ni un decimal.
    {"~": [decimales, orden, n0, n1...]} son números; {"~f": k} es el calendario k de la tabla."""
    if isinstance(o, dict):
        return {k: comprime(v, cal) for k, v in o.items()}
    if not isinstance(o, list):
        return o
    if len(o) >= 40:
        if all(isinstance(x, str) and len(x) == 10 and x[4] == x[7] == "-" for x in o):
            t = tuple(o)
            return {"~f": cal.setdefault(t, len(cal))}
        if all(x is None or type(x) in (int, float) for x in o):
            dec = max((len(t.split(".")[1]) if "." in (t := repr(x)) and not t.endswith(".0") else 0 if "e" not in t else 99 for x in o if x is not None), default=0)
            if dec <= 8:
                op = []
                for orden in (1, 2):
                    a = b = 0
                    r = []
                    for x in o:
                        if x is None:
                            r.append(None)
                            continue
                        n = round(x * 10 ** dec)
                        r.append(n - a - (b if orden == 2 else 0))
                        a, b = n, n - a
                    op.append([dec, orden, *r])
                return {"~": min(op, key=lambda z: len(json.dumps(z, separators=(",", ":"))))}
    return [comprime(x, cal) for x in o]


def empaca(d):
    cal = {}
    r = comprime(d, cal)
    r["~cal"] = [[f[0]] + [(datetime.fromisoformat(b) - datetime.fromisoformat(a)).days for a, b in zip(f, f[1:])] for f in cal]
    return r


# Qué es cada activo: nombre, códigos, descripción, cuentas y dividendos. Va en activos.json; lo demás (precios, medias, señales) es el análisis
INFO = dict(filas=("nombre", "grupo", "sector", "mer", "isin", "des", "mon", "fund", "dv"),
            prods=("nombre", "clase", "grupo", "isin", "indice", "ter", "des", "mon"), criptos=("nombre",))


def separa(d):
    """Divide datos.json en (análisis, info de activos). La app los junta por ticker en une()."""
    info = {n: {x["ticker"]: {k: x[k] for k in ks if k in x} for x in d.get(n) or []} for n, ks in INFO.items()}
    return {**d, **{n: [{k: v for k, v in x.items() if k not in ks} for x in d.get(n) or []] for n, ks in INFO.items()}}, info


def sella(sitio=DIR / "sitio"):
    """Deja analisis.json y activos.json, que es lo que lee la app, y sus huellas (g, i) en version.json: lo que no cambia no se vuelve a descargar.
    datos.json lo lee este programa; datos2.json y datos.json, las versiones anteriores de la app."""
    d = json.loads((sitio / "datos.json").read_text(encoding="utf-8"))
    guarda = lambda f, o: (sitio / f).write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    ana, info = separa(d)
    guarda("datos2.json", empaca(d))
    guarda("analisis.json", empaca(ana))
    guarda("activos.json", info)
    f = sitio / "version.json"
    v = json.loads(f.read_text(encoding="utf-8"))
    v.update({k: hashlib.sha256((sitio / a).read_bytes()).hexdigest()[:12] for k, a in (("g", "datos.json"), ("i", "activos.json"))})
    f.write_text(json.dumps(v), encoding="utf-8")


def guardar_noticias(valores):
    if DEMO:
        f = datetime.now(MADRID).isoformat(timespec="minutes")
        ej = [("El BCE sube los tipos (titular inventado)", [], "tipos", 1), ("Iberdrola eleva su beneficio (titular inventado)", ["IBE.MC"], "resultados", 1),
              ("Nuevo arancel a la industria (titular inventado)", [], "aranceles", 0), ("Las Bolsas cierran con alzas (titular inventado)", [], "mercado", 0), ("Bitcoin pierde terreno (titular inventado)", [], "cripto", 0)]
        ei = ["ECB raises rates (made-up headline)", "Iberdrola profit rises (made-up headline)", "New tariff on industry (made-up headline)", "Stocks close higher (made-up headline)", "Bitcoin loses ground (made-up headline)"]
        fila = lambda t, x: dict(t=t, u="https://example.com", f=f, s="Demo", v=x[1], tema=x[2], d=x[3])
        return dict(hora=f, n=[fila(x[0], x) for x in ej], en=[fila(t, x) for t, x in zip(ei, ej)])
    try:
        import noticias
        n, fallos = noticias.recoger(valores)
        try:            # si el inglés falla, el español sale igual
            e, fe = noticias.recoger(valores, ing=True)
        except Exception as x:
            e, fe = [], [type(x).__name__]
        print(f"{len(n)} noticias", fallos, f"· en inglés {len(e)}", fe)
        return dict(hora=datetime.now(MADRID).isoformat(timespec="minutes"), n=n, en=e)
    except Exception as e:      # sin noticias, la app sigue funcionando
        print(f"::warning::Noticias: {type(e).__name__} {e}")
        return dict(hora=datetime.now(MADRID).isoformat(timespec="minutes"), n=[])


def escribe_noticias(valores):
    (DIR / "sitio/noticias.json").write_text(json.dumps(guardar_noticias(valores), ensure_ascii=False), encoding="utf-8")


def cambio_hist():
    """Cambio de cierre de los últimos 13 meses, para valorar la cartera en fechas pasadas. Si falla, la app no calcula esos periodos."""
    try:
        if DEMO:
            f = pd.bdate_range(end=datetime.now(MADRID).date(), periods=280)
            return dict(f=[str(x.date()) for x in f], **{"$": [round(1.07 + .03 * float(np.sin(k / 40)), 4) for k in range(280)], "£": [round(.84 + .01 * float(np.cos(k / 50)), 4) for k in range(280)]})
        import yfinance as yf
        s = {}
        for k, t in (("$", "EURUSD=X"), ("£", "EURGBP=X")):
            c = yf.Ticker(t).history(period="2y").Close.dropna()
            c.index = pd.DatetimeIndex([str(x.date()) for x in c.index])
            s[k] = c[~c.index.duplicated(keep="last")]
        d = pd.DataFrame(s).ffill().dropna().iloc[-285:]
        return dict(f=[str(x.date()) for x in d.index], **{k: [round(float(y), 5) for y in d[k]] for k in s})
    except Exception as e:
        print("AVISO: sin histórico de cambio", e)
        return None


def cambio():
    """Unidades de cada moneda por euro."""
    if DEMO:
        return {"€": 1, "$": 1.07, "£": .84}
    import yfinance as yf
    return {"€": 1, **{k: round(float(yf.Ticker(t).history(period="5d").Close.dropna().iloc[-1]), 5) for k, t in (("$", "EURUSD=X"), ("£", "EURGBP=X"))}}


SALTO, SALTO_CRIPTO = .35, .5


def isines():
    """{ticker: ISIN} de acciones y ETFs."""
    with open(DIR / "isin.csv", encoding="utf-8", newline="") as fh:
        r = {x["ticker"]: x["isin"] for x in csv.DictReader(fh)}
    r.update({p["ticker"]: p["isin"] for p in lee_productos() if p["clase"] == "etf" and p["isin"]})
    return r


def ultimos_cierres(datos):
    """{ticker: último cierre} de acciones, ETFs y criptos del análisis publicado."""
    c = {x["ticker"]: x["cierre"] for x in datos.get("filas", []) + datos.get("criptos", []) + datos.get("prods", []) if x.get("cierre")}
    c.update({en_dolares(k["ticker"]): k["usd"]["cierre"] for k in datos.get("criptos", []) if (k.get("usd") or {}).get("cierre")})
    return c


def precios_raros(p, cierres):
    """Tickers con un salto enorme frente al último cierre: error de la fuente o división de acciones. Se publican marcados."""
    r = []
    for t, (v, *_) in p.items():
        c = cierres.get(t)
        if not v > 0 or c and abs(v / c - 1) > (SALTO_CRIPTO if "-" in t and t.endswith(("-EUR", "-USD")) else SALTO):
            r.append(t)
    return r


def completo(filas, previo, minimo=.7):
    """¿Hay bastantes valores para sustituir el análisis publicado? Con menos del 70 % por mercado se deja el anterior."""
    n = lambda xs, m: sum(x.get("mer") == m for x in xs)
    ant = (previo or {}).get("filas") or []
    return [m for m in {x.get("mer") for x in ant} if n(filas, m) < minimo * n(ant, m)]


def escribe_precios(valores, moneda, cierres=None):
    """Últimos precios de la sesión, con retraso. No recalcula señales: esas usan cierres."""
    import yfinance as yf
    tks = [v["ticker"].strip() for v in valores] + [p["ticker"] for p in lee_productos() if p["clase"] == "etf"]
    tks += [en_dolares(t) for t in tks if t.endswith("-EUR")]
    try:
        df = yf.download(tks, period="1d", interval="5m", group_by="ticker", auto_adjust=False, progress=False, threads=4)
    except Exception as e:
        print(f"::warning::Yahoo: {type(e).__name__}")
        df = {}
    p, ses = {}, {}
    for t in tks:
        try:
            c = df[t]["Close"].dropna()
            k = 100 if moneda.get(t) == "£" else 1
            q = c.tz_convert(MADRID).resample("15min").last().ffill() / k
            ses[t] = [f"{q.index[0]:%H:%M}", [float(f"{x:.5g}") if x < 1000 else round(float(x), 1) for x in q]]
            h = c.index[-1].tz_convert(MADRID)
            p[t] = [round(float(c.iloc[-1]) / (100 if moneda.get(t) == "£" else 1), 5 if c.iloc[-1] < 10 else 3), f"{h:%Y-%m-%d}", f"{h:%H:%M}"]
        except (KeyError, IndexError):
            pass
    print(f"{len(p)} de {len(tks)} precios", list(p.items())[:3])
    fx = cambio()
    p, rar, s2 = fuente2.cruza(p, cierres or {}, precios_raros(p, cierres or {}), isines(), fx.get("$"))
    for t in s2 or []:      # la línea del día era de Yahoo: sin ella, la app dibuja la diaria
        ses.pop(t, None)
    # Sin Yahoo, con la segunda fuente basta para publicar los europeos: el resto sigue con su último cierre
    if len(p) < len(tks) * (.35 if s2 else .5):
        return False
    if rar:
        print("::warning::Precios por confirmar: " + ", ".join(rar))
    if len(rar) > max(5, len(p) * .1):      # tantos a la vez no es el mercado, es la fuente
        print("::warning::Demasiados precios raros: se deja lo publicado")
        return False
    hora = datetime.now(MADRID).isoformat(timespec="minutes")
    (DIR / "sitio/precios.json").write_text(json.dumps(dict(hora=hora, fx=fx, p=p, i=ses, raros=rar, s2=s2), separators=(",", ":")), encoding="utf-8")
    return True


def precios():
    with open(DIR / "valores.csv", encoding="utf-8-sig", newline="") as fh:
        valores = list(csv.DictReader(fh))
    montar_web()
    ant = json.loads((DIR / "sitio/datos.json").read_text(encoding="utf-8"))
    if not escribe_precios(valores, {x["ticker"]: x.get("mon", "€") for x in ant["filas"]}, ultimos_cierres(ant)):
        sys.exit("Faltan demasiados precios: no se publica nada")
    if renueva_criptos(ant, valores):
        (DIR / "sitio/datos.json").write_text(json.dumps(ant, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        escribe_lab()
    escribe_noticias(valores)
    sella()
    avisa_caidas(ant)


# ---------- qué toca en cada intento ----------
TURNOS = {"eu": (17, 30), "us": (21, 45)}      # hora UTC a partir de la que hay cierres definitivos, de lunes a viernes


def decide(previo, ahora, evento):
    """GitHub se salta intentos. Cada uno mira qué análisis falta y lo hace; si no falta ninguno, solo trae precios.
    Devuelve (turnos pendientes, desde qué día, apuntes para el siguiente)."""
    hechos = dict(previo.get("avisos") or {})
    pend, desde = [], None
    for t, (h, m) in TURNOS.items():
        d = ahora.replace(hour=h, minute=m, second=0, microsecond=0)
        while d > ahora or d.weekday() > 4:
            d -= timedelta(days=1)
        # sin apunte previo solo cuenta lo de las últimas dos horas: así no repite avisos viejos
        ult = datetime.fromisoformat(hechos.setdefault(t, (ahora - timedelta(hours=2)).isoformat()))
        if evento == "schedule" and d > ult:
            pend.append(t)
            desde = min(desde or d, d)
            hechos[t] = d.isoformat()
    return pend, str(desde.date()) if desde else "", hechos


def toca():
    """Lo llama el flujo de GitHub: deja en GITHUB_ENV lo que tiene que hacer este intento."""
    f = DIR / "sitio/datos.json"
    try:
        previo = json.loads(f.read_text(encoding="utf-8"))
        hay = bool(previo["filas"])
    except (OSError, ValueError, KeyError):
        previo, hay = {}, False
    pend, desde, hechos = decide(previo, datetime.now(timezone.utc), os.getenv("EVENTO", ""))
    solo = hay and (os.getenv("SOLO") == "1" or os.getenv("EVENTO") == "schedule" and not pend)
    print("TOCA", "precios" if solo else "análisis", pend, desde, hechos)
    with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as fh:
        fh.write(f"MODO={'precios' if solo else 'todo'}\nTURNO={' '.join(pend)}\nDESDE={desde}\nHECHOS={json.dumps(hechos)}\n")


# ---------- telegram (opcional) ----------
def telegram(texto):
    tok, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if DEMO or not (tok and chat):
        return False
    texto = texto[:3900] + "\n\n" + os.getenv("APP_URL", "")
    cuerpo = urllib.parse.urlencode({"chat_id": chat, "text": texto}).encode()
    try:
        urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/sendMessage", cuerpo, timeout=30).read()
        print("Telegram: mensaje enviado")
        return True
    except Exception as e:      # sin mostrar la URL: contiene el token
        print(f"::warning::Telegram ha fallado ({type(e).__name__} {getattr(e, 'code', '')})")
        return False


SECTOR = {"banca": "banca y seguros", "energia": "energía", "construccion": "construcción", "tecnologia": "tecnología y telecos", "consumo": "consumo",
          "industria": "industria y materiales", "salud": "salud", "turismo": "turismo y transporte", "inmobiliario": "inmobiliario"}


def avisa_caidas(datos):
    """Se mira en cada intento, con los precios recién bajados. sitio/caidas.json recuerda lo avisado y lo lee la portada. Si falla, todo lo demás sigue igual."""
    f, hoy = DIR / "sitio/caidas.json", datetime.now(MADRID).date()
    try:
        antes = json.loads(f.read_text(encoding="utf-8"))["av"] if f.exists() else []
        lee = lambda n: json.loads((DIR / "sitio" / n).read_text(encoding="utf-8"))
        nuevas = caidas.busca(datos, lee("precios.json"), lee("noticias.json"), CFG["caidas"], hoy, antes)
        # Si Telegram falla no se da por avisada: se reintenta en la próxima hora, mientras siga siendo reciente
        av = nuevas + antes
        pend = [a for a in av if not a.get("tg") and a["ses"] >= str(hoy - timedelta(days=1))]
        if pend and telegram("\n\n".join(caidas.texto(a, hoy, SECTOR) for a in pend)[:3400] + "\n\n" + caidas.PIE):
            for a in pend:
                a["tg"] = True
        f.write_text(json.dumps(dict(av=av[:20]), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print("CAIDAS nuevas", [(a["m"], a["ses"], a["dia"], a["dd"]) for a in nuevas], "recordadas", len(av))
    except Exception as e:
        print(f"::warning::Avisos de caídas: {type(e).__name__} {e}")


MERCADOS = {"es": "España", "us": "EE. UU.", "de": "Alemania", "uk": "Reino Unido"}


def es_ruptura(x):
    """Ruptura clara: supera su máximo anual tras 25 sesiones o más de pausa, hace poco y sin alejarse más de un 5 %. Igual que esRup() en web/js."""
    r = x["rup"]
    return bool(r) and r["hace"] <= 5 and r["pausa"] >= 25 and 0 < r["lejos"] <= 5 and x["dist"] >= 0


def aviso(m, nuevas, bajan):
    g = lambda x, v: f"{v:.3f}".replace(".", ",").rstrip("0").rstrip(",") + " " + x["mon"]
    p = [f"📍 {MERCADOS[m]}"]
    nuevas = sorted(nuevas, key=lambda x: -(x["fuerza"] or -999))
    for x in nuevas[:6]:
        p.append(f"🔔 {x['nombre']}: rompe su máximo de un año tras {x['rup']['pausa']} sesiones de pausa, en {g(x, x['cierre'])} · stop {g(x, x['stop'])}")
    if nuevas[6:]:
        p.append("🔔 También: " + ", ".join(x["nombre"] for x in nuevas[6:]))
    if bajan:
        p.append("⬇️ Cierran bajo su media: " + ", ".join(bajan) + ". Si tienes alguno por esta regla, toca vender en la próxima sesión.")
    return "\n".join(p)


# ---------- principal ----------
# ---------- prueba en vivo del semáforo ----------
VERSION_LUZ = 1        # súbela si cambian las condiciones: cada versión se mide por separado


def semaforo(fm, sen, hoy):
    """0 sin avisos, 1 revisa, 2 no encaja. Debe coincidir con juicio() de web/js."""
    osc = sorted(fm, key=lambda x: float(np.std(pd.Series(x["c"][-121:]).pct_change().dropna())))
    nerviosas = {x["ticker"] for i, x in enumerate(osc) if i >= len(osc) * .8}
    res = {}
    for x in fm:
        f, e, ev = x["fund"] or {}, (x["opo"] or {}).get("e") or {}, x["niv"].get("ev")
        fs, ok = f.get("fs"), [v for v in (f.get("ok") or {}).values() if v is not None]
        pts = ([fs["p"] / fs["n"]] if fs else []) + ([sum(ok) / len(ok)] if ok else [])
        rup = x["estado"] == "señal" or "maximo" in e or "calma" in e or bool(ev) and ev[0] == "ruptura"
        dias = (pd.Timestamp(f["res"][0]) - pd.Timestamp(hoy)).days if f.get("res") else -1
        nt = sum(map(bool, x["opo"]["t"])) if x["opo"] else None
        avisos = [0 <= dias <= 14, x["ticker"] in nerviosas, x["dist"] > 25, bool(x["baja"]) and not x["baja"]["gira"],
                  bool(ev) and ev[0] == "pierde", rup and bool(x["rup"]) and x["rup"]["lejos"] <= 0, rup and x["mer"] in CFG["sin_regla"],
                  nt is not None and nt <= 4, not pts or 30 * sum(pts) / len(pts) < 14.5, bool(sen) and sen["n"] <= 40]
        res[x["ticker"]] = 2 if x["dist"] < 0 else 1 if any(avisos) else 0
    return res


def apunta_luces(filas, mer, hoy):
    """Guarda el color de cada valor en su última sesión, una sola vez: lo ya apuntado no se corrige."""
    f = DIR / "semaforo.csv"
    hay = list(csv.DictReader(f.open(encoding="utf-8"))) if f.exists() else []
    vistos, nuevas = {(r["fecha"], r["mercado"]) for r in hay}, []
    for m, d in mer.items():
        fm = [x for x in filas if x["mer"] == m]
        if not fm or (d["ultima"], m) in vistos:
            continue
        luz = semaforo(fm, d.get("sen"), hoy)
        fm = [x for x in fm if x["fecha"] == d["ultima"]]
        nuevas.append(dict(fecha=d["ultima"], mercado=m, version=str(VERSION_LUZ), **{c: " ".join(x["ticker"] for x in fm if luz[x["ticker"]] == k) for k, c in enumerate(("verde", "ambar", "rojo"))}))
    if nuevas:
        with f.open("a", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, ["fecha", "mercado", "version", "verde", "ambar", "rojo"], lineterminator="\n")
            if not hay:
                w.writeheader()
            w.writerows(nuevas)
    return hay + nuevas


def mide_luces(hist, dss):
    """Qué hizo cada color desde la apertura siguiente: rentabilidad y peor caída a 1 y 3 meses."""
    hist = [r for r in hist if r["version"] == str(VERSION_LUZ)]
    if not hist:
        return None
    res = dict(desde=min(r["fecha"] for r in hist), ses=len({r["fecha"] for r in hist}), h={})
    for h in (21, 63):
        filas, fechas = [], set()
        for c in ("verde", "ambar", "rojo"):
            v = []
            for r in hist:
                for t in r[c].split():
                    d = dss.get(r["mercado"], {}).get(t)
                    if d is None:
                        continue
                    y = d[d.index > pd.Timestamp(r["fecha"])]
                    if len(y) >= h and y.Open.iloc[0] > 0:
                        y = y.iloc[:h]
                        v.append((y.Close.iloc[-1] / y.Open.iloc[0] - 1, y.Low.min() / y.Open.iloc[0] - 1))
                        fechas.add(r["fecha"])
            filas.append([len(v), *(round(float(np.mean([z[k] for z in v])) * 100, 1) for k in (0, 1))] if v else [0, None, None])
        if fechas:
            res["h"][h] = dict(fechas=len(fechas), filas=filas)
    return res


def main():
    with open(DIR / "valores.csv", encoding="utf-8-sig", newline="") as fh:
        valores = [v for v in csv.DictReader(fh) if v["ticker"].strip()]
    with open(DIR / "descripciones.csv", encoding="utf-8", newline="") as fh:
        des = {x[0]: x[1:] for x in csv.reader(fh, delimiter="|", quoting=csv.QUOTE_NONE)}
    # Código de cada acción. Revísalo si una empresa agrupa acciones o cambia de sede: el ISIN cambia
    with open(DIR / "isin.csv", encoding="utf-8", newline="") as fh:
        isin = {x["ticker"]: x["isin"] for x in csv.DictReader(fh)}
    idx, prev = {}, json.loads((DIR / "macro.json").read_text(encoding="utf-8"))
    filas, dss, mer = [], {}, {m: {} for m in MERCADOS}
    criptos, fallos = monedas(valores)
    for i, v in enumerate(valores):
        t, nombre, m = v["ticker"].strip(), v["nombre"].strip(), v["mercado"].strip()
        if v["grupo"].strip() == "Cripto":
            continue
        try:
            df = inventar(i) if DEMO else descargar(t, False, m)
            if t.startswith("^"):
                mer[m]["indice"], idx[m] = resumen_indice(df, nombre, t), df
                continue
            fila, d = analizar(t, nombre, df)
            dss.setdefault(m, {})[t] = d
            filas.append(dict(fila, grupo=v["grupo"].strip(), sector=v["sector"].strip(), mer=m, isin=isin.get(t), des=des.get(t),
                              mon={"us": "$", "uk": "£"}.get(m, "€") if DEMO else MONEDA[t]))
        except Exception as e:
            fallos.append(f"{nombre} ({t}): {e}")
    if "es" not in dss:
        telegram("⚠️ Vigía: hoy no se ha podido descargar ningún valor.")
        sys.exit("Sin datos:\n" + "\n".join(fallos))
    if not DEMO:
        try:
            previo = json.loads((DIR / "sitio/datos.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            previo = {}
        faltan = completo(filas, previo)
        if faltan and os.getenv("FORZAR") != "1":
            if datetime.now(MADRID).hour in (8, 19, 23):       # se reintenta cada hora: que no avise en todas
                telegram(f"⚠️ Vigía: faltan demasiados valores ({', '.join(sorted(faltan))}). Se queda publicado el análisis anterior.")
            sys.exit("Análisis incompleto, no se publica:\n" + "\n".join(fallos))
    hoy = datetime.now(MADRID)
    fund = fundamentales([x["ticker"] for x in filas])
    vivo = {m: dict(ipc=[prev[m]["ipc"][0], "2026-11"], tipo=[prev[m]["tipo"], "2026-12-23"]) for m in MERCADOS} if DEMO else macro.ultimos()
    for m, ds in dss.items():
        try:
            mer[m]["sen"] = macro.sentimiento(ds, idx[m])
        except Exception as e:      # la app sigue sin esta tarjeta
            print(f"::warning::Sentimiento {m}: {type(e).__name__}")
        mer[m]["mac"] = dict(prev[m], fecha=prev["fecha"], hoy=vivo[m])
    for m, ds in dss.items():       # la fuerza y las comparaciones son dentro de cada mercado
        fm = [x for x in filas if x["mer"] == m]
        ultima = max(x["fecha"] for x in fm)
        puntos, (baja, mov), opo = puntuar(ds), bajadas(ds), metodo(ds)
        cal = max((x["f"] for x in fm), key=lambda f: sum(f == y["f"] for y in fm))
        mer[m].update(ultima=ultima, mercado=mov, f=cal, **{"global": tramos(*cartera(ds))})
        for x in fm:
            al_dia = x["fecha"] == ultima
            x["baja"] = baja.get(x["ticker"]) if al_dia else None
            x["fund"] = fund.get(x["ticker"])
            if DEMO:
                k = filas.index(x)
                inventa_div(x["ticker"], x["cierre"], (1, 2, 4)[k % 3])
                if k % 5 == 4:
                    DIVID[x["ticker"]] = (DIVID[x["ticker"]][0].iloc[:0], DIVID[x["ticker"]][1])
                x["fund"].update(pdi=[str((hoy + timedelta(days=9 + k)).date()), None if k % 4 == 3 else round(x["cierre"] * .015, 3), None] if k % 2 == 0 and k % 5 != 4 else None, pay=30 + 13 * (k % 12))
            x["dv"] = dividendos(x["ticker"], x["cierre"], pd.Timestamp(hoy.date()))
            if x["fund"] and x["dv"]:       # el % de Yahoo no siempre cuadra con lo que se ha pagado
                x["fund"]["div"] = x["dv"]["r"]
            x["opo"] = opo.get(x["ticker"])
            x["hot"] = [k for k, p in puntos.items() if al_dia and p.at[pd.Timestamp(ultima), x["ticker"]]]
            if x["estado"] == "señal" and not al_dia:   # sin cotizar no puede dar señal con datos viejos
                x["estado"] = "tendencia"
            if x["f"] == cal:       # el calendario común se guarda una sola vez
                del x["f"]
    hist = [] if DEMO else apunta_luces(filas, {m: d for m, d in mer.items() if "ultima" in d}, hoy.date())
    prods = productos(fallos)
    ultima, global_ = mer["es"]["ultima"], {m: d.get("global") for m, d in mer.items()}
    datos = dict(demo=DEMO, generado=hoy.strftime("%d/%m/%Y %H:%M"), mer={m: d for m, d in mer.items() if "ultima" in d}, fx=cambio(), fxh=cambio_hist(),
                 cfg=CFG, filas=filas, fallos=fallos, criptos=criptos, prods=prods, vivo=mide_luces(hist, dss), avisos=json.loads(os.getenv("HECHOS") or "{}"), gen=hoy.isoformat(timespec="minutes"))
    if DEMO:
        ej = [dict(fecha=str(f.date()), mercado="es", version=str(VERSION_LUZ), **{c: " ".join(list(dss["es"])[k::3]) for k, c in enumerate(("verde", "ambar", "rojo"))}) for f in dss["es"]["SAN.MC"].index[-90:-1]]
        datos["vivo"] = mide_luces(ej, dss)
        for k, x in enumerate(filas):
            x["fund"]["obj"] = None if k % 9 == 8 else [round(x["cierre"] * z, 3) for z in (.9 + k % 7 / 20, .75, 1.35)] + [k % 30 + 1]
            x["fund"]["res"] = [str((hoy + timedelta(days=k % 60)).date()), k % 2 == 0] if k % 7 else None
        datos["noticias"] = guardar_noticias(valores)
        r, P, ses = np.random.default_rng(7), {}, {}
        for x in filas + criptos + [dict(k, **k["usd"], ticker=en_dolares(k["ticker"])) for k in criptos if "usd" in k] + [z for z in prods if z["clase"] == "etf"] + [d["indice"] for d in mer.values() if "indice" in d]:
            t, n = x.get("ticker") or x["t"], 35
            c = x["cierre"] * np.exp(np.append(np.cumsum(r.normal(0, .0015, n))[::-1], 0))
            P[t], ses[t] = [x["cierre"], x["fecha"], "17:30"], ["09:00", [round(float(y), 3) for y in c]]
        datos["lab"] = escribe_lab(dss, idx)
        datos["max"] = escribe_max([x["ticker"] for x in filas + criptos] + [en_dolares(k["ticker"]) for k in criptos] + [d["indice"]["t"] for d in mer.values() if "indice" in d])
        for x in filas + criptos + [dict(k["usd"], ticker=en_dolares(k["ticker"])) for k in criptos if "usd" in k] + [d["indice"] | {"ticker": d["indice"]["t"]} for d in mer.values() if "indice" in d]:      # que el dato inventado acabe en el precio de hoy
            z = datos["max"][x["ticker"]]
            z["c"] = [float(f"{y * x['cierre'] / z['c'][-1]:.4g}") for y in z["c"]]
        datos["precios"] = dict(hora=hoy.isoformat(timespec="minutes"), fx=cambio(), p=P, i=ses)
        dos = lambda a, b: [a + " (inventado)", b + " (made up)"]
        datos["caidas"] = dict(av=[dict(m=m, n=n, ses=str(hoy.date()), hora="12:15", precio=q, dia=d, peor=d - .5, dd=-8.2, por="dia", alza=z, es=[], en=[], tg=True, **({} if m == "cripto" else {"al": dict(bajan=40, n=47, sec=["banca", -4.6])}))
                                   for m, n, q, d, z in (("es", "IBEX 35", 9000, -3.4, True), ("cripto", "Bitcoin", 90000, -11.2, False))])
        datos["resumenes"] = dict(v=1, gen=hoy.isoformat(timespec="minutes"), datos=hoy.isoformat(timespec="minutes"), b={k: dict(
            t=dos(f"Titular de {k}", f"Headline for {k}"), r=dos("La Bolsa cerró casi plana tras una semana de subidas y con poco volumen por las fiestas", "Stocks closed almost flat after a week of gains, with thin holiday trading"),
            pq=[dict(x=dos("Tipos: suben y ayudan al margen de los bancos", "Rates: they rise and help bank margins"), fu=[["Demo", "https://example.com"]], ef=dict(banca=1, inmobiliario=-1)), dict(x=dos("Poco volumen por las fiestas", "Thin holiday trading"), fu=[])],
            vi=[dict(x=dos("Dato de inflación", "Inflation figure"), f=str((hoy + timedelta(days=2)).date())), dict(x=dos("Si aguanta el nivel de la semana pasada", "Whether last week's level holds"), f=None)]) for k in ("global", "macro", "es", "us", "uk", "de", "cripto")})
    js = json.dumps(datos, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    if not DEMO:
        try:
            t0 = time.time()
            escribe_lab(dss, idx)
            print("LAB segundos", round(time.time() - t0))
        except Exception as e:      # la app sigue con la prueba anterior
            print(f"::warning::Probar reglas: {type(e).__name__} {e}")
        try:
            escribe_max([d["indice"]["t"] for d in mer.values() if "indice" in d] + [x["ticker"] for x in filas] + [z for k in criptos for z in (k["ticker"], en_dolares(k["ticker"]))])
        except Exception as e:      # la app sigue con la prueba anterior
            print(f"::warning::Histórico largo: {type(e).__name__} {e}")
    if DEMO:
        html = montar.junta(DIR / "web").replace("/*DATOS*/null", js)
        (DIR / "demo.html").write_text(html.replace("url(letra/", "url(web/letra/"), encoding="utf-8")
    else:
        montar_web()
        (DIR / "sitio/datos.json").write_text(js, encoding="utf-8")
        escribe_noticias(valores)
        try:
            escribe_precios(valores, MONEDA, ultimos_cierres(datos))
        except Exception as e:      # el análisis se publica igual
            print(f"::warning::Precios: {type(e).__name__}")
        sella()
        avisa_caidas(datos)
        with open(DIR / "registro.csv", "a", encoding="utf-8") as fh:
            fh.write(f"{hoy:%Y-%m-%d %H:%M},{ultima},{len(filas)},{len(fallos)},"
                     f"{' '.join(x['ticker'] for x in filas if x['estado'] == 'señal')}\n")
    # Cada turno avisa de los mercados que acaban de cerrar. Reino Unido no: allí la regla falló en las pruebas
    turno = [m for t in os.getenv("TURNO", "").split() for m in {"eu": ["es", "de"], "us": ["us"]}[t]]
    desde = os.getenv("DESDE") or str(hoy.date())      # si el intento de anoche falló, avisa hoy de lo de ayer
    es_nueva = lambda x: x["estado"] == "señal" and x["nueva"] and es_ruptura(x) and x["fecha"] >= desde
    nuevas = [x for x in filas if es_nueva(x)]
    if os.getenv("EVENTO", "schedule") == "schedule":
        partes = []
        for m in turno:
            n = [x for x in nuevas if x["mer"] == m]
            b = [x["nombre"] for x in filas if x["mer"] == m and x["cruza"] and x["fecha"] >= desde]
            if n or b:
                partes.append(aviso(m, n, b))
        if partes:
            telegram("\n\n".join(partes) + "\n\nSon avisos de la regla, no órdenes. Mira la ficha antes de decidir.")
    elif os.getenv("PRUEBA"):
        telegram(f"✅ Vigía funciona: {len(filas)} valores, {len(nuevas)} señales nuevas.")
    for x in criptos:
        print("CRIPTO", {k: v for k, v in x.items() if k not in ("f", "c", "m", "opo")})
    if not DEMO:
        for n in json.loads((DIR / "sitio/noticias.json").read_text(encoding="utf-8"))["n"]:
            print("NOT", n["s"], "|", n["tema"], n["d"], n["v"], "|", n["t"])
    for m, d in datos["mer"].items():
        fm = [x for x in filas if x["mer"] == m]
        print("SENTIMIENTO", m, d.get("sen"), d["mac"]["hoy"])
        print("MERCADO", m, len(fm), d["ultima"], "fuera de calendario", sum("f" in x for x in fm), "índice", (d.get("indice") or {}).get("cierre"),
              "monedas", {x["mon"] for x in fm}, "sin fundamentales", sum(not (x["fund"] or {}).get("nota") for x in fm), "señales", sum(x["estado"] == "señal" for x in fm), d["global"])
    print("RUPTURAS", [(x["ticker"], x["rup"]) for x in filas if x["rup"]][:12], "retrocesos", sum(bool(x["baja"]) for x in filas))
    print("CIERRES COMPLETADOS", len(COMPLETADAS), COMPLETADAS[:8])
    rs = sorted((x["fund"]["res"][0], x["ticker"]) for x in filas if (x["fund"] or {}).get("res"))
    print("RESULTADOS", len(rs), rs[:12])
    print("INDICES", [(m, i["nombre"], i["cierre"], i["desde"], i["an"], i["peor"], i["max"], i["m"][-1]) for m, d in mer.items() if (i := d.get("indice"))])
    print("SEMAFORO", [(r["fecha"], r["mercado"], *(len(r[c].split()) for c in ("verde", "ambar", "rojo"))) for r in hist[-4:]], datos["vivo"])
    print("OBJETIVOS", sum(bool((x["fund"] or {}).get("obj")) for x in filas), [(x["ticker"], x["cierre"], x["mon"], x["fund"]["obj"]) for x in filas if (x["fund"] or {}).get("obj") and x["ticker"] in ("SAN.MC", "AAPL", "SHEL.L", "HSBA.L", "IHG.L", "SAP.DE")])
    print("PRODUCTOS", len(prods), *[(x["nombre"], x["fecha"], x["cierre"], x["ter"], x["a"], x["vol"], x["peor"], x["bt"]) for x in prods], sep="\n")
    print("CAMBIO HISTORICO", datos["fxh"] and (len(datos["fxh"]["f"]), datos["fxh"]["f"][0], datos["fxh"]["$"][0], datos["fxh"]["£"][0], datos["fxh"]["f"][-1], datos["fxh"]["$"][-1]))
    print("CAMBIO", datos["fx"], [(x["ticker"], x["cierre"], x["mon"]) for x in filas if x["ticker"] in ("IHG.L", "SHEL.L", "HSBA.L", "AAPL", "SAP.DE")])
    if not DEMO and (DIR / "sitio/precios.json").exists():
        p = json.loads((DIR / "sitio/precios.json").read_text(encoding="utf-8"))["p"]
        print("DESCUADRES", [(x["ticker"], x["cierre"], p[x["ticker"]]) for x in filas if x["ticker"] in p and abs(p[x["ticker"]][0] / x["cierre"] - 1) > .12])
    print(f"{len(filas)} valores, {len(nuevas)} señales, {len(fallos)} fallos", *fallos, global_,
          "Hot: " + ", ".join(f"{x['nombre']} {len(x['hot'])}/5 {x['estado']} {x['fuerza']}% dist {x['dist']}" for x in sorted(filas, key=lambda x: -(x["fuerza"] or -999)) if len(x["hot"]) >= 4 or x["estado"] == "señal"),
          "Niveles: " + ", ".join(f"{x['nombre']} {x['niv']['ev']} cierre {x['cierre']}" for x in filas if x["niv"]["ev"]),
          "Bajadas: " + ", ".join(f"{x['nombre']} {x['baja']} {(x['fund'] or {}).get('nota')}" for x in filas if x["baja"]),
          "Método: " + ", ".join(f"{x['nombre']} {sum(x['opo']['t'])}/8 {x['opo']['e']} F {((x['fund'] or {}).get('fs') or {}).get('p')} {(x['fund'] or {}).get('nota')}" for x in filas if x["opo"] and (all(x["opo"]["t"]) or x["opo"]["e"])),
          "Buenos: " + ", ".join(f"{x['nombre']} {x['estado']}" for x in filas if (x["fund"] or {}).get("nota") == "buenos"), sep="\n")


if __name__ == "__main__":
    montar_web(Path(sys.argv[2]), DIR / "sitio/pruebas") if "--pruebas" in sys.argv else toca() if "--toca" in sys.argv else precios() if "--precios" in sys.argv else main()
