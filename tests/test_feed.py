"""El feed de precios, sin red."""
import json, sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import feed_precios as F

AH = datetime(2026, 12, 29, 13, 0, tzinfo=F.MADRID)
FX = lambda: {"€": 1, "$": 1.17, "£": .85}
meta = lambda d, v: dict(regularMarketTime=datetime(2026, 12, d, 22, 0, tzinfo=F.MADRID), regularMarketPrice=v)


def bolsa(px=10.0, dia="2026-12-29", hora="12:45", solo=None):
    return lambda tks: ({t: [px, dia, hora] for t in tks[:solo]}, {t: ["09:00", [px]] for t in tks[:solo]})


def test_fondo_coge_lo_mas_nuevo_de_los_dos_sitios():
    c = [("2026-12-22", 14.5568), ("2026-12-23", 14.7068)]
    assert F.valor_fondo(c, meta(24, 14.7613), "2026-12-29") == [14.7613, "2026-12-24", "", 14.7068, "2026-12-23"]       # la ficha va por delante
    assert F.valor_fondo(c, meta(22, 14.5568), "2026-12-29") == [14.7068, "2026-12-23", "", 14.5568, "2026-12-22"]       # o por detrás
    assert F.valor_fondo(c, meta(23, 14.71), "2026-12-29")[0] == 14.7068                                    # el mismo día, el histórico
    assert F.valor_fondo(c, meta(24, 1476.1), "2026-12-29")[1] == "2026-12-23"                              # un salto imposible no entra
    assert F.valor_fondo(c, meta(30, 14.8), "2026-12-29")[1] == "2026-12-23"                                # ni una fecha futura
    assert F.valor_fondo([], meta(24, 5.0), "2026-12-29") == [5.0, "2026-12-24", "", None, None]
    assert F.valor_fondo([], {}, "2026-12-29") is None
    assert F.punto(dict(regularMarketTime=1798146000, regularMarketPrice=2)) == ("2026-12-24", 2.0)


def test_una_pasada_lleva_fondos_y_conserva_lo_que_falta(monkeypatch):
    monkeypatch.delenv("SPARCERO_KEY", raising=False)
    tks, fs = F.catalogo(); assert len(fs) >= 25 and "0P0001CLDK.F" in fs and "BTC-USD" in tks
    a = F.pasada(None, None, AH, bolsa(), lambda x: {t: [5.0, "2026-12-24", "", 4.9, "2026-12-23"] for t in x}, FX)
    assert set(a["p"]) == set(tks) | set(fs) and a["p"][fs[0]][3] == 4.9 and json.loads(json.dumps(a)) == a
    # Falta la mitad menos uno y todos los fondos: conservan precio, día y línea de antes, sin pasar por nuevos
    n = len(tks) // 2 + 1
    b = F.pasada(a, None, AH.replace(hour=14), bolsa(10.5, hora="13:45", solo=n), lambda x: {}, FX)
    assert b["p"][tks[0]] == [10.5, "2026-12-29", "13:45"] and b["p"][tks[-1]] == [10.0, "2026-12-29", "12:45"] and b["i"][tks[-1]] == ["09:00", [10.0]]
    assert b["p"][fs[0]] == [5.0, "2026-12-24", "", 4.9, "2026-12-23"] and b["hora"] > a["hora"]
    # Un dato más viejo no pisa al nuevo, y lo que lleva semanas sin llegar desaparece
    assert F.junta(a, {tks[0]: [9.0, "2026-12-28", "17:30"]}, {}, "2026-12-29")[0][tks[0]][0] == 10.0
    assert F.junta({"p": {"X": [1, "2026-12-01", "17:30"]}}, {}, {}, "2026-12-29")[0] == {}


