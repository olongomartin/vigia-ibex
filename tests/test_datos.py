"""Datos y cálculos que no necesitan navegador."""
import csv, sys

import pytest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import vigia


def lee(f, sep=","):
    with open(vigia.DIR / f, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh, delimiter=sep, quoting=csv.QUOTE_NONE if sep == "|" else csv.QUOTE_MINIMAL))


def isin_ok(i):
    d = "".join(str(int(c, 36)) for c in i)
    s = sum(sum(divmod(int(c) * (1 + k % 2), 10)) for k, c in enumerate(reversed(d)))
    return len(i) == 12 and s % 10 == 0


def test_isin_validos_y_sin_repetir():
    xs = [x["isin"] for x in lee("isin.csv")] + [p["isin"] for p in lee("productos.csv", "|") if p["isin"]]
    assert [i for i in xs if not isin_ok(i)] == []
    assert {i for i in xs if xs.count(i) > 1} == {"NL0015001FS8"} and xs.count("NL0015001FS8") == 2      # Ferrovial: Madrid y Nasdaq, el mismo título


def test_cada_valor_tiene_isin_y_descripcion():
    v = {x["ticker"] for x in lee("valores.csv") if x["sector"]}
    assert v - {x["ticker"] for x in lee("isin.csv")} == set()
    assert v - {x["ticker"] for x in lee("descripciones.csv", "|")} == set()


def test_precio_raro_se_marca():
    c = {"A": 10, "B": 10, "BTC-EUR": 100}
    assert vigia.precios_raros({"A": [10.5, "", ""], "B": [5, "", ""], "BTC-EUR": [60, "", ""], "N": [3, "", ""]}, c) == ["B"]
    assert vigia.precios_raros({"A": [0, "", ""], "BTC-EUR": [40, "", ""]}, c) == ["A", "BTC-EUR"]


def test_analisis_incompleto_no_sustituye():
    ant = {"filas": [{"mer": "es"}] * 10 + [{"mer": "us"}] * 10}
    assert vigia.completo([{"mer": "es"}] * 9 + [{"mer": "us"}] * 10, ant) == []
    assert vigia.completo([{"mer": "es"}] * 10 + [{"mer": "us"}] * 3, ant) == ["us"]
    assert vigia.completo([{"mer": "es"}], {}) == []


def test_comprimir_numeros_y_fechas():
    f = [f"2026-{m:02}-{d:02}" for m in (1, 2, 3) for d in range(1, 21)]
    r = vigia.empaca({"a": [None] * 5 + [10.25, 10.3, None, 9.9] * 12, "f": f, "g": list(f), "corta": [1, 2], "txt": ["x"] * 50})
    assert r["a"]["~"][0] == 2 and r["f"] == r["g"] == {"~f": 0} and len(r["~cal"]) == 1
    assert r["corta"] == [1, 2] and r["txt"] == ["x"] * 50


def test_separar_analisis_e_info():
    a, i = vigia.separa({"gen": 1, "filas": [{"ticker": "A", "nombre": "Aa", "isin": None, "c": [1]}], "prods": [], "criptos": [{"ticker": "B", "nombre": "Bb", "r": 1}]})
    assert a == {"gen": 1, "filas": [{"ticker": "A", "c": [1]}], "prods": [], "criptos": [{"ticker": "B", "r": 1}]}
    assert i == {"filas": {"A": {"nombre": "Aa", "isin": None}}, "prods": {}, "criptos": {"B": {"nombre": "Bb"}}}


def test_modulos_sin_nombres_repetidos():
    """Todos los módulos comparten ámbito: una función repetida pisa a la otra sin avisar."""
    import re
    ns = [n for f in sorted((vigia.DIR / "web/js").glob("*.js")) for n in re.findall(r"^(?:async )?function (\w+)", f.read_text(encoding="utf-8"), re.M)]
    assert len(ns) > 100 and sorted({n for n in ns if ns.count(n) > 1}) == []
    assert "function" not in (vigia.DIR / "web/index.html").read_text(encoding="utf-8").split("<style>")[1]


def test_segunda_fuente():
    import fuente2
    from datetime import datetime
    ah = datetime(2026, 12, 28, 16, 0, tzinfo=fuente2.MADRID); h = ah.timestamp() - 1200
    z = lambda b, m, v, t=h: {b: {m: {"p": v, "t": t}}}
    y = lambda v: [v, "2026-12-28", "15:40"]
    isin = {"SUBE.MC": "I1", "MAL.DE": "I2", "FALTA.L": "I3", "USA": "I4", "SOLO": "I5", "VIEJO.DE": "I6", "PENI.L": "I7"}
    cie = {"SUBE.MC": 10, "MAL.DE": 100, "FALTA.L": 5, "USA": 100, "SOLO": 100, "VIEJO.DE": 50, "PENI.L": 5}
    trae = lambda xs: {"I1": z("BMEX", "EUR", 15.1), "I2": z("XETR", "EUR", 101), "I3": z("XLON", "GBX", 510), "I4": z("XETR", "EUR", 120), "I6": z("XETR", "EUR", 51, h - 9 * 86400), "I7": z("XLON", "GBP", 505)}
    p, q, s2, txt = fuente2.revisa({"SUBE.MC": y(15), "MAL.DE": y(10), "USA": y(141), "SOLO": y(300)}, cie, ["SUBE.MC", "MAL.DE", "USA", "SOLO"], isin, 1.17, trae, ah)
    assert q == ["SOLO"]                                  # nadie lo confirma: sigue marcado
    assert p["SUBE.MC"][0] == 15 and p["MAL.DE"] == [101, "2026-12-28", "15:40"] and p["USA"][0] == 141
    assert p["FALTA.L"][0] == 5.1 and p["PENI.L"][0] == 5.05 and "VIEJO.DE" not in p
    assert s2 == ["FALTA.L", "MAL.DE", "PENI.L"]


