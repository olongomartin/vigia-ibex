"""Titulares de bolsa y economía. Guarda título, enlace y fuente, y detecta tema, sentido y empresas por palabras.
No interpreta la noticia: la implicación teórica de cada tema es un texto fijo que está en la app."""
import html, re, urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

FUENTES = [("Expansión", "https://e00-expansion.uecdn.es/rss/mercados.xml"), ("Expansión", "https://e00-expansion.uecdn.es/rss/empresas.xml"),
           ("Expansión", "https://e00-expansion.uecdn.es/rss/economia.xml"),
           ("Cinco Días", "https://feeds.elpais.com/mrss-s/pages/ep/site/cincodias.elpais.com/section/mercados-financieros/portada"),
           ("Cinco Días", "https://feeds.elpais.com/mrss-s/pages/ep/site/cincodias.elpais.com/portada"),
           ("Europa Press", "https://www.europapress.es/rss/rss.aspx?ch=00136"), ("Investing", "https://es.investing.com/rss/news_14.rss")]
# Otros nombres con los que sale cada empresa. El resto se busca por su nombre en valores.csv
ALIAS = {"V": None, "NXT.L": None, "III.L": None, "CPG.L": None, "META": r"Meta(?= |,|$)(?! de)", "CON.DE": r"Continental AG", "SGE.L": r"Sage Group", "MRK": r"Merck(?! KGaA)",
         "SIE.DE": r"Siemens(?! Energy| Healthineers)", "KO": r"Coca-Cola", "C": r"Citigroup|Citi", "PG": r"Procter", "BA.L": r"BAE", "SHEL.L": r"Shell", "GOOGL": r"Alphabet|Google", "PAH3.DE": r"Porsche",
         "SAN.MC": r"(?<!en )(?<!de )Santander", "SAB.MC": r"(?<!en )(?<!de )Sabadell", "IAG.MC": r"IAG|Iberia\b|British Airways|Vueling",
         "ITX.MC": r"Inditex|Zara", "RED.MC": r"Redeia|Red Eléctrica", "MTS.MC": r"Arcelor(?:Mittal)?", "ANA.MC": r"Acciona(?! Energía)",
         "MRL.MC": r"Merlin", "MEL.MC": r"Meliá", "CIE.MC": r"CIE Automotive|CIE\b", "COL.MC": r"(?:Inmobiliaria )?Colonial"}
# (tema, patrón, ¿necesita que se nombre una empresa de la lista?). Gana el primero que encaja.
TEMAS = [
    ("cripto", r"bitcoin|ethereum|solana|cardano|\bXRP\b|cripto(?!graf)|\bMiCA\b|Binance|Bit2Me", False),
    ("opa", r"\bopas?\b|\bOPAS?\b|oferta (?:pública|en firme)|fusión|fusionar|operación corporativa|\badquiere|adquisición", True),
    ("banca_imp", r"(?:impuesto|gravamen|tasa).{0,25}banca|banca.{0,25}(?:impuesto|gravamen)", False),
    ("tipos", r"tipos de inter[eé]s|(?:sub|baj|recort)\w* (?:de |los |sus )*tipos|(?:BCE|Fed|Reserva Federal).{0,60}tipos|tipos.{0,40}(?:BCE|Fed)", False),
    ("inflacion", r"inflación|\bIPC\b", False),
    ("petroleo", r"petróleo|\bbrent\b|crudo|barril|OPEP", False),
    ("aranceles", r"arancel|guerra comercial|tregua comercial|ley de exportación|restricciones a la exportación", False),
    ("ciber", r"cibera?taque|ciberatac|incidente de seguridad|datos personales|hackeo", True),
    ("bajistas", r"bajistas|posiciones cortas", True),
    ("ampliacion", r"ampliación de capital|amplía capital", True),
    ("recompra", r"recompra de acciones|recomprar acciones|programa de recompra", True),
    ("dividendo", r"dividendo", True),
    ("analistas", r"precio objetivo|recomendación|recomienda|mejora su consejo|sobreponderar|infraponderar", True),
    ("resultados", r"resultados|beneficio|\bgana\b|\bpierde\b|ebitda|\bventas\b|ingresos", True),
    ("defensa", r"[Dd]efensa\b(?! del| de la)|rearme|\bOTAN\b|antidr|militar", False),
    ("contrato", r"contrato|adjudica|se adjudica|pedido", True),
    ("regulacion", r"(?:decreto|CNMC|regulador|retribución).{0,60}(?:eléctric|renovable|energ|redes|centros de datos|gas)|(?:eléctric|renovable|energ).{0,60}(?:decreto|CNMC|retribución)", False),
    ("luz", r"precio de la (?:luz|electricidad)|precio del gas|gas natural", False),
    ("ia", r"inteligencia artificial|\bIA\b|(?<!blue )\bchips?\b|semiconductor|centros de datos|Nvidia", False),
    ("vivienda", r"vivienda|hipoteca|alquiler", False),
    ("turismo", r"turis|cruceros|aerolínea|pasajeros|hotel", False),
    ("divisa", r"\beuro\b.{0,40}dólar|dólar.{0,40}\beuro\b|euribor", False),
    ("deuda", r"prima de riesgo|bono español|deuda pública|\brating\b", False),
    ("pib", r"\bPIB\b|recesión|crecimiento económico|\bparo\b|empleo", False),
    ("mercado", r"\bIbex\b|[Bb]olsas\b|Wall Street|S&P 500", False)]