def test_si_llega_poco_no_se_publica(monkeypatch):
    monkeypatch.delenv("SPARCERO_KEY", raising=False)
    a = F.pasada(None, None, AH, bolsa(), lambda x: {}, FX)
    assert F.pasada(a, None, AH, bolsa(solo=20), lambda x: {}, FX) is None                                  # Yahoo caído
    assert F.pasada(a, None, AH, bolsa(100.0), lambda x: {}, FX) is None                                    # todo multiplicado por diez
    assert F.pasada(a, None, AH, bolsa(), lambda x: {}, lambda: 1 / 0)["fx"] == a["fx"]                     # sin divisas, valen las de antes


def test_horario():
    d = lambda *x: datetime(2026, 12, *x, tzinfo=F.MADRID)
    assert F.abierta(d(29, 9, 0)) and F.abierta(d(29, 22, 0)) and not F.abierta(d(29, 23, 0)) and not F.abierta(d(27, 12, 0))
    assert F.edad({"hora": "2026-12-29T12:50+01:00"}, AH) == 10 and F.edad(None) > 1e8


def test_londres_en_peniques_o_no():
    p, s = {"A.L": [1.3, "d", "h"], "B.L": [12.0, "d", "h"], "C.MC": [1.0, "d", "h"]}, {"A.L": ["09:00", [1.29, 1.3]]}
    F.peniques(p, s, {"A.L": 128.0, "B.L": 11.9, "C.MC": 100.0})
    assert p["A.L"][0] == 130.0 and s["A.L"][1] == [129.0, 130.0] and p["B.L"][0] == 12.0 and p["C.MC"][0] == 1.0


def test_al_abrir_conserva_la_ultima_sesion(monkeypatch):
    import pandas as pd, types
    ix = pd.DatetimeIndex(["2026-12-29 16:20", "2026-12-29 16:25", "2026-12-30 08:00", "2026-12-30 08:05"], tz="UTC")
    n = float("nan")
    df = pd.concat({"A.MC": pd.DataFrame({"Close": [10, 11, n, n]}, ix), "B.DE": pd.DataFrame({"Close": [20, 21, 22, 23]}, ix), "C.DE": pd.DataFrame({"Close": [n] * 4}, ix)}, axis=1)
    pide = {}
    monkeypatch.setitem(sys.modules, "yfinance", types.SimpleNamespace(download=lambda t, **k: pide.update(k) or df))
    p, s = F.trae_bolsa(["A.MC", "B.DE", "C.DE"])
    assert pide["period"] == "2d" and set(p) == {"A.MC", "B.DE"}
    assert p["A.MC"] == [11.0, "2026-12-29", "17:25"] and p["B.DE"] == [23.0, "2026-12-30", "09:05"]
    assert s["B.DE"][0] == "09:00" and s["B.DE"][1] == [23.0]                                            # sin mezclar la sesión de ayer


def test_un_hueco_suelto_no_es_averia(monkeypatch):
    import pytest
    monkeypatch.setattr(sys, "argv", ["feed_precios.py"]); monkeypatch.setattr(F, "cierres_web", lambda: None); monkeypatch.setattr(F, "pasada", lambda *a: None)
    hace = lambda m: dict(hora=(datetime.now(F.MADRID) - F.timedelta(minutes=m)).isoformat())
    monkeypatch.setattr(F, "publicado", lambda: hace(20)); F.main()
    monkeypatch.setattr(F, "publicado", lambda: hace(125))
    with pytest.raises(SystemExit): F.main()
    monkeypatch.setattr(F, "publicado", lambda: hace(300)); F.main()                                       # ya se avisó: no se repite en cada pasada


