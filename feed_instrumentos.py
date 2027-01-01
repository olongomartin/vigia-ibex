"""Instrument Data: qué es cada instrumento. La otra mitad de los datos, junto a Market Data (feed_precios.py).

El maestro, instrumentos/maestro.csv, se escribe a mano y manda: un instrumento por línea, con un id que no cambia nunca
(el ticker, el ISIN y la moneda sí pueden cambiar). Una vez al día se le añade lo que da la fuente y se publica en la rama
«instrumentos», con un solo commit: instrumentos.json e instrumentos.csv. Si la fuente falla, cada uno conserva lo último que se supo.
Aquí no va nada que dependa del precio: el PER, la rentabilidad por dividendo y el valor en bolsa se calculan al mostrarlos.

     python feed_instrumentos.py            lo que toque hoy, y publica
     python feed_instrumentos.py --ver      lo mismo, sin publicar
     python feed_instrumentos.py --listas   vuelve a escribir valores.csv, isin.csv, descripciones.csv, productos.csv y radar.csv, que salen del maestro
"""
import csv, io, json, re, sys, time
from datetime import datetime, timedelta
from pathlib import Path

import feed_precios
from feed_precios import MADRID, git

DIR = Path(__file__).parent
MAESTRO, RAMA, FICHERO, TABLA = "instrumentos/maestro.csv", "instrumentos", "instrumentos.json", "instrumentos.csv"
CAMPOS = "id ticker nombre tipo mercado moneda isin sector grupo ter indice historico es en".split()
TIPOS = {"accion", "fondo", "etf", "indice", "cripto"}
HACEN_FALTA = {"accion": "mercado moneda isin sector es en", "fondo": "moneda isin grupo indice es en", "etf": "moneda isin grupo indice es en", "indice": "mercado", "cripto": "moneda"}
SOLO_RADAR = {"fr", "it"}                            # mercados que están en Radar y no en Vigía: van aparte, en radar.csv
SOLO = ("nombre", "tipo", "mercado", "moneda", "isin", "sector", "grupo", "ter", "indice", "es", "en")
CUENTAS_DIAS, CUENTAS_MAX, TOPE = 20, 80, 1200      # días entre revisiones de las cuentas anuales, cuántas por pasada y segundos de pasada
VIEJO = 4                                           # días sin respuesta de la fuente para avisar


# ---------- maestro ----------
def lee_maestro(texto=None):
    t = texto if texto is not None else (DIR / MAESTRO).read_text(encoding="utf-8")
    return list(csv.DictReader(io.StringIO(t), delimiter="|", quoting=csv.QUOTE_NONE))


def isin_ok(i):
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}\d", i):
        return False
    d = "".join(str(int(c, 36)) for c in i)
    return sum(sum(divmod(int(c) * (1 + k % 2), 10)) for k, c in enumerate(reversed(d))) % 10 == 0


def controla(ms):
    """Errores que impiden publicar. Lista vacía si el maestro está bien."""
    e = []
    for k in ("id", "ticker", "isin"):       # la misma empresa puede cotizar en dos países, como Ferrovial: ahí el ISIN se repite
        vs = [m[k] + (f" ({m['mercado']})" if k == "isin" and m["tipo"] == "accion" else "") for m in ms if m[k]]
        e += [f"{k} repetido: {v}" for v in sorted({v for v in vs if vs.count(v) > 1})]
    for m in ms:
        q = m["ticker"] or m["id"]
        if None in m or None in m.values():
            e.append(f"{q}: la línea no tiene {len(CAMPOS)} campos")
            continue
        if not re.fullmatch(r"I\d{4}", m["id"]):
            e.append(f"{q}: id incorrecto")
        if m["tipo"] not in TIPOS:
            e.append(f"{q}: tipo desconocido")
            continue
        e += [f"{q}: falta {k}" for k in ("ticker nombre " + HACEN_FALTA[m["tipo"]]).split() if not m[k].strip()]
        if m["isin"] and not isin_ok(m["isin"]):
            e.append(f"{q}: ISIN incorrecto")
        if m["ter"] and not re.fullmatch(r"\d\.\d\d", m["ter"]):
            e.append(f"{q}: comisión incorrecta")
    return e