def test_segunda_fuente_nunca_rompe(monkeypatch, capsys):
    import fuente2
    monkeypatch.delenv("SPARCERO_KEY", raising=False)
    assert fuente2.cruza({"A": [1]}, {}, ["A"], {}, 1) == ({"A": [1]}, ["A"], None)
    monkeypatch.setenv("SPARCERO_KEY", "SECRETA")
    monkeypatch.setattr(fuente2, "pide", lambda *a: 1 / 0)
    assert fuente2.cruza({"A": [1]}, {}, ["A"], {"A": "X"}, 1) == ({"A": [1]}, ["A"], None)
    assert "SECRETA" not in capsys.readouterr().out


def test_todos_los_europeos_tienen_bolsa_en_la_segunda_fuente():
    import fuente2
    i = vigia.isines(); eu = [t for t in i if "." in t]
    assert len(eu) > 150 and [t for t in eu if t.rsplit(".", 1)[-1] not in fuente2.BOLSA] == []


def test_incluir_por_isin():
    import incluir, pytest
    pd = vigia.pd; hoy = pd.Timestamp.now().normalize()
    def serie(n=900, hasta=hoy, salto=False):
        c = pd.Series([100 + i * .01 for i in range(n)], index=pd.bdate_range(end=hasta, periods=n))
        if salto: c.iloc[-100:] *= 2
        return pd.DataFrame({"Close": c})
    q = [dict(symbol="AAA.DE", quoteType="ETF"), dict(symbol="BBB.PA", quoteType="ETF")]
    inf = lambda t: dict(currency="USD" if t == "AAA.DE" else "EUR", longName="Amundi | Prueba UCITS ETF DR (C)", netExpenseRatio=.12)
    f = lambda isin="IE00B3RBWM25", g="mundo", hay=(), cot=q, h=lambda t: serie(), i=inf: incluir.incluye(isin, g, list(hay), lambda _: cot, h, i)[0]
    p = f(); assert (p["ticker"], p["nombre"], p["ter"], p["clase"]) == ("BBB.PA", "Amundi Prueba", "0.12", "etf")      # la primera no está en euros
    assert not any("|" in v for v in p.values())
    for k in (dict(isin="IE00B3RBWM26"), dict(g="X"), dict(cot=[]), dict(cot=[dict(symbol="X.DE", quoteType="EQUITY")]), dict(hay=[dict(isin="IE00B3RBWM25", nombre="Ya", ticker="Z")]),
              dict(h=lambda t: serie(hasta=hoy - pd.Timedelta(days=40))), dict(h=lambda t: serie(salto=True)), dict(cot=[dict(symbol="A|B.DE", quoteType="ETF")])):
        with pytest.raises(incluir.No):
            f(**k)


def test_nasdaq_aparte():
    import resumen
    v = lee("valores.csv"); nq = [x for x in v if vigia.en_nasdaq(x["grupo"]) and x["sector"]]
    assert len(nq) == 100 and {x["mercado"] for x in nq} == {"us"} and sum(vigia.en_nasdaq(x["grupo"]) == 1 for x in nq) == 21
    f = lambda t, nq, d: dict(ticker=t, nombre=t, mer="us", c=[100.0] * 5 + [100 + d], cierre=100 + d, fecha="2026-12-30", fund=None, **({"nq": nq} if nq else {}))
    fs = [f"2026-12-{k}" for k in (22, 23, 24, 28, 29, 30)]
    ix = lambda n, t: dict(nombre=n, t=t, f=fs, c=[1.0] * 6, cierre=1.0, fecha="2026-12-30")
    d = dict(gen="2026-12-30T23:00+01:00", criptos=[], filas=[f("KO", 0, 1), f("NVDA", 1, 2), f("MU", 2, 3)], mer=dict(us=dict(indice=ix("S&P 500", "^GSPC"), f=fs), nq=dict(indice=ix("Nasdaq 100", "^NDX"), f=fs)))
    assert [vigia.casa(x) for x in d["filas"]] == ["us", "us", "nq"]
    resumen.materias, antes = lambda: [], resumen.materias
    try:
        r = resumen.entrada(d, None, None)
    finally:
        resumen.materias = antes
    assert r["mercados"]["us"]["suben"] == 2 and r["mercados"]["nq"]["suben"] == 2 and [list(x[1:]) for x in r["top"]["suben"]] == [["MU", "us"], ["NVDA", "us"], ["KO", "us"]]


def test_empresa_recien_llegada():
    df = vigia.inventar(3).iloc[-40:]; x = vigia.reciente("X", "X", df)
    assert x["rec"] == 40 and x["dist"] is None and 0 < x["stop"] < x["cierre"] and len(x["c"]) == len(x["f"]) == len(x["m"])
    assert vigia.reciente("X", "X", df.iloc[-6:])["stop"] > 0
    with pytest.raises(ValueError):
        vigia.reciente("X", "X", df.iloc[-3:])