def test_vigilante(monkeypatch, tmp_path):
    monkeypatch.setattr(F, "DIR", tmp_path); monkeypatch.setattr(sys, "argv", ["feed_precios.py", "--vigila"]); m = tmp_path / "PARADO"; dicho = []; monkeypatch.setattr(F.time, "sleep", lambda s: None)
    hace = lambda x: dict(hora=(datetime.now(F.MADRID) - F.timedelta(minutes=x)).isoformat())
    monkeypatch.setattr(F, "publicado", lambda: hace(100)); F.main(); assert not m.exists()
    monkeypatch.delenv("TELEGRAM_TOKEN", raising=False); monkeypatch.setattr(F, "publicado", lambda: hace(130)); F.main(); assert "cron-job.org" in m.read_text()
    monkeypatch.setattr(F, "telegram", lambda t: dicho.append(t) or True); F.main(); assert m.read_text() == "avisado" and len(dicho) == 1
    monkeypatch.setattr(F, "publicado", lambda: None); F.main(); assert "nunca" in dicho[1]


def test_tabla_y_registro_de_pasadas(monkeypatch):
    monkeypatch.delenv("SPARCERO_KEY", raising=False)
    a = F.pasada(None, None, AH, bolsa(), lambda x: {}, FX); b = F.pasada(a, None, AH.replace(minute=15), bolsa(solo=250), lambda x: {}, FX)
    assert len(a["pas"]) == 1 and b["pas"] == [a["pas"][0], a["pas"][0] + 15] and a["falta"] == [] and len(b["falta"]) == len(F.catalogo()[0]) - 250
    assert F.pasada(b, None, AH.replace(day=30, minute=5), bolsa(dia="2026-12-30"), lambda x: {}, FX)["pas"][0] == b["pas"][1]        # solo 24 horas
    o = dict(hora="H", p={"SAN.MC": [10.5, "2026-12-30", "10:00"], "0P0001CLDK.F": [14.7786, "2026-12-28", "", 14.7613, "2026-12-24"], "HSBA.L": [1234.0, "2026-12-30", "10:00"]}, a={"SAN.MC": [10.0, "2026-12-29"], "HSBA.L": [12.0, "2026-12-29"]}, raros=["HSBA.L"], s2=None, b={"SAN.MC": [10.0, None, 12.0, None], "HSBA.L": [1.0, 1.0, 1.0, 1.0]})
    t = F.tabla(o, F.fichas()); assert t[0] == "\ufeff" and len(t.split("\r\n")) == 5
    assert "SAN.MC;Santander;accion;es;ES0113900J37;10,5;EUR;2026-12-30;10:00;5,00;10;2026-12-29;;H;Yahoo Finance;5,00;;-12,50;" in t
    assert "0P0001CLDK.F;Fidelity MSCI World;fondo;mundo;IE00BYX5NX33;14,7786;EUR;2026-12-28;;0,12;14,7613;2026-12-24;;H;Yahoo Finance" in t and ";1234;GBP;2026-12-30;10:00;;12;2026-12-29;si;H" in t


def test_valor_anterior_si_la_fuente_se_salta_un_dia():
    z = [14.7786, "2026-12-28", "", 14.7068, "2026-12-23"]
    bien = [14.7786, "2026-12-28", "", 14.7613, "2026-12-24"]
    assert F.con_anterior(z, [14.7613, "2026-12-24", "", 14.7068, "2026-12-23"]) == bien                  # lo publicado ayer llena el hueco
    assert F.con_anterior(z, bien) == bien                                                                # y se conserva en las pasadas siguientes
    assert F.con_anterior(bien, z) == bien and F.con_anterior(z, None) == z
    assert F.con_anterior(z, [14.7786, "2026-12-28", "", 14.7068]) == z                                   # formato de la 16.2, sin día


def test_fichas_cubren_todo_el_feed():
    tks, fs = F.catalogo(); c = F.fichas()
    assert set(tks) | set(fs) == set(c) and all(len(x) == 5 and x[0] and x[1] in ("accion", "etf", "fondo", "cripto", "indice") and x[4] in ("EUR", "USD", "GBP", "puntos") for x in c.values())
    assert sorted(t for t in c if c[t][1] == "indice") == sorted([t for t in tks if t[0] == "^"] + ["FTSEMIB.MI"]) and c["^IBEX"][4] == "puntos"
    assert c["0P0001CLDK.F"][3] == "IE00BYX5NX33" and [c[t][4] for t in ("SAN.MC", "HSBA.L", "IHG.L", "AAPL", "BTC-USD")] == ["EUR", "GBP", "USD", "USD", "USD"]


