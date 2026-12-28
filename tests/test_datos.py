"""Datos y cálculos que no necesitan navegador."""
import csv, sys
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
    assert len(xs) == len(set(xs))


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
