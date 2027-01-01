"""Cruces de las medias de 50 y 200 sesiones (cruz de la muerte y cruz dorada) y qué hizo el precio después. Lo enseña Radar, en web/graficos.js.
Con precios sin descontar dividendos, como el gráfico de Radar, para que las fechas coincidan."""
import numpy as np
import pandas as pd

PLAZOS = (63, 126, 252)         # sesiones: 3, 6 y 12 meses
ULTIMOS = 8


def reales(c, div=None):
    """Deshace el ajuste por dividendos de unos cierres. div: importe por acción en su fecha de descuento."""
    if div is None or not len(div):
        return c
    d = div.groupby(level=0).sum()
    f, v, r = 1.0, c.to_numpy(float), np.empty(len(c))
    dd = d.reindex(c.index).fillna(0).to_numpy(float)
    for i in range(len(v) - 1, -1, -1):
        r[i] = v[i] / f
        if i and dd[i] > 0:         # de ahí hacia atrás, el precio ajustado llevaba descontado este pago
            f /= 1 + dd[i] * f / v[i - 1]
    return pd.Series(r, index=c.index)


def cruces(c):
    """[(posición, 1 dorada o -1 de la muerte)] en el primer cierre con la media de 50 al otro lado de la de 200."""
    s = np.sign((c.rolling(50).mean() - c.rolling(200).mean()).to_numpy())
    r, antes = [], 0
    for i, x in enumerate(s):
        if np.isnan(x) or x == 0:
            continue
        if antes and x != antes:
            r.append((i, int(x)))
        antes = x
    return r


def despues(c, i):
    v = c.to_numpy()
    return [round(float(v[i + h] / v[i] - 1) * 100, 1) if i + h < len(v) else None for h in PLAZOS]


def cuenta(xs):
    """Por plazo: [casos, % que bajó, media]."""
    r = []
    for k in range(len(PLAZOS)):
        y = [x[k] for x in xs if x[k] is not None]
        r.append([len(y), round(100 * sum(z < 0 for z in y) / len(y)), round(sum(y) / len(y), 1)] if y else [0, None, None])
    return r


def activo(c):
    """Lo de un activo: desde cuándo hay datos, cómo está ahora, los últimos cruces y la cuenta de cada tipo y de un día cualquiera."""
    if len(c) < 260:
        return None
    x = [(i, t, despues(c, i)) for i, t in cruces(c)]
    cual = [despues(c, i) for i in range(199, len(c), 5)]
    dec = 3 if c.iloc[-1] < 10 else 2
    return dict(d=str(c.index[199].date()), u=[[str(c.index[i].date()), t, round(float(c.iloc[i]), dec), *y] for i, t, y in x[-ULTIMOS:]],
                m=cuenta([y for _, t, y in x if t < 0]), o=cuenta([y for _, t, y in x if t > 0]), q=cuenta(cual)), x, cual


def todos(series, aparte=()):
    """{ticker: cierres} → lo que se publica. En «_», la cuenta de todas las acciones juntas (los índices y los de «aparte», no entran en ella)."""
    r, m, o, q, n = {}, [], [], [], 0
    for t, c in series.items():
        z = activo(c)
        if not z:
            continue
        r[t], x, cual = z
        if not t.startswith("^") and t not in aparte:
            n += 1
            m += [y for _, k, y in x if k < 0]
            o += [y for _, k, y in x if k > 0]
            q += cual
    if n:
        r["_"] = dict(n=n, m=cuenta(m), o=cuenta(o), q=cuenta(q))
    return r
