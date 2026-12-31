"""Titulares de bolsa y economía. Guarda título, enlace y fuente, y detecta tema, sentido y empresas por palabras.
No interpreta la noticia: la implicación teórica de cada tema es un texto fijo que está en la app."""
import html, re, unicodedata, urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

FUENTES = [("Expansión", "https://e00-expansion.uecdn.es/rss/mercados.xml"), ("Expansión", "https://e00-expansion.uecdn.es/rss/empresas.xml"),
           ("Expansión", "https://e00-expansion.uecdn.es/rss/economia.xml"),
           ("Cinco Días", "https://feeds.elpais.com/mrss-s/pages/ep/site/cincodias.elpais.com/section/mercados-financieros/portada"),
           ("Cinco Días", "https://feeds.elpais.com/mrss-s/pages/ep/site/cincodias.elpais.com/portada"),
           ("Europa Press", "https://www.europapress.es/rss/rss.aspx?ch=00136"), ("Investing", "https://es.investing.com/rss/news_14.rss")]
# Otros nombres con los que sale cada empresa. El resto se busca por su nombre en valores.csv
ALIAS = {"V": None, "NXT.L": None, "III.L": None, "CPG.L": None, "META": r"Meta(?= |,|$)(?! de)", "CON.DE": r"Continental AG", "SGE.L": r"Sage Group", "MRK": r"Merck(?! KGaA)",
         "SIE.DE": r"Siemens(?! Energy| Healthineers)", "C": r"Citigroup|Citi", "PG": r"Procter", "BA.L": r"BAE", "SHEL.L": r"Shell", "GOOGL": r"Alphabet|Google", "PAH3.DE": r"Porsche",
         "HON": r"Honeywell(?! Aerospace)", "FER": None, "MSTR": r"MicroStrategy", "GM": r"General Motors|GM", "TMUS": r"T-Mobile", "CCEP": r"Coca-Cola Europacific", "TRI": r"Thomson Reuters", "ADP": None, "KLAC": r"KLA", "MU": r"Micron", "KO": r"Coca-Cola(?! Europacific)",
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


# ---------- titulares en inglés: mismos temas, otras palabras ----------
CNBC = "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id="
FUENTES_EN = [("WSJ", "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain"), ("CNBC", CNBC + "100003114"), ("CNBC", CNBC + "10000664"), ("CNBC", CNBC + "20910258"), ("CNBC", CNBC + "15839135"),
              ("The Guardian", "https://www.theguardian.com/uk/business/rss"), ("The Guardian", "https://www.theguardian.com/business/stock-markets/rss"), ("BBC", "https://feeds.bbci.co.uk/news/business/rss.xml"),
              ("Investing", "https://www.investing.com/rss/news_25.rss"), ("Investing", "https://www.investing.com/rss/news_14.rss"), ("Investing", "https://www.investing.com/rss/news_301.rss"),
              ("Euronews", "https://www.euronews.com/rss?level=vertical&name=business"), ("Cointelegraph", "https://cointelegraph.com/rss"), ("Decrypt", "https://decrypt.co/feed")]
# En inglés se busca sin tildes. Solo los nombres que cambian o que se confunden con palabras corrientes
ALIAS_EN = {"SAN.MC": r"(?:Banco )?Santander", "SAB.MC": r"(?:Banco )?Sabadell", "IAG.MC": r"IAG|Iberia(?= cyber| flight| strike| airline)|British Airways|Vueling", "RED.MC": r"Redeia|Red Electrica", "COL.MC": r"Inmobiliaria Colonial", "MRL.MC": r"Merlin Properties",
            "META": r"Meta(?! data|-)", "CIE.MC": r"CIE Automotive"}
TEMAS_EN = [
    ("cripto", r"bitcoin|ethereum|\bether\b|solana|cardano|\bXRP\b|crypto(?!graph)|stablecoin|dogecoin|\bMiCA\b|Binance|Coinbase", False),
    ("opa", r"takeover|\bmerg(?:er|es?|ing)\b|acquisition|\bacquires?\b|\bto (?:buy|acquire)\b|buyout|\bbid (?:for|from)\b", True),
    ("banca_imp", r"(?:windfall|bank|lender)s? (?:tax|levy)|tax on banks", False),
    ("tipos", r"interest rates?|\brate (?:hike|cut|rise|increase|decision)s?|(?:rais|cut|hik|hold|lower)\w* (?:key )?rates|(?:\bECB|European Central Bank|\bFed\b|Federal Reserve|Bank of England).{0,60}\brates?\b", False),
    ("inflacion", r"\binflation\b|\bCPI\b|consumer prices", False),
    ("petroleo", r"\boil\b(?!y)|\bbrent\b|\bcrude\b|\bOPEC", False),
    ("aranceles", r"\btariffs?\b|trade war|trade truce|trade deal|export (?:control|curb|ban)s?|chip (?:law|curbs)", False),
    ("ciber", r"cyber.?attack|\bhack(?:ed|ers?)?\b|data breach|ransomware", True),
    ("bajistas", r"short.?sellers?|short positions?|short interest", True),
    ("ampliacion", r"rights issue|share (?:sale|offering)|capital (?:raise|increase)|stock offering", True),
    ("recompra", r"buy.?backs?|share repurchase|repurchase program", True),
    ("dividendo", r"\bdividends?\b", True),
    ("analistas", r"price target|upgrades?\b|downgrades?\b|\banalysts?\b|overweight|underweight|\b(?:buy|sell|outperform) rating", True),
    ("resultados", r"\bearnings\b|\bprofits?\b|\bresults\b|\brevenues?\b|\bsales\b|\bguidance\b|quarterly loss|\bebitda\b", True),
    ("defensa", r"\b[Dd]efen[cs]e (?:stocks?|spending|budget|compan|contract|firm|industry|group)|\bNATO\b|rearm|weapons|military spending", False),
    ("contrato", r"\bcontracts?\b|\bwins? (?:order|deal)|\border from\b", True),
    ("regulacion", r"(?:regulator|Ofgem|decree|price cap).{0,60}(?:energy|power|grid|electric|gas|renewable)|(?:energy|power|grid|electric|renewable).{0,60}(?:regulator|Ofgem|price cap|decree)", False),
    ("luz", r"electricity prices?|power prices?|natural gas|gas prices?|energy bills?", False),
    ("ia", r"\bAI\b|[Aa]rtificial intelligence|\bchips?\b(?! shop)|\bchipmaker|semiconductor|data cent(?:er|re)s?|Nvidia", False),
    ("vivienda", r"\bhousing\b|\bmortgages?\b|house prices?|home (?:prices|sales)|\brents\b", False),
    ("turismo", r"\btouris[mt]|\bcruises?\b|\bairlines?\b|\bhotels?\b|holidaymakers", False),
    ("divisa", r"\b[Ee]uro\b.{0,40}\b[Dd]ollar\b|\b[Dd]ollar\b.{0,40}\b[Ee]uro\b|U\.S\. Dollar|\b[Pp]arity\b", False),
    ("deuda", r"bond yields?|treasury yields?|government (?:bonds?|debt|borrowing)|\bgilts?\b|sovereign debt|credit rating", False),
    ("pib", r"\bGDP\b|recession|economic growth|unemployment|jobless|\bpayrolls\b", False),
    ("mercado", r"\bstocks\b|stock market|Wall Street|S&P 500|FTSE|\bNasdaq\b|\bDow\b|\bSTOXX", False)]
SUBE_EN = r"\b(?:ris(?:e|es|ing)|rose|rais(?:e|es|ed|ing)|hik(?:e|es|ed|ing)|jump(?:s|ed)?|soar(?:s|ed)?|surg(?:e|es|ed)|climb(?:s|ed)?|gain(?:s|ed)?|grow(?:s|th)?|grew|accelerat(?:es|ed)|beat(?:s)?|higher|increas(?:e|es|ed)|up|rall(?:y|ies|ied)|high)\b"
BAJA_EN = r"\b(?:fall(?:s|ing)?|fell|drop(?:s|ped)?|cut(?:s|ting)?|lower(?:s|ed)?|slip(?:s|ped)?|slid(?:e|es)?|plung(?:e|es|ed)|tumbl(?:e|es|ed)|declin(?:e|es|ed|ing)|slump(?:s|ed)?|sink(?:s)?|sank|eas(?:e|es|ed|ing)|cool(?:s|ed)?|slow(?:s|ed)?|miss(?:es|ed)?|down|low|lowest|shrink(?:s)?)\b"
VARIABLE_EN = {"tipos": r"rates?", "inflacion": r"inflation|CPI", "petroleo": r"oil(?: prices?| futures)?|brent|crude", "luz": r"(?:electricity|power|gas)(?: prices?| futures)?"}
DUDA_EN = r"\bnot?\b|n't\b|n’t\b|rules? out|\bpause|unchanged|\bhold(?:s|ing)?\b|\bcould\b|\bmay\b|\bmight\b|\bif\b|\?|fears?|hopes?|warn|likely|poised|expect"
RUIDO_EN = r"\?$|^(?:Opinion|Watch|Video)\b|\| [A-Z][a-z]+ [A-Z][a-z]+$|Market Talk|\bhoroscope|recipe|lottery|\b(?:I|my|My|I’m|I'm)\b|[Ii]nfluencers?|live(?: updates)?$|dating|Premier League|^(?!U\.S\.|U\.K\.|Spain|Germany|Europe)[A-Z][\w ]+ stocks (?:higher|lower|mixed|little changed).* close of trade"
COMUNES = {"that", "this", "with", "from", "after", "says", "said", "over", "amid", "will", "have", "been", "their", "more", "into", "than", "year", "about", "what", "week", "para", "como", "sobre", "tras", "entre", "este", "esta", "desde", "hasta"}


def sin_tildes(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c))


