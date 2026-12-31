"""Resúmenes de mercado que escribe Claude y lee la app.

  python3 resumen.py --entrada             (GitHub) junta en sitio/entrada.json lo justo para escribirlos
  python3 resumen.py --leer                (Claude) muestra la última entrada, de la rama «datos»
  python3 resumen.py --comprobar FICHERO   (Claude) revisa el resumen sin publicarlo
  python3 resumen.py --publicar FICHERO    (Claude) lo revisa y lo sube a la rama «resumenes», de donde lo lee la app
                                           El primero de cada mañana laborable pide además a GitHub que lo mande por Telegram
  python3 resumen.py --telegram            (GitHub, resumen.yml) manda la versión corta del resumen de hoy

Es público: nunca lleva posiciones, importes ni favoritos de nadie. Formato del fichero (todo texto va en [español, inglés]):
{"b": {"global": B, "macro": B, "es": B, "us": B, "uk": B, "de": B, "cripto": B}}
B = {"t": [es, en],                          titular, hasta 80 letras
     "r": [es, en],                          qué ha pasado, hasta 330 letras
     "pq": [{"x": [es, en], "fu": [[medio, enlace https]]}],        por qué: de 1 a 3; sin fuente, "fu": [] y la app lo marca como interpretación
     "vi": [{"x": [es, en], "f": "AAAA-MM-DD" o null}]}             qué vigilar: de 1 a 3
En «macro» (geopolítica, guerras, petróleo, tipos, inflación, comercio), «pq» lleva de 3 a 5 claves, una por tema: qué pasa y cómo puede afectar a los mercados.
Cada una lleva además "ef": {clave: 1 o -1}, a quién suele favorecer (1) o perjudicar (-1). La clave es un sector (banca, energia, construccion, tecnologia,
inmobiliario, consumo, industria, salud, turismo), «cripto» o el ticker de un valor de valores.csv, que manda sobre su sector. Solo efectos directos y conocidos;
si no los hay, {}. En «energia» están juntas petroleras y eléctricas: para el petróleo usa tickers (REP.MC, SHEL.L, BP.L, XOM, CVX). La app lo cruza en el móvil con la cartera
"""
import csv, json, os, re, subprocess, sys, urllib.parse, urllib.request
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

DIR, MADRID = Path(__file__).parent, ZoneInfo("Europe/Madrid")
BLOQUES = ["global", "macro", "es", "us", "uk", "de", "cripto"]
# La app no aconseja comprar ni vender
CONSEJO = r"\b(?:compra|vende|compre|venda|deberías? (?:comprar|vender)|recomendamos|aconsejamos|buen momento para (?:comprar|vender|entrar)|oportunidad de compra|you should (?:buy|sell)|we recommend|good time to (?:buy|sell)|buying opportunity|(?:buy|sell) now)\b"


def git(*a, entra=None):
    return subprocess.run(["git", "-C", str(DIR), *a], input=entra, capture_output=True, text=True, check=True).stdout.strip()


def cambios(x, p):
    """Cambio del último precio frente al cierre anterior y a otros plazos."""
    f, c = x["f"], x["c"]
    # Con la sesión cerrada manda el cierre oficial, como en la app
    q, hf, hh = p[:3] if p and p[1] > x["fecha"] else [x["cierre"], x["fecha"], "cierre"]
    prev = [v for d, v in zip(f, c) if d < hf]
    if not prev:
        return {}
    r = dict(precio=q, sesion=hf, hora_madrid=hh, dia=round((q / prev[-1] - 1) * 100, 2))
    for k, n in (("semana", 5), ("mes", 21), ("3_meses", 63)):
        if len(prev) >= n:
            r[k] = round((q / prev[-n] - 1) * 100, 1)
    a = [v for d, v in zip(f, c) if d < hf[:4]]
    if a:
        r["este_año"] = round((q / a[-1] - 1) * 100, 1)
    return r


MATERIAS = [("Petróleo Brent", "BZ=F", "$/barril"), ("Gas europeo (TTF)", "TTF=F", "€/MWh"), ("Oro", "GC=F", "$/onza"), ("Plata", "SI=F", "$/onza"), ("Cobre", "HG=F", "$/libra")]


def materias():
    """Futuros de materias primas: último precio frente al cierre anterior. Lo que falle no sale."""
    sal = []
    try:
        import yfinance as yf
    except ImportError:
        return sal
    for nombre, t, mon in MATERIAS:
        try:
            c = yf.Ticker(t).history(period="1mo").Close.dropna()
            q = lambda n: round((float(c.iloc[-1]) / float(c.iloc[-1 - n]) - 1) * 100, 2)
            sal.append(dict(nombre=nombre, mon=mon, precio=round(float(c.iloc[-1]), 2), sesion=str(c.index[-1].date()), dia=q(1), semana=q(5)))
        except Exception as e:
            print(f"::warning::{nombre}: {type(e).__name__}")
    return sal


