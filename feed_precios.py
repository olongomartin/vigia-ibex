"""Feed de precios: pieza independiente. No calcula señales ni necesita el análisis; la app lo lee aparte.
Uso: python feed_precios.py             una pasada, y se publica en la rama «precios»
     python feed_precios.py --bucle     repite cada pocos minutos mientras haya bolsa (lo usa precios.yml)
     python feed_precios.py --ver       una pasada sin publicar

Qué publica (precios.json): hora de la pasada, cambio de divisas, y por cada valor [precio, día, hora].
Los fondos no tienen hora y llevan dos datos más, el valor anterior y su día, para saber cuánto variaron ese día.
Cada valor conserva su último precio bueno con su fecha: si la fuente falla en uno, no se pierde ni se disfraza de nuevo."""
import csv, json, os, subprocess, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import fuente2

DIR = Path(__file__).parent
MADRID = ZoneInfo("Europe/Madrid")
RAMA, FICHERO, CATALOGO = "precios", "precios.json", "catalogo.json"
SALTO, SALTO_CRIPTO, SALTO_FONDO = .35, .5, .15     # más que esto en un paso es un fallo de la fuente hasta que se confirme
SIN_PENIQUES = {"CPG.L", "IHG.L"}                    # Londres cotiza en peniques, salvo estos, que van en dólares
CADA, DURA = 12, 42                                 # minutos entre pasadas y lo que dura cada tanda
AVISA = 180                                         # minutos sin una pasada buena para darlo por avería
CADUCA = 15                                         # días que se conserva el precio de un valor que ya no llega


# ---------- qué se pide ----------
def lee_productos():
    with open(DIR / "productos.csv", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="|", quoting=csv.QUOTE_NONE))


def isines():
    """{ticker: ISIN} de acciones y ETFs."""
    with open(DIR / "isin.csv", encoding="utf-8", newline="") as fh:
        r = {x["ticker"]: x["isin"] for x in csv.DictReader(fh)}
    r.update({p["ticker"]: p["isin"] for p in lee_productos() if p["clase"] == "etf" and p["isin"]})
    return r


def catalogo():
    """(tickers que cotizan durante el día, fondos)."""
    with open(DIR / "valores.csv", encoding="utf-8-sig", newline="") as fh:
        t = [v["ticker"].strip() for v in csv.DictReader(fh)]
    ps = lee_productos()
    t += [p["ticker"] for p in ps if p["clase"] == "etf"]
    return t + [x[:-4] + "-USD" for x in t if x.endswith("-EUR")], [p["ticker"] for p in ps if p["clase"] == "fondo"]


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
    cierres = cierres or {t: z[0] for t, z in ((antes or {}).get("p") or {}).items()}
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
    return dict(v=1, hora=ahora.isoformat(timespec="minutes"), fx=fx, p=P, i=S, raros=rar, s2=s2)


# ---------- publicar ----------
def git(*a, entra=None):
    return subprocess.run(["git", *a], input=entra, capture_output=True, text=True, check=True, cwd=DIR).stdout.strip()


def publicado():
    """Lo último publicado, o None."""
    try:
        git("fetch", "-q", "--depth=1", "origin", f"+{RAMA}:refs/remotes/origin/{RAMA}")
        return json.loads(git("show", f"origin/{RAMA}:{FICHERO}"))
    except (subprocess.CalledProcessError, ValueError):
        return None


def publica(o):
    """La rama tiene siempre un solo commit: es un canal, no un historial."""
    fs = {CATALOGO: fichas(), FICHERO: o}
    a = git("mktree", entra="".join(f"100644 blob {git('hash-object', '-w', '--stdin', entra=json.dumps(x, ensure_ascii=False, separators=(',', ':')))}\t{n}\n" for n, x in fs.items()))
    c = git("-c", "user.name=vigia", "-c", "user.email=actions@users.noreply.github.com", "commit-tree", a, "-m", f"Precios {o['hora']}")
    git("push", "-q", "-f", "origin", f"{c}:refs/heads/{RAMA}")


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


def main():
    ver, bucle, t0 = "--ver" in sys.argv, "--bucle" in sys.argv, time.time()
    cie, antes, bien = cierres_web(), publicado(), False
    while True:
        if edad(antes) >= 5 or ver:
            o = pasada(antes, cie)
            if o and not ver:
                publica(o)
            bien, antes = bien or bool(o), o or antes
        else:
            bien = True
        if ver or not bucle or not abierta(datetime.now(MADRID)) or time.time() - t0 + CADA * 60 > DURA * 60:
            break
        time.sleep(CADA * 60)
    if not bien:                                             # un hueco suelto no es una avería: lo publicado sigue valiendo
        if edad(antes) > AVISA:
            sys.exit("Llevamos horas sin precios suficientes")
        print("::warning::Pasada sin precios suficientes: sigue lo publicado")


if __name__ == "__main__":
    main()
