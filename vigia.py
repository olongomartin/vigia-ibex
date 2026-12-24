"""Vigía IBEX: calcula señales y backtest y prepara la web en sitio/. No envía órdenes.
Uso: python vigia.py          datos reales de Yahoo Finance
     python vigia.py --demo   precios inventados, sin conexión ni avisos"""
import csv, json, os, shutil, sys, time, urllib.parse, urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

DIR = Path(__file__).parent
CFG = json.loads((DIR / "config.json").read_text(encoding="utf-8"))
MADRID = ZoneInfo("Europe/Madrid")
DEMO = "--demo" in sys.argv


# ---------- datos ----------
def limpiar(df, ahora=None, cripto=False):
    """Quita huecos y la vela de hoy si la sesión aún no ha cerrado."""
    df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
    df = df[df.Volume > 0].copy()
    df.index = pd.DatetimeIndex(df.index).tz_localize(None).normalize()
    ahora = ahora or datetime.now(MADRID)
    if cripto or (ahora.hour, ahora.minute) < (18, 0):
        df = df[df.index < pd.Timestamp(ahora.date())]
    return df


def descargar(ticker, cripto=False):
    import yfinance as yf
    # Precios ajustados por dividendos y splits; el último cierre es el real.
    for intento in range(3):
        try:
            df = yf.Ticker(ticker).history(period=f"{CFG['anios_datos']}y", auto_adjust=True)
            if len(df):
                return limpiar(df, cripto=cripto)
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


# ---------- indicadores y reglas ----------
def wilder(s, n):
    return s.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def indicadores(df):
    d = df.copy()
    dif = d.Close.diff()
    sube, baja = wilder(dif.clip(lower=0), CFG["rsi_periodo"]), wilder(-dif.clip(upper=0), CFG["rsi_periodo"])
    d["rsi"] = 100 * sube / (sube + baja)
    d["media"] = d.Close.rolling(CFG["media_larga"]).mean()
    d["volm"] = d.Volume.rolling(CFG["volumen_media"]).mean().shift(1)
    previo = d.Close.shift()
    tr = pd.concat([d.High - d.Low, (d.High - previo).abs(), (d.Low - previo).abs()], axis=1).max(axis=1)
    d["atr"] = wilder(tr, CFG["atr_periodo"])
    ent = CFG["rsi_entrada"]
    d["entrada"] = (d.Close > d.media) & (d.rsi >= ent) & (d.rsi.shift() < ent) & (d.Volume > d.volm)
    d["salida"] = (d.rsi > CFG["rsi_salida"]) | (d.Close < d.media)
    return d


# ---------- backtest ----------
def simular(d):
    """Señal al cierre, ejecución en la apertura siguiente. Un hueco bajista
    ejecuta el stop en la apertura, no en el nivel teórico. Si una vela toca
    stop y objetivo, se supone que saltó antes el stop."""
    O, H, L, C = d.Open.values, d.High.values, d.Low.values, d.Close.values
    ent, sal, atr = d.entrada.values, d.salida.values, d.atr.values
    cc, cv = CFG["coste_compra_pct"] / 100, CFG["coste_venta_pct"] / 100
    ret, ops = np.zeros(len(d)), []
    dentro, stop, obj, px, t0 = False, 0.0, np.inf, 0.0, 0
    for t in range(1, len(d)):
        base, f = C[t - 1], 1.0
        if dentro and sal[t - 1]:
            f = O[t] / base * (1 - cv)
            ops.append((t0, t, O[t] * (1 - cv) / (px * (1 + cc)) - 1))
            dentro = False
        elif not dentro and ent[t - 1]:
            dentro, px, t0, base = True, O[t], t, O[t]
            stop, f = px - CFG["atr_stop"] * atr[t - 1], 1 / (1 + cc)
            obj = px + CFG["objetivo_r"] * (px - stop) if CFG["objetivo_r"] else np.inf
        if dentro:
            if L[t] <= stop or H[t] >= obj:
                s = min(O[t], stop) if L[t] <= stop else max(O[t], obj)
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