def entrada(d, v, nt):
    p, mer, todos = (v or {}).get("p", {}), {}, []
    # El Nasdaq va aparte, pero sus acciones son de EE. UU.: cada una cuenta una sola vez entre las que más se mueven
    suyo = lambda x, m: bool(x.get("nq")) if m == "nq" else x["mer"] == m and x.get("nq") != 2
    for m, z in d["mer"].items():
        if m == "nq" and not z.get("indice"):
            continue
        ix, xs = z["indice"], []
        fs = z.get("f") or ix["f"]
        for x in d["filas"]:
            if suyo(x, m):
                y = cambios({"f": x.get("f") or fs[-len(x["c"]):], **{k: x[k] for k in ("c", "cierre", "fecha")}}, p.get(x["ticker"]))
                if "dia" in y:
                    xs.append((y["dia"], x["nombre"], y["sesion"], x))
        todos += [(x[0], x[1], x[3]["mer"], x[2]) for x in xs if m != "nq" or x[3]["nq"] == 2]
        ses = max((x[2] for x in xs), default=None)
        xs = sorted((x for x in xs if x[2] == ses), key=lambda x: x[0])
        n = lambda q: [f"{x[1]} {x[0]:+.1f} %" for x in q]
        hoy = f"{datetime.now(MADRID):%Y-%m-%d}"
        res = [(x["fund"]["res"], x["nombre"]) for x in d["filas"] if suyo(x, m) and (x.get("fund") or {}).get("res")]
        res = sorted((str(r[0] if isinstance(r, list) else r), q) for r, q in res)
        mer[m] = dict(indice=ix["nombre"], **cambios(ix, p.get(ix["t"])), suben=sum(x[0] > 0 for x in xs), bajan=sum(x[0] < 0 for x in xs), sesion_valores=ses,
                      mejores=n(xs[-4:][::-1]), peores=n(xs[:4]), sentimiento_app=z.get("sen"), macro=z.get("mac"), proximos_resultados=[r for r in res if r[0][:10] >= hoy][:8])
    cr = [dict(nombre=k["nombre"], mon="$" if "usd" in k else "€", **cambios({"f": k["f"][-len((k.get("usd") or k)["c"]):], **{q: (k.get("usd") or k).get(q, k[q]) for q in ("c", "cierre", "fecha")}},
               p.get(k["ticker"].replace("-EUR", "-USD") if "usd" in k else k["ticker"]))) for k in d["criptos"][:8] if (k.get("usd") or k).get("c")]
    t = lambda xs, n: [dict(titular=x["t"], medio=x["s"], fecha=x["f"], tema=x["tema"], enlace=x["u"]) for x in (xs or [])[:n]]
    # Los que más se mueven de los cuatro mercados juntos, todos de la misma sesión: la más reciente
    ult = max((x[3] for x in todos), default=None)
    todos = sorted(x[:3] for x in todos if x[3] == ult)
    top = dict(sesion=ult, suben=[x for x in todos[::-1][:5] if x[0] > 0], bajan=[x for x in todos[:5] if x[0] < 0])
    return dict(hora=max(d["gen"], (v or {}).get("hora") or ""), mercados=mer, top=top, criptos=cr, materias=materias(), titulares_es=t((nt or {}).get("n"), 40), titulares_en=t((nt or {}).get("en"), 40))


SECTORES = {"banca", "energia", "construccion", "tecnologia", "inmobiliario", "consumo", "industria", "salud", "turismo", "cripto"}