def listas(ms):
    """Las listas que aún leen Vigía y Market Data. Salen del maestro: no se tocan a mano. radar.csv es lo que Vigía no usa."""
    def hoja(sep, cab, filas):
        s = io.StringIO()
        w = csv.writer(s, delimiter=sep, lineterminator="\n", quoting=csv.QUOTE_NONE if sep == "|" else csv.QUOTE_MINIMAL)
        w.writerows([cab, *filas])
        return s.getvalue()
    rad, ms = [m for m in ms if m["mercado"] in SOLO_RADAR], [m for m in ms if m["mercado"] not in SOLO_RADAR]
    val, pro = [m for m in ms if m["tipo"] not in ("fondo", "etf")], [m for m in ms if m["tipo"] in ("fondo", "etf")]
    p = "ticker nombre clase grupo isin ter indice es en historico".split()
    return {"valores.csv": hoja(",", v := "ticker nombre grupo sector mercado".split(), [[m[k] for k in v] for m in val]),
            "isin.csv": hoja(",", ["ticker", "isin"], [[m["ticker"], m["isin"]] for m in val if m["isin"]]),
            "descripciones.csv": hoja("|", ["ticker", "es", "en"], [[m["ticker"], m["es"], m["en"]] for m in val if m["es"]]),
            "radar.csv": hoja(",", x := "ticker nombre tipo mercado moneda isin".split(), [[m[k] for k in x] for m in rad]),
            "productos.csv": hoja("|", p, [[m["tipo" if k == "clase" else k] for k in p] for m in pro])}


def escribe_listas(ms):
    for f, t in listas(ms).items():
        (DIR / f).write_text(t, encoding="utf-8", newline="")


def alta(p):
    """Añade un fondo o ETF (como los da incluir.py) al final del maestro, con el id siguiente, y rehace las listas."""
    ms = lee_maestro()
    n = {k: "" for k in CAMPOS} | {k: p[k] for k in CAMPOS if k in p} | dict(id=f"I{max(int(m['id'][1:]) for m in ms) + 1:04}", tipo=p["clase"], moneda="EUR")
    e = controla(ms + [n])
    if e or any(re.search(r"[|\r\n]", v) for v in n.values()):
        raise ValueError("; ".join(e) or "hay un carácter que no vale")
    with open(DIR / MAESTRO, "a", encoding="utf-8", newline="") as fh:
        fh.write("|".join(n[k] for k in CAMPOS) + "\n")
    escribe_listas(ms + [n])
    return n["id"]


# ---------- fuente ----------
num = lambda q, k: q.get(k) if isinstance(q.get(k), (int, float)) and q.get(k) == q.get(k) and abs(q.get(k)) != float("inf") else None
cif = lambda x, n=6: None if x is None else float(f"{x:.{n}g}")
dia_de = lambda s: str((datetime(1970, 1, 1) + timedelta(seconds=s)).date())


def de_empresa(q, hoy):
    """Lo que interesa de una empresa. Nada que lleve dentro el precio."""
    import cuentas
    import pandas as pd
    k = 100 if q.get("currency") == "GBp" else 1
    p, pe, cap = num(q, "currentPrice"), num(q, "forwardPE"), num(q, "marketCap")
    e = cuentas.evaluar(q)
    web = q.get("website") or ""
    return dict(largo=q.get("longName"), pais=q.get("country"), ciudad=q.get("city"), web=web if re.fullmatch(r"https?://[\w.\-/%~]+", web) else None,
                empleados=num(q, "fullTimeEmployees"), bolsa=q.get("fullExchangeName"), sy=q.get("sector"), mon="GBP" if k == 100 else q.get("currency"), monc=q.get("financialCurrency"),
                acciones=round(cap / (p / k)) if cap and p else None, bpa=cif(p / k / pe) if p and pe else None,     # beneficio por acción previsto
                roe=e["roe"], margen=e["margen"], crece=e["crece"], deuda=e["deuda"], trim=e["trim"],
                obj=cuentas.objetivo(q), res=cuentas.resultados(q), **cuentas.proximo_div(q, pd.Timestamp(hoy)))


def de_fondo(q, top=None, sec=None):
    """Lo que interesa de un fondo o ETF. top: [[ticker, nombre, peso]]; sec: {sector: peso}."""
    c = num(q, "netExpenseRatio")
    if c is None and num(q, "annualReportExpenseRatio") is not None:         # los fondos lo dan en tanto por uno
        c = num(q, "annualReportExpenseRatio") * 100
    ini = num(q, "fundInceptionDate")
    pc = lambda x: round(float(x) * 100, 2)
    top = [[str(t), str(n), pc(w)] for t, n, w in top or [] if w == w and 0 < w <= 1][:10]
    return dict(largo=q.get("longName"), gestora=q.get("fundFamily"), bolsa=q.get("fullExchangeName"), mon="GBP" if q.get("currency") == "GBp" else q.get("currency"),
                terf=round(c, 2) if c is not None and 0 < c < 5 else None, inicio=dia_de(ini) if ini else None,
                top=top or None, pesos={k: pc(w) for k, w in sorted((sec or {}).items(), key=lambda x: -x[1]) if w == w and w >= .001} or None)