def sentido(t, tema, ing=False):
    su, ba, var, duda = (SUBE_EN, BAJA_EN, VARIABLE_EN, DUDA_EN) if ing else (SUBE, BAJA, VARIABLE, DUDA)
    nexo = "in|the|its|key|of|to|interest|benchmark" if ing else "de|del|los|el|la|las|sus"
    if tema in var:        # el verbo tiene que ir pegado a la variable: "el petróleo cae", "sube los tipos"
        x, v = var[tema], f"(?:{su}|{ba})"
        cerca = re.search(rf"\b(?:{x})\b[^,;:]{{0,22}}?{v}\S*|{v}\S*(?: (?:{nexo}))* (?:{x})\b", t, re.I)
        if not cerca or re.search(duda, t, re.I):
            return 0
        t = cerca[0]
    s, b = bool(re.search(su, t, re.I)), bool(re.search(ba, t, re.I))
    return 0 if s == b or re.search(duda, t, re.I) else 1 if s else -1


CASAS = {"GS", "MS", "JPM", "BAC", "C", "BARC.L", "DBK.DE", "HSBA.L", "BLK", "WFC"}


def clasificar(titulo, empresas, ing=False):
    v = [t for t, p in empresas.items() if re.search(p, titulo)]
    for tema, patron, pide in TEMAS_EN if ing else TEMAS:
        if re.search(patron, titulo, 0 if tema in ("ia", "divisa", "defensa") else re.I) and (v or not pide):
            if tema == "analistas":     # el banco que opina no es el protagonista
                v = [t for t in v if t not in CASAS] or v
            elif ing and tema == "mercado":
                v = [t for t in v if t not in CASAS]
            return v, tema, sentido(titulo, tema, ing) if tema in CON_SENTIDO else 0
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


