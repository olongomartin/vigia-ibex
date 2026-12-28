"""Añade un fondo o ETF al catálogo a partir de su ISIN.

  python incluir.py LU2037748774 bonos          lo busca en Yahoo, comprueba sus precios y lo escribe en productos.csv
  python incluir.py LU2037748774 bonos --mirar  solo enseña lo que haría

Lo usa .github/workflows/incluir.yml con las peticiones que salen de la app. Escribe RESPUESTA.md, que se responde en la petición.
"""
import re, sys
from datetime import datetime

import vigia

GRUPOS = {
    "mundo": ("Empresas de muchos países.", "Companies from many countries."),
    "emergentes": ("Bolsa de países emergentes.", "Emerging market stocks."),
    "eeuu": ("Bolsa de EE. UU.", "US stocks."),
    "europa": ("Bolsa europea.", "European stocks."),
    "asia": ("Bolsa de Asia.", "Asian stocks."),
    "sectores": ("Un solo sector o tema: más concentrado que un fondo mundial.", "A single sector or theme: more concentrated than a world fund."),
    "estilos": ("Elige empresas por una característica, como su dividendo o su precio.", "Picks companies by a trait, such as dividends or price."),
    "inmobiliario": ("Empresas inmobiliarias cotizadas.", "Listed property companies."),
    "pequenas": ("Empresas pequeñas. Se mueven más que las grandes.", "Small companies. They move more than large ones."),
    "bonos": ("Deuda de gobiernos o empresas. Si suben los tipos, puede caer.", "Government or company debt. It can fall if rates rise."),
    "monetario": ("Deuda a muy corto plazo. Se mueve muy poco.", "Very short-term debt. It moves very little."),
    "metales": ("Sigue el precio de un metal.", "Tracks the price of a metal."),
    "materias": ("Sigue el precio de materias primas.", "Tracks commodity prices."),
}
# Bolsas en euros, de más a menos negocio
BOLSAS = [".DE", ".AS", ".PA", ".MI", ".MC", ".F"]


class No(Exception):
    """Motivo, en claro, por el que no se puede incluir."""


def isin_ok(i):
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}\d", i):
        return False
    d = "".join(str(int(c, 36)) for c in i)
    return sum(sum(divmod(int(c) * (1 + k % 2), 10)) for k, c in enumerate(reversed(d))) % 10 == 0


def limpia(n):
    """Nombre corto: sin la coletilla legal ni la gama repetida."""
    n = re.sub(r"[|\n\r<>]", " ", n)
    n = re.sub(r"^.*? - (?=\S+ )", "", n) if len(n) > 45 else n
    n = re.sub(r"\b(UCITS|ETF|ETC|DR|Acc|Accumulating|Dist|Distributing|EUR Acc)\b|\((C|D|Acc|Dist)\)|\s-\s*$", " ", n)
    return re.sub(r"\s+", " ", n).strip(" -")[:60].strip()


def busca(isin):
    """Cotizaciones que da Yahoo para el ISIN: primero las de bolsas en euros."""
    import yfinance as yf
    q = [x for x in yf.Search(isin, max_results=20, news_count=0).quotes if x.get("symbol")]
    orden = lambda x: next((k for k, b in enumerate(BOLSAS) if x["symbol"].endswith(b)), 99)
    return sorted(q, key=orden)


def incluye(isin, grupo, hay, cotiza=busca, historico=vigia.yf_historico, info=None):
    if not isin_ok(isin):
        raise No(f"`{isin}` no es un ISIN válido: revisa si falta o sobra algún carácter.")
    ya = next((p for p in hay if p["isin"] == isin), None)
    if ya:
        raise No(f"Ya está en Vigía: **{ya['nombre']}**.")
    if grupo not in GRUPOS:
        raise No("Falta la categoría. Pídelo otra vez desde la app y elígela.")
    q = cotiza(isin)
    if not q:
        raise No("Yahoo no conoce ese ISIN, y es de donde salen los precios.")
    if all(x.get("quoteType") == "EQUITY" for x in q):
        raise No("Es una acción. Para incluirla hacen falta sus cuentas, su sector y su descripción: pídesela a Claude.")
    motivos = []
    for x in q:
        t = x["symbol"]
        if x.get("quoteType") == "EQUITY" or not re.fullmatch(r"[A-Z0-9.\-]{1,20}", t):
            continue
        if any(p["ticker"] == t for p in hay):
            raise No(f"Su cotización, `{t}`, ya está en Vigía.")
        try:
            i = info(t) if info else __import__("yfinance").Ticker(t).info
            if i.get("currency") != "EUR":
                raise ValueError(f"cotiza en {i.get('currency') or 'una moneda que no sé'}, y la app sigue los fondos en euros")
            df = historico(t)
            dias = (vigia.pd.Timestamp(datetime.now(vigia.MADRID).date()) - df.index[-1]).days
            if dias > 12:
                raise ValueError(f"su precio está parado desde {df.index[-1].date()}")
            r = df.Close.pct_change().abs()
            if grupo not in ("metales", "materias") and (r > .15).any() and len(df[r[r > .15].index[-1]:]) <= 520:
                raise ValueError("sus precios tienen saltos imposibles")
            c = i.get("netExpenseRatio")
            es, en = GRUPOS[grupo]
            nom = limpia(i.get("longName") or x.get("longname") or x.get("shortname") or isin)
            return dict(ticker=t, nombre=nom, clase="fondo" if x.get("quoteType") == "MUTUALFUND" or t.startswith("0P") else "etf", grupo=grupo, isin=isin,
                        ter=f"{c:.2f}" if isinstance(c, (int, float)) and 0 < c < 5 else "", indice=nom, es=es, en=en, historico=""), len(df), str(df.index[0].date()), round(float(df.Close.iloc[-1]), 4)
        except (ValueError, KeyError) as e:
            motivos.append(f"- `{t}`: {e}")
    raise No("Yahoo lo conoce, pero no me sirve ninguna de sus cotizaciones:\n" + "\n".join(motivos or ["- ninguna es un fondo o un ETF"]))


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    isin, grupo = re.sub(r"[^A-Z0-9]", "", (a + [""])[0].upper()), (a + ["", ""])[1]
    try:
        p, n, desde, precio = incluye(isin, grupo, vigia.lee_productos())
        print(p, n, desde, precio)
        if "--mirar" not in sys.argv:
            with open(vigia.DIR / "productos.csv", "a", encoding="utf-8", newline="") as fh:
                fh.write("|".join(p[k] for k in ("ticker", "nombre", "clase", "grupo", "isin", "ter", "indice", "es", "en", "historico")) + "\n")
        t, ok = (f"Incluido: **{p['nombre']}** (`{p['ticker']}`), con precios desde {desde}. Saldrá en la app en unos 15 minutos.\n\n"
                 + ("" if p["ter"] else "No he encontrado su comisión anual, así que saldrá sin ella. ") + "La descripción es genérica; Claude puede mejorarla."), True
    except No as e:
        t, ok = f"No se ha podido incluir. {e}", False
    (vigia.DIR / "RESPUESTA.md").write_text(t + "\n", encoding="utf-8")
    print(t)
    sys.exit(0 if ok else 3)


if __name__ == "__main__":
    main()