def test_un_precio_conservado_guarda_su_fuente(monkeypatch):
    monkeypatch.delenv("SPARCERO_KEY", raising=False)
    a = F.pasada(None, None, AH, bolsa(), lambda x: {}, FX); assert a["s2"] is None
    t = F.catalogo()[0]; a["s2"] = [t[0], t[-1]]
    assert F.pasada(a, None, AH.replace(hour=14), bolsa(10.5, hora="13:45", solo=len(t) - 5), lambda x: {}, FX)["s2"] == [t[-1]]


def test_historico_se_une_sin_mezclar_escalas():
    n = {"2026-12-24": 10.0, "2026-12-29": 11.0, "2026-12-30": 11.5}
    assert F.une(n, {"2026-12-24": 10.0, "2026-12-28": 10.8}, 11.4, "2026-12-30") == {"2026-12-24": 10.0, "2026-12-28": 10.8, "2026-12-29": 11.0}   # rellena el hueco y no guarda el día en curso
    assert F.une(n, {"2026-12-24": 100.0, "2026-12-28": 108.0}, 11.4, "2026-12-30") == {"2026-12-24": 10.0, "2026-12-29": 11.0}                  # división de acciones
    assert F.une({"2026-12-29": 1100.0}, {}, 11.4, "2026-12-30") == {"2026-12-29": 11.0}                                                        # venía en peniques
    assert F.une({}, {"2024-01-02": 5.0, "2026-12-28": 10.8}, 11.0, "2026-12-30") == {"2026-12-28": 10.8}
    assert F.une({"2026-12-22": 10.0, "2026-12-23": 1000.0, "2026-12-24": 10.1}, {}, 10.2, "2026-12-30") == {"2026-12-22": 10.0, "2026-12-24": 10.1}


def test_variacion_del_dia_contra_el_cierre_anterior():
    z = lambda v, d: {"p": {"A": [v, d, "10:00"], "F": [5.0, d, "", 4.9, "x"]}}
    H = {"2026-12-28": 9.0, "2026-12-29": 10.0}
    assert F.anteriores(z(11.0, "2026-12-30"), None, lambda t: H, False) == {"A": [10.0, "2026-12-29"]}
    # Cambia el día: el cierre oficial manda sobre la última pasada, y si aún no ha llegado vale esta
    assert F.anteriores(z(11.0, "2026-12-30"), {**z(9.9, "2026-12-29"), "a": {"A": [9.0, "2026-12-28"]}}, lambda t: H, False)["A"] == [10.0, "2026-12-29"]
    m = F.anteriores(z(11.0, "2026-12-30"), z(9.9, "2026-12-29"), lambda t: {"2026-12-28": 9.0}, False); assert m["A"] == [9.9, "2026-12-29"]
    # El mismo día se conserva, y no la pisa un histórico más atrasado
    assert F.anteriores(z(11.2, "2026-12-30"), {**z(11.0, "2026-12-30"), "a": m}, lambda t: 1 / 0, False) == m
    assert F.anteriores(z(11.2, "2026-12-30"), {**z(11.0, "2026-12-30"), "a": m}, lambda t: {"2026-12-28": 9.0}, True) == m


