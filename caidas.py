"""Avisos de caídas fuertes, por Telegram y en la portada de la app. Describen lo que ha pasado: no dicen que sea buen momento para entrar.
Salta si, en la última sesión, el índice llega a caer un `dia` % frente al cierre anterior, o si entra en caída de un `max` % desde su máximo
de 3 meses (una vez por episodio: se rearma al recuperar la mitad). Un aviso por mercado y sesión. Los umbrales están en config.json y
salen de alertas_caida.py (rama investigacion): saltan unas 12 veces al año o menos en cada mercado.
Es público: aquí no hay favoritos ni posiciones de nadie. Los favoritos los añade la app en el móvil."""
import re
from datetime import date, timedelta

from resumen import cambios

NOM = {"es": "España", "us": "EE. UU.", "de": "Alemania", "uk": "Reino Unido", "cripto": "Cripto"}
MALAS = r"\b(?:ca(?:e|en|ída|ídas|yó)|baj(?:a|an|ó)|pierden?|hund\w+|desplom\w+|retroced\w+|temor\w*|miedo|tensi\w+|recort\w+|castig\w+|ventas|rojo|lastra\w*|aranceles|falls?|fell|slid\w*|slips?|slump\w*|drops?|tumbl\w+|sinks?|plung\w+|fears?|worr\w+|sell-?off|tariffs?|weigh)\b"
MACRO = {"mercado", "tipos", "aranceles", "petroleo", "ia", "pib", "inflacion", "deuda", "divisa"}
num = lambda x, k=1: f"{x:,.{k}f}".replace(",", "·").replace(".", ",").replace("·", ".")
pct = lambda x: num(x).replace("-", "−") + " %"


def empieza(cierres, u):
    """¿Empieza justo en el último precio un episodio de caída de u % desde el máximo de 63 sesiones?"""
    on = nuevo = False
    for i in range(max(0, len(cierres) - 190), len(cierres)):
        cae = (cierres[i] / max(cierres[max(0, i - 62):i + 1]) - 1) * 100
        nuevo = not on and cae <= -u
        on = nuevo or on and cae <= -u / 2
    return nuevo, cae


def mira(x, p, ses, u):
    """x: serie diaria (f, c, cierre, fecha). p: [precio, día, hora]. ses: [inicio, precios cada 15 minutos] de esa misma sesión."""
    if p and p[1] < x["fecha"]:
        p = None
    q, dia, hora = p[:3] if p else (x["cierre"], x["fecha"], "cierre")
    pares = [(d, c) for d, c in zip(x["f"], x["c"]) if d < dia and c]
    if len(pares) < 200:
        return None
    prev = [c for _, c in pares]
    peor = min([q] + (list(ses[1]) if p and ses else []))
    cae, peor = (q / prev[-1] - 1) * 100, (peor / prev[-1] - 1) * 100
    nuevo, dd = empieza(prev + [q], u["max"])
    if peor > -u["dia"] and not nuevo:
        return None
    media = sum((prev + [q])[-200:]) / 200
    return dict(ses=dia, hora=hora, precio=q, dia=round(cae, 2), peor=round(peor, 2), dd=round(dd, 1), por="dia" if peor <= -u["dia"] else "max", alza=q >= media)


def alcance(datos, p, m, dia):
    """Cuántos valores bajan en esa sesión y qué sector cae más."""
    xs = []
    for x in datos["filas"]:
        if x["mer"] == m and x.get("nq") != 2:
            f = x.get("f") or datos["mer"][m]["f"][-len(x["c"]):]
            y = cambios(dict(f=f, c=x["c"], cierre=x["cierre"], fecha=x["fecha"]), p.get(x["ticker"]))
            if y.get("sesion") == dia and y.get("dia") is not None:
                xs.append((y["dia"], x["sector"]))
    if len(xs) < 10:
        return None
    s = {}
    for v, k in xs:
        s.setdefault(k, []).append(v)
    s = sorted((sum(v) / len(v), k) for k, v in s.items() if len(v) >= 3)
    return dict(bajan=sum(v < 0 for v, _ in xs), n=len(xs), **({"sec": [s[0][1], round(s[0][0], 1)]} if s else {}))