def revisa(o, ent):
    mal, ojo = [], []
    with open(DIR / "valores.csv", encoding="utf-8-sig", newline="") as fh:
        claves = SECTORES | {x["ticker"].strip() for x in csv.DictReader(fh)}
    nums = set(re.findall(r"\d+(?:[.,]\d+)?", json.dumps(ent, ensure_ascii=False).replace(",", ".")))
    redondo = {f"{abs(float(x)):.1f}" for x in nums if len(x) < 12} | {f"{abs(float(x)):.0f}" for x in nums if len(x) < 12}

    def txt(q, x, tope):
        if not (isinstance(x, list) and len(x) == 2 and all(isinstance(y, str) and y.strip() for y in x)):
            return mal.append(f"{q}: hacen falta dos textos, [español, inglés]")
        for i, y in enumerate(x):
            if len(y) > tope:
                mal.append(f"{q}[{i}]: {len(y)} letras, máximo {tope}")
            if re.search(r"[<>]|https?://", y):
                mal.append(f"{q}[{i}]: sin etiquetas ni enlaces en el texto")
            if re.search(CONSEJO, y, re.I):
                mal.append(f"{q}[{i}]: suena a consejo de compra o venta")
            for n in re.findall(r"(\d+(?:[.,]\d+)?)\s*%", y):
                if n.replace(",", ".") not in nums | redondo:
                    ojo.append(f"{q}[{i}]: {n} % no está en la entrada; confirma que sale de la fuente citada")
    b = o.get("b") if isinstance(o, dict) else None
    if not isinstance(b, dict) or set(b) != set(BLOQUES):
        return [f"«b» debe tener exactamente {BLOQUES}"], ojo
    for k in BLOQUES:
        z = b[k]
        if not isinstance(z, dict) or set(z) != {"t", "r", "pq", "vi"}:
            mal.append(f"{k}: debe tener t, r, pq y vi")
            continue
        txt(k + ".t", z["t"], 80)
        txt(k + ".r", z["r"], 330)
        for c in ("pq", "vi"):
            a, b_ = (3, 5) if (k, c) == ("macro", "pq") else (1, 3)
            if not isinstance(z[c], list) or not a <= len(z[c]) <= b_:
                mal.append(f"{k}.{c}: de {a} a {b_} puntos")
                continue
            for i, y in enumerate(z[c]):
                q = f"{k}.{c}.{i}"
                ef = {"ef"} if (k, c) == ("macro", "pq") else set()
                if not isinstance(y, dict) or set(y) != {"x", "fu" if c == "pq" else "f"} | ef:
                    mal.append(f"{q}: campos incorrectos")
                    continue
                txt(q, y["x"], 220)
                if ef and not (isinstance(y["ef"], dict) and all(z_ in claves and v in (1, -1) for z_, v in y["ef"].items())):
                    mal.append(f"{q}: «ef» lleva sectores o tickers de la lista, con 1 o -1")
                if c == "vi" and y["f"] is not None:
                    try:
                        if date.fromisoformat(y["f"]) < datetime.now(MADRID).date():
                            mal.append(f"{q}: la fecha ya ha pasado")
                    except (ValueError, TypeError):
                        mal.append(f"{q}: fecha AAAA-MM-DD o null")
                if c == "pq":
                    if not isinstance(y["fu"], list) or len(y["fu"]) > 3 or not all(isinstance(f, list) and len(f) == 2 and all(isinstance(s, str) for s in f) and 0 < len(f[0]) <= 40 and re.fullmatch(r"https://[^\s\"'<>]+", f[1]) for f in y["fu"]):
                        mal.append(f"{q}: fuentes [[medio, https://…]], hasta 3")
    return mal, ojo


def leer():
    git("fetch", "-q", "--depth=1", "origin", "+datos:refs/remotes/origin/datos")
    return json.loads(git("show", "origin/datos:entrada.json"))


def sube(rama, nombre, texto, mensaje, padre=None):
    h = git("hash-object", "-w", "--stdin", entra=texto)
    a = git("mktree", entra=f"100644 blob {h}\t{nombre}\n")
    c = git("-c", "user.name=vigia", "-c", "user.email=actions@users.noreply.github.com", "commit-tree", a, "-m", mensaje, *(["-p", padre] if padre else []))
    git("push", "-q", *([] if padre else ["-f"]), "origin", f"{c}:refs/heads/{rama}")


def publicado():
    """El último resumen publicado, o None."""
    if not git("ls-remote", "origin", "refs/heads/resumenes"):
        return None
    git("fetch", "-q", "--depth=1", "origin", "+resumenes:refs/remotes/origin/resumenes")
    return json.loads(git("show", "origin/resumenes:resumenes.json"))


def de_manana(gen):
    """El día, si el resumen es de una mañana de lunes a viernes (hora de Madrid)."""
    d = datetime.fromisoformat(gen).astimezone(MADRID)
    return d.date() if d.hour < 12 and d.weekday() < 5 else None


BAND = {"es": "🇪🇸", "us": "🇺🇸", "uk": "🇬🇧", "de": "🇩🇪"}