def test_el_historico_viaja_de_una_pasada_a_otra(tmp_path, monkeypatch):
    import subprocess
    g = lambda *a: subprocess.run(["git", *a], check=True, capture_output=True, text=True, cwd=tmp_path).stdout
    g("init", "-q", "--bare", "r.git"); g("init", "-q", "w"); monkeypatch.setattr(F, "fichas", lambda: {}); monkeypatch.setattr(F, "DIR", tmp_path / "w")
    F.git("remote", "add", "origin", str(tmp_path / "r.git"))
    o = lambda h, d="2026-12-30": dict(hora=f"{d}T{h}+01:00", p={"^A": [11.0, d, h]})
    a = o("10:00"); h = F.con_historia(a, None, datetime(2026, 12, 30, 10, tzinfo=F.MADRID), lambda t: {"^A": {"2026-12-29": 10.0}}, lambda t: {}); F.publica(a, h)
    assert F.publicado() == a and a["a"] == {"^A": [10.0, "2026-12-29"]} and F.lee_hist("^A") == {"2026-12-29": 10.0}
    # Sin renovar: el árbol del histórico sigue; y si la fuente falla al renovar, también
    b = o("10:15"); assert F.con_historia(b, a, datetime(2026, 12, 30, 10, 15, tzinfo=F.MADRID), lambda t: 1 / 0) is None; F.publica(b)
    assert F.publicado()["a"] == a["a"] and F.lee_hist("^A") == {"2026-12-29": 10.0}
    c = o("18:00"); assert F.con_historia(c, b, datetime(2026, 12, 30, 18, tzinfo=F.MADRID), lambda t: {}) is None and c["hist"] == a["hist"]
    d = o("09:15", "2026-12-31"); h = F.con_historia(d, c, datetime(2026, 12, 31, 9, 15, tzinfo=F.MADRID), lambda t: {"^A": {"2026-12-29": 10.0, "2026-12-30": 11.1}}); F.publica(d, h)
    assert F.publicado()["a"] == {"^A": [11.1, "2026-12-30"]} and len(F.lee_hist("^A")) == 2 and g("-C", "r.git", "rev-list", "--count", "precios").strip() == "1"


def test_compass_no_mezcla_libras_y_dolares():
    o = dict(p={"CPG.L": [31.0, "2026-12-30", "10:00"]})
    h = F.con_historia(o, None, AH.replace(day=30), lambda t: {"CPG.L": {"2025-12-31": 23.64, "2026-01-02": 31.444}}, lambda t: {"2025-12-30": 23.7})
    assert h == {"CPG.L": {"2026-01-02": 31.444}}


def test_bases_de_cada_plazo():
    h = {"2025-12-29": 1.0, "2025-12-30": 2.0, "2025-12-31": 3.0, "2026-06-26": 4.0, "2026-11-27": 5.0, "2026-12-29": 6.0}
    assert F.bases(h, "2026-12-30") == [5.0, 4.0, 3.0, 2.0]
    assert F.bases({"2026-01-02": 9.0, "2026-05-01": 8.0}, "2026-12-30") == [None] * 4                       # ni inventa ni coge uno lejano
    assert F.bases({"2026-02-27": 7.0}, "2026-03-31")[0] == 7.0


def test_velas_en_proporcion_al_cierre():
    import pandas as pd
    i = pd.to_datetime(["2026-12-28", "2026-12-29", "2026-12-30"]); n = float("nan")
    F.VELA.clear(); F.guarda_velas("A.L", pd.DataFrame(dict(Open=[100, 102., 50], High=[103, 104., 40], Low=[99, 101., 30], Close=[102, 103., 45], Volume=[5, n, 1]), index=i))
    r = F.velas("A.L", {"2026-12-24": 1.0, "2026-12-28": 1.02, "2026-12-29": 1.03, "2026-12-30": .45})       # en peniques la fuente, en libras lo guardado; la última vela es imposible
    assert r == dict(t="A.L", d=["2026-12-24", "2026-12-28", "2026-12-29", "2026-12-30"], c=[1.0, 1.02, 1.03, .45], o=[None, 1.0, 1.02, None], h=[None, 1.03, 1.04, None], l=[None, .99, 1.01, None], v=[None, 5, None, None])
    F.guarda_velas("F", pd.DataFrame(dict(Open=[1.], High=[1.], Low=[1.], Close=[1.], Volume=[0]), index=i[:1])); assert F.velas("F", {"2026-12-28": 1.0}) == dict(t="F", d=["2026-12-28"], c=[1.0]); F.VELA.clear()


