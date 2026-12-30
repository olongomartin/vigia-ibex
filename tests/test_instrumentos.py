"""Instrument Data: el maestro, las listas que salen de él y la pasada diaria."""
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
import feed_instrumentos as I
import feed_precios as F

AH = datetime(2026, 12, 30, 6, tzinfo=I.MADRID)


def test_maestro_sin_errores_y_listas_al_dia():
    ms = I.lee_maestro()
    assert I.controla(ms) == [] and len(ms) > 290
    for f, t in I.listas(ms).items():
        assert (I.DIR / f).read_text(encoding="utf-8") == t, f"{f} no sale del maestro: python feed_instrumentos.py --listas"


def test_los_dos_feeds_hablan_de_lo_mismo():
    fi, ms = F.fichas(), I.lee_maestro()
    assert {m["ticker"] for m in ms} == {t for t in fi if not t.endswith("-USD")}
    assert [m["ticker"] for m in ms if fi[m["ticker"]][:2] != [m["nombre"], m["tipo"]] or fi[m["ticker"]][3] != m["isin"] or m["moneda"] and fi[m["ticker"]][4] != m["moneda"]] == []


def test_controles():
    b = I.lee_maestro()[:3]
    c = lambda **k: I.controla([b[0], b[1], {**b[2], **k}])
    assert c() == [] and "ISIN incorrecto" in c(isin="ES0105046018")[0] and "ticker repetido" in c(ticker=b[0]["ticker"])[0] and "id repetido" in c(id="I0001")[0]
    assert "falta sector" in c(sector="")[0] and "tipo desconocido" in c(tipo="bono")[0] and "comisión incorrecta" in c(ter="0,2")[0]
    assert "no tiene" in I.controla(I.lee_maestro("|".join(I.CAMPOS) + "\nI0001|A|B\n"))[0]


def test_alta_de_un_fondo(tmp_path, monkeypatch):
    monkeypatch.setattr(I, "DIR", tmp_path); ms = I.lee_maestro((Path(__file__).parent.parent / I.MAESTRO).read_text(encoding="utf-8"))
    (tmp_path / "instrumentos").mkdir(); (tmp_path / I.MAESTRO).write_text("|".join(I.CAMPOS) + "\n" + "".join("|".join(m[k] for k in I.CAMPOS) + "\n" for m in ms), encoding="utf-8")
    p = dict(ticker="AAA.DE", nombre="Prueba", clase="etf", grupo="mundo", isin="IE00B3RBWM25", ter="0.12", indice="X", es="a", en="b", historico="")
    n = I.alta(p); d = I.lee_maestro()
    assert int(n[1:]) == max(int(m["id"][1:]) for m in ms) + 1 and d[-1]["tipo"] == "etf" and d[-1]["moneda"] == "EUR" and I.controla(d) == []
    assert (tmp_path / "productos.csv").read_text(encoding="utf-8").endswith("AAA.DE|Prueba|etf|mundo|IE00B3RBWM25|0.12|X|a|b|\n")
    with pytest.raises(ValueError): I.alta(p)


def test_empresa_sin_nada_que_lleve_el_precio():
    q = dict(currency="GBp", currentPrice=1217.0, forwardPE=8.730607, marketCap=207634399232, longName="HSBC", country="United Kingdom", website="https://www.hsbc.com", returnOnEquity=.12, exDividendDate=1802000000, financialCurrency="USD")
    y = I.de_empresa(q, "2026-12-30")
    assert y["mon"] == "GBP" and abs(y["bpa"] - 1.39395) < 1e-4 and abs(y["acciones"] / 17061168030 - 1) < .001 and y["roe"] == 12.0 and "pe" not in y and "ok" not in y
    assert I.de_empresa({**q, "website": "javascript:alert(1)"}, "2026-12-30")["web"] is None
    f = I.de_fondo(dict(currency="EUR", longName="F", annualReportExpenseRatio=.0011999, fundInceptionDate=1547510400), [["AAPL", "Apple", .0579], ["X", "Y", float("nan")]], {"technology": .28, "energy": 0})
    assert f["terf"] == .12 and f["inicio"] == "2019-01-15" and f["top"] == [["AAPL", "Apple", 5.79]] and f["pesos"] == {"technology": 28.0}


def test_pasada_diaria():
    ms = [m for m in I.lee_maestro() if m["ticker"] in ("ITX.MC", "ACS.MC", "LYXIB.MC", "4GLD.DE", "BTC-EUR")]; pide = []
    def trae(m, hoy):
        pide.append(m["ticker"])
        if m["ticker"] == "ACS.MC": raise OSError
        return dict(pais="Spain", mon="EUR", res=["2027-03-10", False]) if m["tipo"] == "accion" else dict(mon="EUR", terf=.55)
    k = dict(trae=trae, cuentas=lambda m: dict(p=7, n=9), divs=lambda e, h: {"ITX.MC": dict(t=1.75, u=[], a=[])})
    antes = dict(i={"ACS.MC": dict(y=dict(pais="Spain", mon="EUR", dia="2026-12-20"))})
    o, toca, n = I.pasada(ms, antes, AH, **k); i = o["i"]
    assert (toca, n) == (4, 3) and i["ITX.MC"]["id"] == next(m["id"] for m in ms if m["ticker"] == "ITX.MC") and i["ITX.MC"]["y"]["fs"]["p"] == 7 and i["ITX.MC"]["y"]["dv"]["t"] == 1.75 and "av" not in i["ITX.MC"]
    assert i["ACS.MC"]["y"]["pais"] == "Spain" and i["ACS.MC"]["av"] == ["Sin datos nuevos desde el 20/12/2026"]                       # la fuente falla: se queda lo que había
    assert i["LYXIB.MC"]["av"] == ["Comisión: aquí 0,30 % y en la fuente 0,55 %"] and i["4GLD.DE"]["av"] == ["Falta la comisión: la fuente dice 0,55 %"] and "y" not in i["BTC-EUR"]
    # El mismo día solo repite lo que faltó; al siguiente, una fecha de resultados que ya no viene desaparece
    pide.clear(); o2, _, _ = I.pasada(ms, o, AH.replace(hour=8), **k); assert pide == ["ACS.MC"] and o2["i"]["ITX.MC"] == i["ITX.MC"]
    o3, _, _ = I.pasada(ms, o, AH.replace(day=31), **{**k, "trae": lambda m, h: dict(mon="EUR")}); assert "res" not in o3["i"]["ITX.MC"]["y"] and o3["i"]["ITX.MC"]["y"]["pais"] == "Spain"
    t = I.tabla(o).split("\r\n"); assert len(t) == 7 and all(x.count(";") == 20 for x in t[:-1]) and "Inditex;accion;es;EUR;ES0148396007" in I.tabla(o)