def trae(m, hoy):
    """Lo que da la fuente de un instrumento. None si no contesta algo útil."""
    import yfinance as yf
    y = yf.Ticker(m["ticker"])
    q = y.info or {}
    if m["tipo"] == "accion":
        return de_empresa(q, hoy) if q.get("marketCap") or q.get("country") and q.get("longName") else None
    if not q.get("longName"):
        return None
    top = sec = None
    try:
        f = y.funds_data
        top, sec = f.top_holdings.reset_index().values.tolist(), f.sector_weightings
    except Exception:                                        # los de oro y materias primas no tienen cartera
        pass
    return de_fondo(q, top, sec)


def trae_cuentas(m):
    """F-Score con las cuentas de los dos últimos años."""
    import cuentas
    import yfinance as yf
    y = yf.Ticker(m["ticker"])
    return cuentas.fscore(y.income_stmt, y.balance_sheet, y.cashflow)


def trae_dividendos(ms, hoy):
    """{ticker: {t: pagado en 12 meses, u: últimos pagos, a: por año}}, en la moneda del precio."""
    import cuentas
    import pandas as pd
    import yfinance as yf
    r = {}
    df = yf.download([m["ticker"] for m in ms], period="7y", interval="1d", actions=True, auto_adjust=False, group_by="ticker", progress=False, threads=4)
    for m in ms:
        t = m["ticker"]
        try:
            d = df[t].dropna(subset=["Close"])
            k = 100 if m["moneda"] == "GBP" else 1
            cuentas.apunta_div(t, d, k)
            v = cuentas.dividendos(t, float(d.Close.iloc[-1]) / k, pd.Timestamp(hoy))
            if v:
                r[t] = {x: v[x] for x in ("t", "u", "a")}
        except (KeyError, IndexError):
            pass
    return r


# ---------- pasada ----------
def avisos(m, y, hoy):
    """Lo que conviene revisar, en claro. No impide publicar."""
    a, c = [], y.get("terf")
    pc = lambda x: f"{float(x):.2f} %".replace(".", ",")
    if m["tipo"] in ("fondo", "etf"):
        if not m["ter"]:
            a.append("Falta la comisión" + (f": la fuente dice {pc(c)}" if c is not None else ""))
        elif c is not None and abs(c - float(m["ter"])) >= .02:
            a.append(f"Comisión: aquí {pc(m['ter'])} y en la fuente {pc(c)}")
    if y.get("mon") and y["mon"] != m["moneda"]:
        a.append(f"Moneda: aquí {m['moneda']} y en la fuente {y['mon']}")
    if m["tipo"] in ("accion", "fondo", "etf"):
        if not y.get("dia"):
            a.append("La fuente no ha dado datos todavía")
        elif (datetime.fromisoformat(hoy) - datetime.fromisoformat(y["dia"])).days >= VIEJO:
            a.append(f"Sin datos nuevos desde el {datetime.fromisoformat(y['dia']):%d/%m/%Y}")
    return a