def test_un_activo_nuevo_pide_su_historico():
    ah = datetime(2026, 12, 30, 10, tzinfo=F.MADRID); p = lambda *t: dict(hora=ah.isoformat(), p={x: [10.5, "2026-12-30", "10:00"] for x in t}); tr = lambda ts: {t: {"2026-12-29": 10.0} for t in ts}
    a = p("^A"); F.con_historia(a, None, ah, tr, lambda t: {}); b = p("^A"); assert F.con_historia(b, a, ah, lambda t: 1 / 0, lambda t: {}) is None
    c = p("^A", "^B"); assert "^B" in F.con_historia(c, b, ah, tr, lambda t: {}) and c["a"]["^B"] == [10.0, "2026-12-29"]


def test_paris_y_milan_solo_en_radar(monkeypatch):
    import csv
    import vigia
    c, tks = F.fichas(), F.catalogo()[0]; ra = [x["ticker"] for x in F.lee_radar()]
    assert [sum(v[1] == "accion" and v[2] == m for v in c.values()) for m in ("fr", "it")] == [40, 40] and set(ra) <= set(tks) and len(tks) == len(set(tks))
    assert c["MC.PA"] == ["LVMH", "accion", "fr", "FR0000121014", "EUR"] and c["^FCHI"][1:3] == ["indice", ""] and c["FTSEMIB.MI"][4] == "puntos" and F.isines()["ENI.MI"] == "IT0003132476"
    with open(F.DIR / "valores.csv", encoding="utf-8-sig", newline="") as fh: assert not set(ra) & {x["ticker"] for x in csv.DictReader(fh)}          # Vigía no las ve
    # Un salto imposible se marca aunque el análisis de Vigía no tenga su cierre
    monkeypatch.delenv("SPARCERO_KEY", raising=False); a = F.pasada(None, None, AH, bolsa(), lambda x: {}, FX)
    b = lambda ts: (lambda p, s: ({**p, "MC.PA": [99.0, *p["MC.PA"][1:]]}, s))(*bolsa()(ts))
    assert F.pasada(a, {"ITX.MC": a["p"]["ITX.MC"][0]}, AH.replace(hour=14), b, lambda x: {}, FX)["raros"] == ["MC.PA"]


def test_diez_anios_de_velas(monkeypatch):
    import pytest
    ds = [f"{y}-06-{d:02}" for y in range(2017, 2027) for d in range(1, 29)]; pide = []
    monkeypatch.setattr(F, "publicado", lambda: dict(p={t: [10.0, "2026-12-30", "17:30"] for t in F.catalogo()[0]}))
    def trae(tks, n): pide.append((len(tks), n)); return {t: {d: 10.0 for d in ds} for t in tks}
    r = F.largo(trae, False)          # falta CPG.L, que cambió de moneda en 2026 y aún tiene pocos días
    assert len(r) == len(F.catalogo()[0]) - 1 and {n for _, n in pide} == {10} and max(k for k, _ in pide) <= 80
    assert r["ITX.MC.json"]["d"][0] >= "2017" and len(r["ITX.MC.json"]["c"]) == len(r["ITX.MC.json"]["d"]) > 200
    with pytest.raises(SystemExit): F.largo(lambda tks, n: {}, False)


def test_picos_salteados_no_rompen_el_historico():
    v = {"2026-01-01": 10, "2026-01-02": 99, "2026-01-05": 10, "2026-01-06": 99, "2026-01-07": 10, "2026-01-08": 1, "2026-01-09": 99, "2026-01-12": 10, "2026-01-13": 10.5}
    r = F.une(v, {}, 10.0, "2026-12-30"); assert [r[d] for d in ("2026-01-01", "2026-01-05", "2026-01-07", "2026-01-13")] == [10, 10, 10, 10.5] and "2026-01-02" not in r and "2026-01-06" not in r and F.une({}, {}, 10.0, "2026-12-30") == {}