def tramos(est, comp, corte):
    antes, despues = est.index < corte, est.index >= corte
    return dict(antes=dict(regla=medir(est[antes]), mantener=medir(comp[antes])),
                reservado=dict(regla=medir(est[despues]), mantener=medir(comp[despues])))


# ---------- riesgo ----------
def plan(entrada, stop):
    """Por acción y con costes: pérdida si salta el stop y ganancia en el objetivo."""
    cc, cv = CFG["coste_compra_pct"] / 100, CFG["coste_venta_pct"] / 100
    r = CFG["objetivo_r"] or 2
    obj = entrada + r * (entrada - stop)
    pierde = entrada * (1 + cc) - stop * (1 - cv)
    gana = obj * (1 - cv) - entrada * (1 + cc)
    return dict(objetivo=obj, pierde=pierde, gana=gana, acierto_min=100 * pierde / (pierde + gana))


# ---------- análisis ----------
def analizar(ticker, nombre, df):
    if len(df) < CFG["media_larga"] + 60:
        raise ValueError(f"solo {len(df)} sesiones de histórico")
    d = indicadores(df)
    d = d.iloc[CFG["media_larga"] - 1:]     # ambos comparados desde que la regla puede operar
    est, ops = simular(d)
    comp = d.Close.pct_change().fillna(0)
    comp.iloc[1] = (1 + comp.iloc[1]) / (1 + CFG["coste_compra_pct"] / 100) - 1
    corte = pd.Timestamp(datetime.now(MADRID).date()) - pd.DateOffset(years=CFG["anios_reservados"])
    u, n = d.iloc[-1], d.iloc[-260:]
    if u.entrada: estado = "señal"
    elif u.Close > u.media and u.rsi < CFG["rsi_entrada"]: estado = "cerca"
    elif u.Close > u.media: estado = "tendencia"
    else: estado = "fuera"
    lista = lambda s, k=3: [None if pd.isna(x) else round(float(x), k) for x in s]
    fila = dict(ticker=ticker, nombre=nombre, estado=estado, fecha=str(d.index[-1].date()), sale=bool(u.salida),
                cierre=round(float(u.Close), 3), dia=round(float(u.Close / d.Close.iloc[-2] - 1) * 100, 2),
                rsi=round(float(u.rsi), 1), dist=round(float(u.Close / u.media - 1) * 100, 1),
                vol=round(float(u.Volume / u.volm), 2),
                stop=round(float(u.Close - CFG["atr_stop"] * u.atr), 3),
                n_ops=len(ops), acierto=round(100 * np.mean([o[2] > 0 for o in ops])) if ops else None,
                bt=tramos(est, comp, corte), f=[str(x.date()) for x in n.index],
                c=lista(n.Close), m=lista(n.media), r=lista(n.rsi, 1),
                e=[i for i, x in enumerate(n.entrada) if x])
    return fila, est, comp, corte


def cripto(df, nombre):
    """Solo seguimiento: posición frente a su media, sin señal de entrada."""
    c, m = df.Close.iloc[-1], df.Close.rolling(CFG["media_larga"]).mean().iloc[-1]
    return dict(nombre=nombre, fecha=str(df.index[-1].date()), cierre=round(float(c), 2),
                dia=round(float(c / df.Close.iloc[-2] - 1) * 100, 2), dist=round(float(c / m - 1) * 100, 1))


# ---------- telegram (opcional) ----------
def telegram(texto):
    tok, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if DEMO or not (tok and chat):
        return
    texto = texto[:3900] + "\n\n" + os.getenv("APP_URL", "")
    cuerpo = urllib.parse.urlencode({"chat_id": chat, "text": texto}).encode()
    try:
        urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/sendMessage", cuerpo, timeout=30).read()
    except Exception as e:      # sin mostrar la URL: contiene el token
        print(f"::warning::Telegram ha fallado ({type(e).__name__} {getattr(e, 'code', '')})")


