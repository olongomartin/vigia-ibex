"""Segunda fuente de precios: Sparcero (operaciones que las bolsas de la UE y Reino Unido publican gratis a los 15 minutos, por MiFID II).
Solo se usa si existe la clave SPARCERO_KEY. Para qué sirve:
  - confirma o corrige un precio de Yahoo que ha saltado demasiado;
  - pone el precio de un valor europeo que Yahoo no ha dado.
Los valores de EE. UU. solo se confirman, con su cotización en Xetra pasada a dólares: nunca se sustituyen.
Condiciones: gratis y se puede mostrar si nadie paga por los datos, con el texto «Data by Sparcero»."""
import json, os, urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

URL = "https://mifid.sparcero.com/api/1.0/cgi/last-prices/"
MADRID = ZoneInfo("Europe/Madrid")
BOLSA = {"MC": "BMEX", "DE": "XETR", "L": "XLON", "AS": "XAMS", "PA": "XPAR", "MI": "XMIL"}
MONEDA = {"BMEX": ("EUR",), "XETR": ("EUR",), "XAMS": ("EUR",), "XPAR": ("EUR",), "XMIL": ("EUR",), "XLON": ("GBP", "GBX", "GBp")}
CERCA, CERCA_USD = .03, .08      # cuánto pueden separarse las dos fuentes. En dólares, más: otra bolsa, otra hora y el cambio


def pide(isins, clave):
    """{isin: {bolsa: {moneda: {"p": precio, "t": hora}}}}, en tandas de 500."""
    r, isins = {}, sorted(set(isins))
    for i in range(0, len(isins), 500):
        q = urllib.request.Request(URL + "?isins=" + ",".join(isins[i:i + 500]), headers={"Authorization": f"Bearer {clave}", "User-Agent": "vigia-ibex"})
        d = json.loads(urllib.request.urlopen(q, timeout=30).read())
        r.update(d if isinstance(d, dict) else {})
    return r


def lee(d, bolsa, ahora, dias=4):
    """[precio, fecha, hora] de esa bolsa, en euros o libras, si es reciente."""
    for m in MONEDA[bolsa]:
        z = ((d or {}).get(bolsa) or {}).get(m)
        try:
            v, h = float(z["p"]) / (100 if m in ("GBX", "GBp") else 1), datetime.fromtimestamp(float(z["t"]), timezone.utc).astimezone(MADRID)
        except (TypeError, KeyError, ValueError):
            continue
        if v > 0 and ahora - timedelta(days=dias) < h <= ahora + timedelta(minutes=5):
            return [round(v, 5 if v < 10 else 3), f"{h:%Y-%m-%d}", f"{h:%H:%M}"]
    return None


def revisa(p, cierres, raros, isin, usd, trae, ahora=None):
    """Cruza las dos fuentes. Devuelve (precios, raros que quedan, tickers con precio de Sparcero, resumen para el registro)."""
    ahora = ahora or datetime.now(MADRID)
    d = trae([i for i in isin.values() if i])
    p, quedan, s2 = dict(p), [], []
    hay = {}
    for t, i in isin.items():
        suf = t.rsplit(".", 1)[-1] if "." in t else ""
        z = lee(d.get(i), BOLSA[suf], ahora) if suf in BOLSA else None
        c = cierres.get(t)
        if z and suf == "L" and c and 50 < z[0] / c < 200:       # por si Londres llega en peniques con la moneda en libras
            z[0] = round(z[0] / 100, 5)
        if z:
            hay[t] = z
    cerca = lambda a, b, m: abs(a / b - 1) <= m
    normal = lambda t, v: cierres.get(t) and abs(v / cierres[t] - 1) <= .35
    conf = corr = 0
    for t in raros:
        z, v = hay.get(t), p[t][0]
        if z and v > 0 and cerca(v, z[0], CERCA):
            conf += 1                                            # las dos lo dicen: el salto es real
        elif z and normal(t, z[0]):
            p[t] = z; s2.append(t); corr += 1                    # Yahoo salta y la bolsa no
        elif "." not in t and usd and v > 0 and (x := lee(d.get(isin.get(t)), "XETR", ahora)) and cerca(v, x[0] * usd, CERCA_USD):
            conf += 1
        else:
            quedan.append(t)
    for t, z in hay.items():
        if t not in p and normal(t, z[0]):
            p[t] = z; s2.append(t)
    lejos = [t for t, z in hay.items() if t in p and t not in s2 and p[t][1] == z[1] and p[t][0] > 0 and not cerca(p[t][0], z[0], CERCA)]
    return p, quedan, sorted(s2), f"Sparcero: {len(hay)} valores; {conf} saltos confirmados, {corr} corregidos, {len(s2) - corr} huecos cubiertos; separados más de un 3 %: {lejos[:12]}"


def cruza(p, cierres, raros, isin, usd):
    """Como revisa(), con la red. Sin clave o si falla, deja todo como estaba (y None: no se ha contrastado nada)."""
    clave = os.getenv("SPARCERO_KEY", "").strip()
    if not clave:
        return p, raros, None
    try:
        p2, r2, s2, txt = revisa(p, cierres, raros, isin, usd, lambda xs: pide(xs, clave))
        print(txt)
        return p2, r2, s2
    except Exception as e:      # nunca impide publicar. No se imprime el detalle, por si llevara la clave
        print(f"::warning::Segunda fuente: {type(e).__name__} {getattr(e, 'code', '')}")
        return p, raros, None