def pasada(ms, antes, ahora=None, trae=trae, cuentas=trae_cuentas, divs=trae_dividendos):
    """El fichero que se publica. Solo pregunta por lo que no se haya mirado hoy."""
    ahora, t0 = ahora or datetime.now(MADRID), time.time()
    hoy, A, r, n, fallos = f"{ahora:%Y-%m-%d}", (antes or {}).get("i") or {}, {}, 0, []
    Y = {m["ticker"]: dict((A.get(m["ticker"]) or {}).get("y") or {}) for m in ms}
    con = [m for m in ms if m["tipo"] in ("accion", "fondo", "etf")]
    toca = [m for m in con if Y[m["ticker"]].get("dia") != hoy]
    for m in toca:
        if time.time() - t0 > TOPE:
            break
        t = m["ticker"]
        try:
            y = trae(m, hoy)
        except Exception as e:
            y = None
            print(f"{t}: {type(e).__name__}")
        if y:
            # Lo que hoy no venga se queda como estaba, salvo lo que caduca
            Y[t] = {**{k: v for k, v in Y[t].items() if k not in ("res", "pdi")}, **{k: v for k, v in y.items() if v is not None}, "dia": hoy}
            n += 1
        else:
            fallos.append(t)
    emp = [m for m in toca if m["tipo"] == "accion"]
    if emp:
        try:
            for t, v in divs(emp, hoy).items():
                Y[t]["dv"] = v
        except Exception as e:
            print(f"::warning::Dividendos: {type(e).__name__}")
    pend = sorted((m for m in emp if Y[m["ticker"]].get("dia") == hoy), key=lambda m: Y[m["ticker"]].get("dfs") or "")
    for m in pend[:CUENTAS_MAX]:                             # las cuentas anuales cambian poco
        y = Y[m["ticker"]]
        if y.get("dfs") and (ahora.date() - datetime.fromisoformat(y["dfs"]).date()).days < CUENTAS_DIAS or time.time() - t0 > TOPE:
            break
        try:
            y["fs"], y["dfs"] = cuentas(m) or y.get("fs"), hoy
        except Exception as e:
            print(f"Cuentas de {m['ticker']}: {type(e).__name__}")
    for m in ms:
        t = m["ticker"]
        x = dict(id=m["id"], **{k: m[k] for k in SOLO if m[k]})
        if Y[t]:
            x["y"] = Y[t]
        av = avisos(m, Y[t], hoy)
        if av:
            x["av"] = av
        r[t] = x
    print(f"Instrumentos: {len(ms)}; preguntados {len(toca)}, con respuesta {n}, sin ella {fallos[:12]}")
    return dict(v=1, hora=ahora.isoformat(timespec="minutes"), i=r), len(toca), n


def tabla(o):
    """Lo principal en CSV español, para hojas de cálculo."""
    s = io.StringIO()
    w = csv.writer(s, delimiter=";", lineterminator="\r\n")
    c = lambda v: "" if v is None else str(v).replace(".", ",") if isinstance(v, float) else v
    w.writerow("id ticker nombre tipo mercado moneda isin sector grupo indice comision pais web empleados acciones bpa_previsto dividendo_12m proximos_resultados proximo_dividendo gestora actualizado".split())
    for t, x in o["i"].items():
        y = x.get("y") or {}
        w.writerow([x["id"], t, *[x.get(k, "") for k in ("nombre", "tipo", "mercado", "moneda", "isin", "sector", "grupo", "indice")], x.get("ter", "").replace(".", ","),
                    *[c(y.get(k)) for k in ("pais", "web", "empleados", "acciones", "bpa")], c((y.get("dv") or {}).get("t")), (y.get("res") or [""])[0], (y.get("pdi") or [""])[0], c(y.get("gestora")), y.get("dia", "")])
    return "\ufeff" + s.getvalue()


# ---------- publicar ----------
def publicado():
    try:
        git("fetch", "-q", "--depth=1", "origin", f"+{RAMA}:refs/remotes/origin/{RAMA}")
        o = json.loads(git("show", f"origin/{RAMA}:{FICHERO}"))
        return o if o.get("v") == 1 and o.get("i") else None
    except Exception:
        return None


def semilla():
    """La primera vez, las cuentas anuales que ya tenía Vigía: ahorra varios días de preguntas."""
    f = DIR / "fundamentales.json"
    d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    return dict(i={t: dict(y={k: x[k] for k in ("fs", "dfs") if x.get(k)}) for t, x in d.items() if x.get("fs")})


def publica(o):
    fs = {FICHERO: json.dumps(o, ensure_ascii=False, separators=(",", ":")), TABLA: tabla(o)}
    a = git("mktree", entra="".join(f"100644 blob {git('hash-object', '-w', '--stdin', entra=x)}\t{n}\n" for n, x in fs.items()))
    c = git("-c", "user.name=vigia", "-c", "user.email=actions@users.noreply.github.com", "commit-tree", a, "-m", f"Instrumentos {o['hora']}")
    git("push", "-q", "-f", "origin", f"{c}:refs/heads/{RAMA}")


def main():
    ms = lee_maestro()
    e = controla(ms)
    if e:
        sys.exit("El maestro tiene errores, no se publica:\n" + "\n".join(e))
    if "--listas" in sys.argv:
        return escribe_listas(ms)
    antes, ahora = publicado(), datetime.now(MADRID)
    o, toca, n = pasada(ms, antes or semilla(), ahora)
    if toca > 20 and n < toca * .5:
        sys.exit("La fuente no contesta bastante: sigue lo publicado")
    if not n and antes and o["i"] == antes["i"]:
        return print("Nada nuevo")
    if "--ver" not in sys.argv:
        publica(o)


if __name__ == "__main__":
    main()