def aviso(x):
    g = lambda v: f"{v:.3f}".replace(".", ",")
    p = plan(x["cierre"], x["stop"])
    return (f"🔔 {x['nombre']} ({x['ticker']})\nCierre {g(x['cierre'])} € · {x['fecha']}\n"
            f"RSI recupera {CFG['rsi_entrada']} (ahora {x['rsi']:.0f}), {x['dist']:+.1f}% sobre la media de "
            f"{CFG['media_larga']}, volumen ×{x['vol']:.1f}\nStop {g(x['stop'])} € · objetivo {g(p['objetivo'])} €\n"
            f"Por acción, con costes: pierdes {g(p['pierde'])} € o ganas {g(p['gana'])} €\n"
            f"Por cada 100 € que aceptes perder: {int(100 / p['pierde'])} acciones")


# ---------- principal ----------
def main():
    with open(DIR / "valores.csv", encoding="utf-8-sig", newline="") as fh:
        valores = [v for v in csv.DictReader(fh) if v["ticker"].strip()]
    filas, ests, comps, fallos, corte, btc = [], {}, {}, [], None, None
    for i, v in enumerate(valores):
        t, nombre, es_cripto = v["ticker"].strip(), v["nombre"].strip(), v["grupo"].strip() == "Cripto"
        try:
            df = inventar(i) if DEMO else descargar(t, es_cripto)
            if es_cripto:
                btc = cripto(df, nombre)
                continue
            fila, est, comp, corte = analizar(t, nombre, df)
            filas.append(dict(fila, grupo=v["grupo"].strip())); ests[t] = est; comps[t] = comp
        except Exception as e:
            fallos.append(f"{nombre} ({t}): {e}")
    if not filas:
        telegram("⚠️ Vigía IBEX: hoy no se ha podido descargar ningún valor.")
        sys.exit("Sin datos:\n" + "\n".join(fallos))
    # Cartera a partes iguales entre los valores disponibles cada día
    global_ = tramos(pd.DataFrame(ests).mean(axis=1), pd.DataFrame(comps).mean(axis=1), corte)
    hoy = datetime.now(MADRID)
    ultima = max(x["fecha"] for x in filas)
    for x in filas:             # un valor sin cotizar no puede dar señal con datos viejos
        if x["estado"] == "señal" and x["fecha"] != ultima:
            x["estado"] = "tendencia"
    datos = dict(demo=DEMO, generado=hoy.strftime("%d/%m/%Y %H:%M"), ultima=ultima, corte=str(corte.date()),
                 cfg=CFG, filas=filas, fallos=fallos, cripto=btc, **{"global": global_})
    js = json.dumps(datos, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    if DEMO:
        html = (DIR / "web/index.html").read_text(encoding="utf-8").replace("/*DATOS*/null", js)
        (DIR / "demo.html").write_text(html, encoding="utf-8")
    else:
        shutil.copytree(DIR / "web", DIR / "sitio", dirs_exist_ok=True)
        (DIR / "sitio/datos.json").write_text(js, encoding="utf-8")
        with open(DIR / "registro.csv", "a", encoding="utf-8") as fh:
            fh.write(f"{hoy:%Y-%m-%d %H:%M},{ultima},{len(filas)},{len(fallos)},"
                     f"{' '.join(x['ticker'] for x in filas if x['estado'] == 'señal')}\n")
    nuevas = [x for x in filas if x["estado"] == "señal" and x["fecha"] == str(hoy.date())]
    if nuevas and os.getenv("EVENTO", "schedule") == "schedule":
        telegram("\n\n".join(aviso(x) for x in nuevas))
    elif os.getenv("EVENTO") == "workflow_dispatch":
        telegram(f"✅ Vigía IBEX funciona: {len(filas)} valores, {len(nuevas)} señales de hoy.")
    print(f"{len(filas)} valores, {len(nuevas)} señales, {len(fallos)} fallos", *fallos, sep="\n")


if __name__ == "__main__":
    main()