def recoger(valores, horas=96, maximo=28, ing=False):
    alias = dict(ALIAS, **ALIAS_EN) if ing else ALIAS
    empresas = {v["ticker"]: alias.get(v["ticker"], re.escape(v["nombre"])) for v in valores if v["sector"] and alias.get(v["ticker"], "") is not None}
    if ing:
        empresas = {t: sin_tildes(p) for t, p in empresas.items()}
    empresas = {t: rf"\b(?:{p})(?!\w)" if not p.startswith("(?<") else rf"{p}(?!\w)" for t, p in empresas.items()}
    ahora, sal, vistos, fallos, resumen, cri = datetime.now(timezone.utc), [], [], [], 0, 0
    todas = []
    for fuente, url in FUENTES_EN if ing else FUENTES:
        try:
            todas += [(f, t, u, fuente) for t, u, f in leer(url)]
        except Exception as e:
            fallos.append(f"{fuente}: {type(e).__name__}")
    for f, t, u, fuente in sorted(todas, key=lambda x: x[0], reverse=True):
        if not t or not u.startswith("https://") or not ahora - timedelta(hours=horas) < f < ahora + timedelta(hours=3):
            continue
        v, tema, d = clasificar(sin_tildes(t) if ing else t, empresas, ing)
        if (not v and not tema) or re.search(RUIDO_EN if ing else RUIDO, t):
            continue
        pal = {w for w in re.findall(r"\w{4,}", t.lower())} - COMUNES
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