def corto(o, ent):
    """Muy alto nivel: lo general, una línea por mercado, los que más se mueven, cripto y materias primas."""
    b, d = o["b"], datetime.fromisoformat(o["gen"])
    dia = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"][d.weekday()]
    num = lambda x, k: f"{x:,.{k}f}".replace(",", "·").replace(".", ",").replace("·", ".")
    pct = lambda x: f"{x:+.1f} %".replace(".", ",").replace("-", "−")
    pre = lambda x: f"{x['nombre']}: {num(x['precio'], 0 if x['precio'] >= 1000 else 2)} {x['mon']} ({pct(x['dia'])}" + (f", el {date.fromisoformat(x['sesion']):%d/%m}" if x["sesion"] < ent["hora"][:10] else "") + ")"
    par = [f"☀️ Mercados · {dia} {d:%d/%m}", b["global"]["t"][0] + "\n" + b["global"]["r"][0], "\n".join(f"{e} {b[k]['t'][0]}" for k, e in BAND.items())]
    if "macro" in b:
        par.insert(2, "🌍 Macro y geopolítica · " + b["macro"]["t"][0] + "\n" + "\n".join("• " + z["x"][0] for z in b["macro"]["pq"]))
    top = ent.get("top") or {}
    for k, t in (("suben", "📈 Mayores subidas"), ("bajan", "📉 Mayores bajadas")):
        if top.get(k):
            par.append(f"{t} · sesión del {date.fromisoformat(top['sesion']):%d/%m}\n" + "\n".join(f"{i}. {BAND[m]} {n} {pct(v)}" for i, (v, n, m) in enumerate(top[k], 1)))
    par.append("₿ Cripto · " + b["cripto"]["t"][0] + "\n" + "\n".join(pre(x) for x in ent["criptos"][:4] if "dia" in x))
    if ent.get("materias"):
        par.append("🛢 Materias primas (futuros)\n" + "\n".join(pre(x) for x in ent["materias"]))
    return "\n\n".join(par + [f"Textos de Claude, con datos de las {o['datos'][11:16]}; precios de las {ent['hora'][11:16]} (Madrid). Puede equivocarse. Causas y qué vigilar, en la app:\n" + os.getenv("APP_URL", "")])


def telegram():
    o = publicado()
    if not o or datetime.fromisoformat(o["gen"]).astimezone(MADRID).date() != datetime.now(MADRID).date():
        sys.exit("No hay resumen de hoy: no se manda nada")
    cuerpo = urllib.parse.urlencode(dict(chat_id=os.environ["TELEGRAM_CHAT_ID"], text=corto(o, leer()), disable_web_page_preview="true")).encode()
    try:
        urllib.request.urlopen(f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage", cuerpo, timeout=30).read()
    except Exception as e:      # sin mostrar la URL: contiene el token
        sys.exit(f"Telegram ha fallado ({type(e).__name__} {getattr(e, 'code', '')})")
    print("Telegram: resumen enviado")


def main():
    a = sys.argv[1:] + [""]
    if a[0] == "--entrada":
        j = lambda f: json.loads((DIR / "sitio" / f).read_text(encoding="utf-8")) if (DIR / "sitio" / f).exists() else None
        s = json.dumps(entrada(j("datos.json"), j("precios.json"), j("noticias.json")), ensure_ascii=False, indent=1)
        sube("datos", "entrada.json", s, "Datos para los resúmenes")       # un solo commit: no engorda el repositorio
        print("ENTRADA", len(s) // 1024, "KB")
    elif a[0] == "--leer":
        print(json.dumps(leer(), ensure_ascii=False, indent=1))
    elif a[0] in ("--comprobar", "--publicar"):
        ent, o = leer(), json.loads(Path(a[1]).read_text(encoding="utf-8"))
        mal, ojo = revisa(o, ent)
        print(*["OJO  " + x for x in ojo], *["MAL  " + x for x in mal], sep="\n")
        if mal:
            sys.exit("No se publica: corrige lo marcado con MAL")
        if a[0] == "--publicar":
            o = dict(v=1, gen=datetime.now(MADRID).isoformat(timespec="minutes"), datos=ent["hora"], b=o["b"])
            hay = git("ls-remote", "origin", "refs/heads/resumenes").split()
            antes = publicado()
            sube("resumenes", "resumenes.json", json.dumps(o, ensure_ascii=False, separators=(",", ":")), f"Resumen {o['gen']}", hay[0] if hay else None)
            print("PUBLICADO", o["gen"], "con datos de", o["datos"])
            # Solo el primero de cada mañana: si se corrige y se vuelve a publicar, no se repite el mensaje
            if (d := de_manana(o["gen"])) and not (antes and de_manana(antes["gen"]) == d):
                r = subprocess.run(["gh", "workflow", "run", "resumen.yml", "--ref", "main"], cwd=DIR, capture_output=True, text=True)
                print("TELEGRAM pedido" if r.returncode == 0 else f"TELEGRAM no se ha podido pedir: {r.stderr.strip()[:200]}")
        else:
            print("BIEN")
    elif a[0] == "--telegram":
        telegram()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
