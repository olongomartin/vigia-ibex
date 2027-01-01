"""Feed de precios: pieza independiente. No calcula señales ni necesita el análisis; la app lo lee aparte.
Uso: python feed_precios.py             una pasada, y se publica en la rama «precios»
     python feed_precios.py --bucle     repite cada pocos minutos mientras haya bolsa (lo usa precios.yml)
     python feed_precios.py --ver       una pasada sin publicar
     python feed_precios.py --largo     diez años de velas diarias, en la rama «largo» (lo usa largo.yml, una vez por semana)
     python feed_precios.py --vigila    solo mira si se ha parado y, si es así, avisa (lo usa vigila.yml)

Qué publica (precios.json): hora de la pasada, cambio de divisas, y por cada valor [precio, día, hora].
Los fondos no tienen hora y llevan dos datos más, el valor anterior y su día, para saber cuánto variaron ese día.
«a» lleva, de lo que cotiza, el cierre de la sesión anterior y su día: con él se calcula la variación del día.
«b» lleva los cierres de hace 1 mes, 6 meses, fin del año pasado y 1 año, para calcular la variación de cada plazo; null si no hay.
Aparte, historico/<ticker>.json guarda dos años de cierres diarios {"t", "d": [días], "c": [cierres]}. Se renueva cada seis horas.
Lo que cotiza lleva además «o», «h» y «l» (apertura, máximo y mínimo) y, si lo hay, «v» (volumen); null los días que faltan.
precios.csv es lo mismo en formato español (punto y coma, coma decimal), para leerlo desde Google Sheets o Excel.
«pas» son las pasadas de las últimas 24 horas, en minutos desde 1970, y «falta», lo que no llegó en la última.
Cada valor conserva su último precio bueno con su fecha: si la fuente falla en uno, no se pierde ni se disfraza de nuevo."""
import csv, io, json, os, subprocess, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import fuente2

DIR = Path(__file__).parent
MADRID = ZoneInfo("Europe/Madrid")
RAMA, FICHERO, CATALOGO, HIST, TABLA = "precios", "precios.json", "catalogo.json", "historico", "precios.csv"
SALTO, SALTO_CRIPTO, SALTO_FONDO = .35, .5, .15     # más que esto en un paso es un fallo de la fuente hasta que se confirme
SIN_PENIQUES = {"CPG.L", "IHG.L"}                    # Londres cotiza en peniques, salvo estos, que van en dólares
DESDE = {"CPG.L": "2026-01-02"}                      # pasó de libras a dólares: antes de ese día, la fuente da los cierres en la moneda vieja
CADA, DURA = 12, 42                                 # minutos entre pasadas y lo que dura cada tanda
AVISA = 120                                         # minutos sin una pasada buena para darlo por avería
RENUEVA, GUARDA = 360, 731                          # minutos entre renovaciones del histórico y días que se guardan
RAMA_LARGO, ANIOS = "largo", 10                     # velas diarias para la mesa de análisis de Radar
CADUCA = 15                                         # días que se conserva el precio de un valor que ya no llega


# ---------- qué se pide ----------
def lee_productos():
    with open(DIR / "productos.csv", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="|", quoting=csv.QUOTE_NONE))