def titulares(nt, clave, m, dia):
    xs = []
    for z in (nt or {}).get(clave) or []:
        if z["f"][:10] >= dia and (z["tema"] == "cripto" if m == "cripto" else z["tema"] in MACRO):
            xs.append((-bool(re.search(MALAS, z["t"], re.I)) - (z["tema"] == "mercado"), z))
    return [dict(t=z["t"], u=z["u"], s=z["s"]) for _, z in sorted(xs, key=lambda z: z[0])[:3]]


def busca(datos, precios, nt, cfg, hoy, antes):
    """Avisos nuevos de hoy o de la última noche que no estén ya en `antes`."""
    p, ser, sal = precios.get("p", {}), precios.get("i", {}), []
    hechos = {(a["m"], a["ses"]) for a in antes}
    cand = [(m, d["indice"]["nombre"], d["indice"]["t"], d["indice"]) for m, d in datos["mer"].items() if d.get("indice") and m in cfg]     # el Nasdaq no tiene umbrales probados y repetiría el aviso de EE. UU.
    for k in datos["criptos"]:
        if k["ticker"] == "BTC-EUR" and k.get("usd"):
            z = {**k, **k["usd"]}
            cand.append(("cripto", "Bitcoin", "BTC-USD", dict(z, f=z["f"][-len(z["c"]):])))
    for m, nombre, t, x in cand:
        a = mira(x, p.get(t), ser.get(t), cfg[m])
        if a and (m, a["ses"]) not in hechos and a["ses"] >= str(hoy - timedelta(days=1)):
            a = dict(m=m, n=nombre, **a, es=titulares(nt, "n", m, a["ses"]), en=titulares(nt, "en", m, a["ses"]))
            if m != "cripto" and (z := alcance(datos, p, m, a["ses"])):
                a["al"] = z
            sal.append(a)
    return sal


def texto(a, hoy, sectores={}):
    cu = "hoy" if a["ses"] == str(hoy) else f"el {date.fromisoformat(a['ses']):%d/%m}"
    r = [f"📉 {NOM[a['m']]} · {a['n']}: {pct(a['dia'])} {cu}",
         f"{num(a['precio'], 0)} {'$' if a['m'] == 'cripto' else 'puntos'}" + (" al cierre" if a["hora"] == "cierre" else f", a las {a['hora']} de Madrid")]
    if a["peor"] < a["dia"] - .3:
        r.append(f"Llegó a caer un {num(-a['peor'])} %.")
    r.append(f"Desde su máximo de 3 meses: {pct(a['dd'])}")
    r.append("Tendencia: " + ("sigue sobre su media de 200 sesiones (alcista)." if a["alza"] else "está bajo su media de 200 sesiones (bajista)."))
    if z := a.get("al"):
        r.append(f"{'Caída general' if z['bajan'] >= .75 * z['n'] else 'Caída repartida' if z['bajan'] >= .5 * z['n'] else 'Caída concentrada en pocos valores'}: bajan {z['bajan']} de {z['n']}."
                 + (f" Sector más flojo: {sectores.get(z['sec'][0], z['sec'][0])}, {pct(z['sec'][1])}." if "sec" in z and z["sec"][1] < 0 else ""))
    if a["es"]:
        r.append("Titulares (pueden no explicar la caída):\n" + "\n".join(f"• {z['t']} ({z['s']})\n{z['u']}" for z in a["es"]))
    return "\n".join(r)


PIE = "Que caiga no significa que haya tocado fondo. En las pruebas, tras avisos así volvió a cerrar más abajo durante el mes siguiente unas 8 de cada 10 veces, casi igual que tras un día cualquiera. Es información, no una recomendación."