SUBE = r"\bsub(?:e|en|ir|irá|ida|idas|ió)\b|\balzas?\b|repunta|dispara|escala|eleva|aumenta|\bcrece|encarece|máximos?|acelera|avanza|elevada|supera|capta|gana\b"
BAJA = r"\bbaj(?:a|an|ar|ará|ada|adas|ó)\b|\bca(?:e|en|er|ída|ídas|yó)\b|recort|desplom|hund|desciende|reduc|abarata|mínimos?|frena|retrocede|pierde|tregua|modera"
# Solo aquí el verbo habla de la propia variable. En lo demás engaña: "dispara la fiscalidad al turismo"
CON_SENTIDO = {"tipos", "inflacion", "petroleo", "luz", "resultados"}
VARIABLE = {"tipos": r"tipos", "inflacion": r"inflación|IPC", "petroleo": r"petróleo|brent|crudo|barril", "luz": r"luz|electricidad|gas"}
SUAVES = {"vivienda", "turismo", "ia", "defensa", "deuda", "pib"}      # sin empresa de la lista, interesan menos
RUIDO = r"clientes?, |Rey\b|lotería|receta|sorteo|horario"
DUDA = r"\bno\b|descarta|evita|\bpausa|sin cambios|mantiene|mantendr|podría|\bsi\b|\?"


def sentido(t, tema):
    if tema in VARIABLE:        # el verbo tiene que ir pegado a la variable: "el petróleo cae", "sube los tipos"
        x, v = VARIABLE[tema], f"(?:{SUBE}|{BAJA})"
        cerca = re.search(rf"\b(?:{x})\b[^,;:]{{0,22}}?{v}\S*|{v}\S*(?: de| del| los| el| la| las| sus)* (?:{x})\b", t, re.I)
        if not cerca or re.search(DUDA, t, re.I):
            return 0
        t = cerca[0]
    s, b = bool(re.search(SUBE, t, re.I)), bool(re.search(BAJA, t, re.I))
    return 0 if s == b or re.search(DUDA, t, re.I) else 1 if s else -1


CASAS = {"GS", "MS", "JPM", "BAC", "C", "BARC.L", "DBK.DE", "HSBA.L", "BLK", "WFC"}


def clasificar(titulo, empresas):
    v = [t for t, p in empresas.items() if re.search(p, titulo)]
    for tema, patron, pide in TEMAS:
        if re.search(patron, titulo, 0 if tema in ("ia", "divisa", "defensa") else re.I) and (v or not pide):
            if tema == "analistas":     # el banco que opina no es el protagonista
                v = [t for t in v if t not in CASAS] or v
            return v, tema, sentido(titulo, tema) if tema in CON_SENTIDO else 0
    return v, None, 0


def leer(url):
    r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (vigia-ibex; uso personal)"})
    b = urllib.request.urlopen(r, timeout=20).read()
    t = b.decode("iso-8859-15" if b"iso-8859" in b[:200].lower() else "utf-8", "replace")
    for x in re.findall(r"<item[ >].*?</item>", t, re.S):
        def campo(k):
            m = re.search(rf"<{k}(?: [^>]*)?>(.*?)</{k}>", x, re.S)
            return html.unescape(re.sub(r"<!\[CDATA\[|\]\]>|<[^>]+>", "", m[1])).strip() if m else ""
        f = campo("pubDate")
        try:
            f = parsedate_to_datetime(f) if "," in f else datetime.fromisoformat(f)
            yield campo("title"), campo("link"), f if f.tzinfo else f.replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            continue


def recoger(valores, horas=96, maximo=28):
    empresas = {v["ticker"]: ALIAS.get(v["ticker"], re.escape(v["nombre"])) for v in valores if v["sector"] and ALIAS.get(v["ticker"], "") is not None}
    empresas = {t: rf"\b(?:{p})(?!\w)" if not p.startswith("(?<") else rf"{p}(?!\w)" for t, p in empresas.items()}
    ahora, sal, vistos, fallos, resumen, cri = datetime.now(timezone.utc), [], [], [], 0, 0
    todas = []
    for fuente, url in FUENTES:
        try:
            todas += [(f, t, u, fuente) for t, u, f in leer(url)]
        except Exception as e:
            fallos.append(f"{fuente}: {type(e).__name__}")
    for f, t, u, fuente in sorted(todas, key=lambda x: x[0], reverse=True):
        if not t or not u.startswith("https://") or not ahora - timedelta(hours=horas) < f < ahora + timedelta(hours=3):
            continue
        v, tema, d = clasificar(t, empresas)
        if (not v and not tema) or re.search(RUIDO, t):
            continue
        pal = {w for w in re.findall(r"\w{4,}", t.lower())}
        if any(len(pal & q) / max(1, len(pal | q)) > .3 for q in vistos):      # la misma noticia en otro medio
            continue
        dias = (ahora - f).total_seconds() / 86400
        if tema in SUAVES and not v and dias > 1.5:
            continue
        if tema == "mercado" and not v:
            resumen += 1
            if resumen > 3 or dias > 1.5:
                continue
        if tema == "cripto":
            cri += 1
            if cri > 5:
                continue
        vistos.append(pal)
        peso = (2 if v else 0) + (0 if not tema else 3 if tema == "mercado" else 1 if tema in SUAVES else 1.5 if tema == "cripto" else 2.5) - 1.2 * dias
        sal.append((peso, dict(t=t[:180], u=u, f=f.astimezone(timezone.utc).isoformat(timespec="minutes"), s=fuente, v=v[:4], tema=tema, d=d)))
    sal.sort(key=lambda z: -z[0])
    sal = sal[:maximo] + [z for z in sal[maximo:] if z[1]["tema"] == "cripto"]      # cripto tiene su propia sección
    return [x for _, x in sal], fallos      # de más a menos relevante