def lee_radar():
    """Lo que está en Radar y no en Vigía: las bolsas de París y Milán."""
    with open(DIR / "radar.csv", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def isines():
    """{ticker: ISIN} de acciones y ETFs."""
    with open(DIR / "isin.csv", encoding="utf-8", newline="") as fh:
        r = {x["ticker"]: x["isin"] for x in csv.DictReader(fh)}
    r.update({p["ticker"]: p["isin"] for p in lee_productos() if p["clase"] == "etf" and p["isin"]})
    r.update({x["ticker"]: x["isin"] for x in lee_radar() if x["isin"]})
    return r


def catalogo():
    """(tickers que cotizan durante el día, fondos)."""
    with open(DIR / "valores.csv", encoding="utf-8-sig", newline="") as fh:
        t = [v["ticker"].strip() for v in csv.DictReader(fh)]
    ps = lee_productos()
    t += [p["ticker"] for p in ps if p["clase"] == "etf"]
    return t + [x[:-4] + "-USD" for x in t if x.endswith("-EUR")] + [x["ticker"] for x in lee_radar()], [p["ticker"] for p in ps if p["clase"] == "fondo"]


def fichas():
    """Qué es cada ticker, para poder leer el feed sin la app: {ticker: [nombre, tipo, grupo, ISIN, moneda del precio]}."""
    ids, r = isines(), {}
    mon = lambda t: "USD" if t in SIN_PENIQUES or t.endswith("-USD") else "GBP" if t.endswith(".L") else "EUR" if t.endswith("-EUR") or "." in t else "USD"
    with open(DIR / "valores.csv", encoding="utf-8-sig", newline="") as fh:
        for v in csv.DictReader(fh):
            t = v["ticker"].strip()
            r[t] = [v["nombre"], "accion" if v["mercado"] else "cripto", v["mercado"], ids.get(t, ""), mon(t)]
            if t.startswith("^"):
                r[t] = [v["nombre"], "indice", "", "", "puntos"]
            if t.endswith("-EUR"):
                r[t[:-4] + "-USD"] = [v["nombre"], "cripto", "", "", "USD"]
    for p in lee_productos():
        r[p["ticker"]] = [p["nombre"], p["clase"], p["grupo"], p["isin"], mon(p["ticker"])]
    for x in lee_radar():
        r[x["ticker"]] = [x["nombre"], x["tipo"], "" if x["tipo"] == "indice" else x["mercado"], x["isin"], x["moneda"] or "puntos"]
    return r


# ---------- fuentes ----------
def trae_bolsa(tks):
    """({ticker: [precio, día, hora]}, {ticker: línea del día}). Con unos 15 minutos de retraso."""
    import yfinance as yf
    try:
        # Dos días: al abrir, y con el retraso, la fuente aún no tiene nada de hoy y con uno solo respondería vacío
        df = yf.download(tks, period="2d", interval="5m", group_by="ticker", auto_adjust=False, progress=False, threads=4)
    except Exception as e:
        print(f"::warning::Yahoo: {type(e).__name__}")
        return {}, {}
    p, ses = {}, {}
    for t in tks:
        try:
            c = df[t]["Close"].dropna()
            c = c / 100 if t.endswith(".L") and t not in SIN_PENIQUES else c
            c = c[c.index.date == c.index[-1].date()]        # la línea es solo de la última sesión
            q = c.tz_convert(MADRID).resample("15min").last().ffill()
            h, v = c.index[-1].tz_convert(MADRID), float(c.iloc[-1])
            p[t] = [round(v, 5 if v < 10 else 3), f"{h:%Y-%m-%d}", f"{h:%H:%M}"]
            ses[t] = [f"{q.index[0]:%H:%M}", [float(f"{x:.5g}") if x < 1000 else round(float(x), 1) for x in q]]
        except (KeyError, IndexError):
            pass
    return p, ses


def punto(meta):
    """(día, valor) de la ficha de Yahoo. Suele ir uno o dos días por delante de su histórico, y a veces por detrás."""
    try:
        h, v = meta["regularMarketTime"], float(meta["regularMarketPrice"])
        h = h.astimezone(MADRID) if hasattr(h, "astimezone") else datetime.fromtimestamp(h, timezone.utc).astimezone(MADRID)
        return (f"{h:%Y-%m-%d}", v) if v > 0 else None
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def valor_fondo(cierres, meta, hoy):
    """[valor, día, "", valor anterior, su día], con lo más nuevo entre el histórico y la ficha. cierres: [(día, valor)]."""
    d = {f: v for f, v in cierres if v > 0 and f <= hoy}
    x = punto(meta)
    if x and x[0] <= hoy and x[0] not in d:                  # el mismo día manda el histórico, que trae más decimales
        antes = [d[f] for f in sorted(d) if f < x[0]]
        if not antes or abs(x[1] / antes[-1] - 1) <= SALTO_FONDO:
            d[x[0]] = x[1]
    fs = sorted(d)
    return [round(d[fs[-1]], 5), fs[-1], "", *((round(d[fs[-2]], 5), fs[-2]) if len(fs) > 1 else (None, None))] if fs else None


def con_anterior(z, a):
    """La fuente se salta días en el histórico de los fondos: el valor anterior es el más reciente entre el suyo y lo que ya se publicó (a)."""
    if not a or a[1] > z[1]:
        return z
    v, f = (a[0], a[1]) if a[1] < z[1] else (a + [None, None])[3:5]
    return [*z[:3], v, f] if v and f and f > (z[4] or "") else z


def trae_fondos(tks):
    import yfinance as yf
    hoy = f"{datetime.now(MADRID):%Y-%m-%d}"

    def uno(t):
        for k in range(2):
            try:
                tk = yf.Ticker(t)
                c = tk.history(period="1mo", auto_adjust=False)
                c = c["Close"].dropna() if "Close" in c else []
                z = valor_fondo([(str(i.date()), float(v)) for i, v in c.items()] if len(c) else [], tk.history_metadata or {}, hoy)
                if z:
                    return t, z
            except Exception:
                pass
            time.sleep(1 + k)
        return t, None
    with ThreadPoolExecutor(4) as ex:
        return {t: z for t, z in ex.map(uno, tks) if z}


VEL = 2                                             # súbelo para que todos renueven su histórico en la próxima pasada
VELA = {}                                           # {ticker: {día: (apertura, máximo y mínimo entre el cierre, y volumen)}} de la última descarga


def guarda_velas(t, f):
    """Apunta apertura, máximo y mínimo en proporción al cierre: así valen aunque luego se corrija la escala. Los fondos no tienen."""
    r = {}
    for i, o, h, l, c, v in zip(f.index, f["Open"], f["High"], f["Low"], f["Close"], f["Volume"]):
        if c > 0 and l > 0 and l <= min(o, c) * 1.001 and h >= max(o, c) * .999:
            r[str(i.date())] = (o / c, max(h, o, c) / c, min(l, o, c) / c, int(v) if v > 0 else 0)
    if any(h > l for _, h, l, _ in r.values()):
        VELA[t] = r


def velas(t, x):
    """Las series de historico/<ticker>.json, con las velas de los días que se tienen."""
    k, r = VELA.get(t), dict(t=t, d=list(x), c=list(x.values()))
    if k:
        red = lambda v: round(v, 5 if v < 10 else 3)
        for j, n in enumerate("ohl"):
            r[n] = [red(k[f][j] * c) if f in k else None for f, c in x.items()]
        if any(z[3] for z in k.values()):
            r["v"] = [k[f][3] or None if f in k else None for f in x]
    return r


def trae_historia(tks, anios=2):
    """{ticker: {día: cierre}} de los últimos años, como los da la fuente: con las divisiones de acciones descontadas y sin los dividendos."""
    import yfinance as yf
    try:
        df = yf.download(tks, period=f"{anios}y", interval="1d", group_by="ticker", auto_adjust=False, progress=False, threads=4)
    except Exception as e:
        print(f"::warning::Histórico: {type(e).__name__}")
        return {}
    r = {}
    VELA.clear()
    for t in tks:
        try:
            guarda_velas(t, df[t].dropna(subset=["Open", "High", "Low", "Close"]))
        except (KeyError, TypeError, ValueError) as e:       # sin velas, el cierre sigue valiendo
            print(f"::warning::Velas de {t}: {type(e).__name__}")
        try:
            r[t] = {str(i.date()): float(v) / (100 if t.endswith(".L") and t not in SIN_PENIQUES else 1) for i, v in df[t]["Close"].dropna().items() if v > 0}
        except KeyError:
            pass
    return {t: h for t, h in r.items() if h}


def cambio():
    """Unidades de cada moneda por euro."""
    import yfinance as yf
    return {"€": 1, **{k: round(float(yf.Ticker(t).history(period="5d").Close.dropna().iloc[-1]), 5) for k, t in (("$", "EURUSD=X"), ("£", "EURGBP=X"))}}


# ---------- juntar y comprobar ----------
def peniques(p, ses, cierres):
    """Si un valor de Londres cambia de peniques a otra moneda (o al revés), se nota en que sale cien veces mayor o menor que su cierre."""
    for t in [t for t in p if t.endswith(".L") and cierres.get(t)]:
        k = next((k for k in (100, .01) if abs(p[t][0] * k / cierres[t] - 1) <= .2), None)
        if k:
            p[t] = [round(p[t][0] * k, 5), *p[t][1:]]
            if t in ses:
                ses[t] = [ses[t][0], [float(f"{x * k:.5g}") for x in ses[t][1]]]


def precios_raros(p, cierres):
    """Tickers con un salto enorme frente al último cierre: error de la fuente o división de acciones. Se publican marcados."""
    r = []
    for t, (v, *_) in p.items():
        c = cierres.get(t)
        if not v > 0 or c and abs(v / c - 1) > (SALTO_CRIPTO if t.endswith(("-EUR", "-USD")) else SALTO):
            r.append(t)
    return r


def junta(antes, p, ses, hoy):
    """Lo nuevo manda si no es más viejo que lo que ya había. Lo que falta se conserva con su fecha, hasta CADUCA días."""
    a, i = (antes or {}).get("p") or {}, (antes or {}).get("i") or {}
    lim = f"{datetime.fromisoformat(hoy) - timedelta(days=CADUCA):%Y-%m-%d}"
    P, S = {}, {}
    for t in {**a, **p}:
        n, v = p.get(t), a.get(t)
        viejo = not n or v and v[1] + v[2] > n[1] + n[2]
        z, s = (v, i.get(t)) if viejo else (n, ses.get(t))
        if z and z[1] >= lim:
            P[t] = z
            if s:
                S[t] = s
    return P, S


def pasada(antes=None, cierres=None, ahora=None, bolsa=trae_bolsa, fondos=trae_fondos, fx=cambio):
    """Una vuelta completa. None si ha llegado demasiado poco: entonces sigue valiendo lo publicado, con su hora."""
    ahora = ahora or datetime.now(MADRID)
    hoy, (tks, fs) = f"{ahora:%Y-%m-%d}", catalogo()
    cierres = {**{t: z[0] for t, z in ((antes or {}).get("p") or {}).items() if not cierres or t not in cierres}, **(cierres or {})}      # lo que no está en Vigía se compara con la pasada anterior
    p, ses = bolsa(tks)
    n = len(p)
    peniques(p, ses, cierres)
    try:
        fx = fx()
    except Exception as e:
        print(f"::warning::Divisas: {type(e).__name__}")
        fx = (antes or {}).get("fx")
        if not fx:
            return None
    p, rar, s2 = fuente2.cruza(p, cierres, precios_raros(p, cierres), isines(), fx.get("$"))
    for t in s2 or []:                                       # la línea del día era de Yahoo: sin ella, la app dibuja la diaria
        ses.pop(t, None)
    # Sin Yahoo, con la segunda fuente basta para los europeos: el resto conserva el suyo
    if len(p) < len(tks) * (.35 if s2 else .5):
        print(f"::warning::Solo {len(p)} de {len(tks)} precios: se deja lo publicado")
        return None
    if len(rar) > max(5, len(p) * .1):                       # tantos a la vez no es el mercado, es la fuente
        print("::warning::Demasiados precios raros: se deja lo publicado")
        return None
    if rar:
        print("::warning::Precios por confirmar: " + ", ".join(rar))
    f = {t: con_anterior(z, ((antes or {}).get("p") or {}).get(t)) for t, z in fondos(fs).items()}
    P, S = junta(antes, {**p, **f}, ses, hoy)
    P = {t: z for t, z in P.items() if t in set(tks) | set(fs)}
    de = [t for t in (antes or {}).get("s2") or [] if t in P and P[t] == antes["p"].get(t) and P[t] != p.get(t)]
    s2 = sorted({*(s2 or []), *de}) if s2 is not None or de else None      # un precio conservado sigue llevando su fuente
    dias = sorted(P[t][1] for t in fs if t in P)
    print(f"Precios {n}/{len(tks)}, fondos {len(f)}/{len(fs)} con valores del {dias[0] if dias else '-'} al {dias[-1] if dias else '-'}, conservados {len(set(P) - set(p) - set(f))}")
    m = int(ahora.timestamp() // 60)
    return dict(v=1, hora=ahora.isoformat(timespec="minutes"), fx=fx, p=P, i=S, raros=rar, s2=s2, falta=sorted(t for t in P if t not in p and t not in f),
                pas=[x for x in (antes or {}).get("pas") or [] if m - 1440 < x < m] + [m])


# ---------- histórico y variación del día ----------
def une(nuevo, viejo, px, hoy, guarda=GUARDA):
    """Cierres hasta ayer. Manda lo recién traído; lo guardado rellena los días que la fuente se salta, si sigue en la misma escala."""
    d = {f: v for f, v in nuevo.items() if f < hoy}
    if px and d:                                             # peniques o libras: el precio de ahora dice en qué viene
        k = next((k for k in (100, .01) if abs(d[max(d)] * k / px - 1) <= .2), 1)
        d = {f: v * k for f, v in d.items()}
    com = sorted(abs(viejo[f] / d[f] - 1) for f in d if f in viejo)
    if not d or com and com[len(com) // 2] <= .02:           # si no cuadran es que hubo una división de acciones: lo viejo no vale
        d = {**viejo, **d}
    fs = sorted(d)
    a = fs[0] if fs else None
    for f, b in zip(fs[1:], fs[2:]):                         # un pico de un solo día, tres veces mayor o menor que sus vecinos, es un error
        if min(d[f] / d[a], d[f] / d[b]) > 3 or max(d[f] / d[a], d[f] / d[b]) < 1 / 3:
            d.pop(f)
        else:
            a = f
    lim = f"{datetime.fromisoformat(hoy) - timedelta(days=guarda):%Y-%m-%d}"
    return {f: round(d[f], 5 if d[f] < 10 else 3) for f in fs if f in d and f >= lim}


def anteriores(o, antes, historia, nuevo):
    """{ticker: [cierre anterior, su día]}: el último cierre de antes del día del precio. historia(t) da {día: cierre}."""
    P, A, r = (antes or {}).get("p") or {}, (antes or {}).get("a") or {}, {}
    for t, z in o["p"].items():
        if not z[2]:                                         # los fondos ya llevan el suyo
            continue
        v = P.get(t)
        if not nuevo and v and v[1] == z[1] and t in A:
            r[t] = A[t]
            continue
        c = [(f, 1, x) for f, x in historia(t).items() if f < z[1]] + ([(v[1], 0, v[0])] if v and v[1] < z[1] else [])
        if v and v[1] == z[1] and t in A:
            c.append((A[t][1], 0, A[t][0]))
        if c:
            f, _, x = max(c)                                 # el mismo día, el cierre oficial manda sobre la última pasada
            r[t] = [x, f]
    return r


def bases(h, hoy):
    """Cierres de hace 1 mes, 6 meses, fin del año pasado y 1 año. El de cada fecha o el último de los diez días anteriores."""
    y, m, d = map(int, hoy.split("-"))
    def atras(n):
        k = y * 12 + m - 1 - n
        a, b = k // 12, k % 12 + 1
        return f"{a}-{b:02}-{min(d, 28 if b == 2 else 30 if b in (4, 6, 9, 11) else 31):02}"
    r = []
    for q in (atras(1), atras(6), f"{y - 1}-12-31", atras(12)):
        lim = f"{datetime.fromisoformat(q) - timedelta(days=10):%Y-%m-%d}"
        f = max((f for f in h if lim <= f <= q), default=None)
        r.append(h[f] if f else None)
    return r


def con_historia(o, antes, ahora=None, trae=trae_historia, lee=None):
    """Añade a la pasada la variación del día y, si toca, devuelve el histórico renovado: {ticker: {día: cierre}}; si no, None."""
    ahora, lee = ahora or datetime.now(MADRID), lee or lee_hist
    h, hist = None, (antes or {}).get("hist")
    if edad({"hora": hist}, ahora) >= RENUEVA or not (antes or {}).get("b") or antes.get("vel") != VEL or set(o["p"]) - set(antes.get("p") or {}):      # también si hay un activo nuevo
        n = trae(list(o["p"]))
        if len(n) >= len(o["p"]) * .7:
            h = {t: {f: v for f, v in une(n.get(t) or {}, lee(t), z[0], f"{ahora:%Y-%m-%d}").items() if f >= DESDE.get(t, "")} for t, z in o["p"].items()}
            hist = ahora.isoformat(timespec="minutes")
            print(f"Histórico: {len(n)}/{len(h)} activos, {sum(map(len, h.values()))} cierres")
        else:
            print(f"::warning::Histórico: solo {len(n)} de {len(o['p'])}, sigue el que había")
    o["b"] = {t: bases(x, f"{ahora:%Y-%m-%d}") for t, x in h.items() if x} if h else (antes or {}).get("b") or {}
    o["vel"] = VEL if h else (antes or {}).get("vel") or 0
    o["a"], o["hist"] = anteriores(o, antes, h.get if h else lee, bool(h)), hist
    return h


# ---------- tabla para hojas de cálculo ----------
def tabla(o, fi):
    """El feed en CSV español. Las mismas columnas que descarga la página."""
    n = lambda v, d=8: "" if v is None else (f"{v:.{d}f}".rstrip("0").rstrip(".") if d > 2 else f"{v:.{d}f}").replace(".", ",")
    s = io.StringIO()
    w = csv.writer(s, delimiter=";", lineterminator="\r\n")
    w.writerow("ticker nombre tipo grupo isin precio moneda dia hora variacion cierre_anterior dia_anterior por_confirmar actualizado fuente var_1_mes var_6_meses var_en_el_año var_1_año".split())
    for t, z in sorted(o["p"].items(), key=lambda x: (list(fi).index(x[0]) if x[0] in fi else 1e9, x[0])):
        f, raro = fi.get(t) or [t, "", "", "", ""], t in (o.get("raros") or [])
        a, d = (z[3:5] if len(z) > 4 else (o.get("a") or {}).get(t)) or (None, None)
        w.writerow([t, *f[:4], n(z[0]), f[4], z[1], z[2], n((z[0] / a - 1) * 100, 2) if a and d and not raro else "", n(a), d or "", "si" if raro else "", o["hora"],
                    "Sparcero" if t in (o.get("s2") or []) else "Yahoo Finance",
                    *[n((z[0] / x - 1) * 100, 2) if x and not raro else "" for x in (o.get("b") or {}).get(t) or [None] * 4]])
    return "\ufeff" + s.getvalue()


# ---------- publicar ----------
def git(*a, entra=None):
    return subprocess.run(["git", *a], input=entra, capture_output=True, encoding="utf-8", check=True, cwd=DIR).stdout.strip()


def publicado():
    """Lo último publicado, o None."""
    try:
        git("fetch", "-q", "--depth=1", "origin", f"+{RAMA}:refs/remotes/origin/{RAMA}")
        return json.loads(git("show", f"origin/{RAMA}:{FICHERO}"))
    except (subprocess.CalledProcessError, ValueError):
        return None


def lee_hist(t):
    """{día: cierre} de lo ya publicado."""
    try:
        x = json.loads(git("show", f"origin/{RAMA}:{HIST}/{t}.json"))
        return dict(zip(x["d"], x["c"]))
    except (subprocess.CalledProcessError, ValueError, KeyError):
        return {}


def publica(o, h=None):
    """La rama tiene siempre un solo commit: es un canal, no un historial de versiones. Sin histórico nuevo (h), se lleva tal cual el que había."""
    arbol = lambda fs: "".join(f"100644 blob {git('hash-object', '-w', '--stdin', entra=x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, separators=(',', ':')))}\t{n}\n" for n, x in fs.items())
    try:
        sub = git("mktree", entra=arbol({f"{t}.json": velas(t, x) for t, x in h.items() if x})) if h else git("rev-parse", "--verify", "-q", f"origin/{RAMA}:{HIST}")
    except subprocess.CalledProcessError:
        sub = ""
    fi = fichas()
    a = git("mktree", entra=arbol({CATALOGO: fi, FICHERO: o, TABLA: tabla(o, fi)}) + (f"040000 tree {sub}\t{HIST}\n" if sub else ""))
    c = git("-c", "user.name=vigia", "-c", "user.email=actions@users.noreply.github.com", "commit-tree", a, "-m", f"Precios {o['hora']}")
    git("push", "-q", "-f", "origin", f"{c}:refs/heads/{RAMA}")
    git("update-ref", f"refs/remotes/origin/{RAMA}", c)     # la siguiente vuelta de la tanda parte de aquí


def largo(trae=trae_historia, publica=True):
    """Diez años de velas de todo lo del feed, un fichero por activo con el formato de historico/. Radar le pega encima los dos últimos años."""
    o, hoy, fs, n = publicado(), f"{datetime.now(MADRID):%Y-%m-%d}", {}, 0
    tks = list(o["p"])
    for i in range(0, len(tks), 80):
        tanda = tks[i:i + 80]
        for t, h in trae(tanda, ANIOS).items():
            x = {f: v for f, v in une(h, {}, o["p"][t][0], hoy, ANIOS * 366).items() if f >= DESDE.get(t, "")}
            if len(x) > 30:
                fs[f"{t}.json"] = velas(t, x)
                n += len(x)
    print(f"Largo: {len(fs)}/{len(tks)} activos, {n} días")
    if len(fs) < len(tks) * .8:
        sys.exit("Han llegado pocos: sigue lo publicado")
    if publica:
        a = git("mktree", entra="".join(f"100644 blob {git('hash-object', '-w', '--stdin', entra=json.dumps(x, separators=(',', ':')))}\t{k}\n" for k, x in fs.items()))
        c = git("-c", "user.name=vigia", "-c", "user.email=actions@users.noreply.github.com", "commit-tree", a, "-m", f"Largo {hoy}")
        git("push", "-q", "-f", "origin", f"{c}:refs/heads/{RAMA_LARGO}")
    return fs


def cierres_web():
    """Últimos cierres del análisis publicado, para detectar saltos imposibles. Si no están, se compara con la pasada anterior."""
    try:
        d = json.loads(urllib.request.urlopen(os.environ["APP_URL"] + f"datos.json?t={int(time.time())}", timeout=30).read())
        c = {x["ticker"]: x["cierre"] for x in d.get("filas", []) + d.get("criptos", []) + d.get("prods", []) if x.get("cierre")}
        fi, S = fichas(), {"€": "EUR", "$": "USD", "£": "GBP"}
        mal = [x["ticker"] for x in d.get("filas", []) + d.get("prods", []) if x.get("mon") and x["ticker"] in fi and S.get(x["mon"]) != fi[x["ticker"]][4]]
        print("::warning::Moneda distinta en el catálogo y en el análisis: " + ", ".join(mal) if mal else "Monedas del catálogo: coinciden con el análisis")
        c.update({k["ticker"][:-4] + "-USD": k["usd"]["cierre"] for k in d.get("criptos", []) if (k.get("usd") or {}).get("cierre")})
        return c
    except Exception as e:
        print(f"Sin cierres del análisis ({type(e).__name__}): se compara con la pasada anterior")
        return None


def edad(o, ahora=None):
    """Minutos desde la última pasada."""
    try:
        return ((ahora or datetime.now(MADRID)) - datetime.fromisoformat(o["hora"])).total_seconds() / 60
    except (TypeError, KeyError, ValueError):
        return 1e9


def abierta(ahora):
    """¿Hay alguna bolsa abierta? De lunes a viernes, desde Europa hasta el cierre de EE. UU., con el retraso."""
    return ahora.weekday() < 5 and (8, 55) <= (ahora.hour, ahora.minute) <= (22, 25)


def telegram(texto):
    """True si se ha podido mandar. Sin las claves no hace nada."""
    k, c = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not k or not c:
        return False
    try:
        urllib.request.urlopen(f"https://api.telegram.org/bot{k}/sendMessage", urllib.parse.urlencode(dict(chat_id=c, text=texto)).encode(), timeout=30).read()
        return True
    except Exception as e:                                   # sin el texto del error: llevaría la clave
        print(f"Telegram: {type(e).__name__}")
        return False


def vigila():
    """¿Se ha parado? Avisa por Telegram y, si no está puesto, con un fallo, que GitHub manda por correo. Deja la marca PARADO para relanzarlo."""
    o = publicado()
    if not o:                                                # un corte suelto al leer no es una avería
        time.sleep(20)
        o = publicado()
    m = edad(o)
    if m <= AVISA:
        print(f"Bien: última pasada hace {m:.0f} min")
        return
    desde = f"{datetime.fromisoformat(o['hora']):%d/%m a las %H:%M}" if o else "nunca"
    t = f"Vigía: los precios no se actualizan desde el {desde}. Se ha pedido una pasada nueva. Si se repite, mira si el reloj de cron-job.org sigue activo."
    (DIR / "PARADO").write_text(t, encoding="utf-8")
    print("::error::" + t)
    if telegram(t):
        (DIR / "PARADO").write_text("avisado", encoding="utf-8")


def main():
    if "--vigila" in sys.argv:
        return vigila()
    if "--largo" in sys.argv:
        return largo()
    ver, bucle, t0 = "--ver" in sys.argv, "--bucle" in sys.argv, time.time()
    cie, antes, bien = cierres_web(), publicado(), False
    while True:
        if edad(antes) >= 5 or ver:
            o = pasada(antes, cie)
            h = con_historia(o, antes) if o else None
            if o and not ver:
                publica(o, h)
            bien, antes = bien or bool(o), o or antes
        else:
            bien = True
        if ver or not bucle or not abierta(datetime.now(MADRID)) or time.time() - t0 + CADA * 60 > DURA * 60:
            break
        time.sleep(CADA * 60)
    if not bien:                                             # un hueco suelto no es una avería: lo publicado sigue valiendo
        if AVISA < edad(antes) <= AVISA + 20:                # una sola vez por avería: cada fallo es un correo
            sys.exit("Llevamos horas sin precios suficientes")
        print("::warning::Pasada sin precios suficientes: sigue lo publicado")


if __name__ == "__main__":
    main()
