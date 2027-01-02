"""La app en un móvil simulado, con precios inventados. Antes: python vigia.py --demo"""
import functools, http.server, json, re, shutil, sys, threading, time
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

R = Path(__file__).parent.parent
sys.path.insert(0, str(R))
import vigia

OP = dict(cla="accion", mer="es", mon="€", fx=1, id="a1", t="SAN.MC", nombre="Santander", tipo="real", plat="tr", fecha="2026-11-02", n=10, ent=5, stop=4.5, obj=None, cierre=None)
VIEJA = dict(v=1, idioma="es", cambios=2, fav=["SAN.MC"], ops=[OP, dict(OP, id="a2", t="BBVA.MC", nombre="BBVA")])      # formato anterior a la 12.4
OBJ = dict(vigia="objetivo", v=1, fecha="2026-12-28", resumen="Prueba <b>x</b>", anios=5, caida=50, uso="activa", tamano=dict(euros=5000, meses=24), ahorro_dentro=False,
           fuera=[dict(tipo="jubilacion", nombre="<img src=x onerror=window.MALO=1>", anios=17)], reparto=dict(nuc=55, seg=5, acc=20, otr=20), plazos=dict(largo=80, medio=10, corto=10),
           corto=dict(operaciones=2, perdida=10), limites=dict(valor=10, sector=25, perdida_compra=1, perdida_total=5), evitar_sectores=[], mercados=["es"], cripto=True, reglas=["Una <i>regla</i>"])


@pytest.fixture(scope="session")
def web(tmp_path_factory):
    """Un sitio como el publicado: la app, /pruebas/ y los datos inventados."""
    raiz = tmp_path_factory.mktemp("w"); s = raiz / "vigia-ibex"
    vigia.montar_web(R / "web", s); vigia.montar_web(R / "web", s / "pruebas")
    d = json.loads(re.search(r"const INLINE=(\{.*\});\n", (R / "demo.html").read_text(encoding="utf-8")).group(1))
    for k in ("precios", "noticias", "caidas", "lab", "max", "cruces"):
        (s / f"{k}.json").write_text(json.dumps(d.pop(k)), encoding="utf-8")
    d["demo"] = False
    (s / "datos.json").write_text(json.dumps(d), encoding="utf-8")
    vigia.sella(s)

    class H(http.server.SimpleHTTPRequestHandler):
        log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(raiz)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://localhost:{srv.server_port}/vigia-ibex/", s
    srv.shutdown()


@pytest.fixture(scope="session")
def nav():
    with sync_playwright() as p:
        b = p.chromium.launch(); yield b; b.close()


@pytest.fixture
def abre(nav, web):
    cs, err = [], []

    def f(guardado=None, ruta="", clave="vigia"):
        c = nav.new_context(viewport=dict(width=390, height=844), is_mobile=True, has_touch=True, locale="es-ES"); cs.append(c)
        c.route(lambda u: "localhost" not in u, lambda r: r.abort())
        g = c.new_page(); g.on("pageerror", lambda e: err.append(str(e))); g.on("dialog", lambda d: d.accept())
        if guardado is not None:
            g.goto(web[0] + "manifest.json"); g.evaluate("([k,v])=>localStorage.setItem(k,v)", [clave, guardado if isinstance(guardado, str) else json.dumps(guardado)])
        g.goto(web[0] + ruta); g.wait_for_selector("nav:not([hidden])", timeout=20000)
        return g
    yield f
    [c.close() for c in cs]
    assert err == []


def texto(g):
    return g.inner_text("#m")


def perfil(g, k):
    g.evaluate("k=>{vista='perfil';pf=k;pinta()}", k)


@pytest.mark.parametrize("idioma", ["es", "en"])
@pytest.mark.parametrize("mod", ["completo", "sencillo"])
def test_todas_las_pantallas(abre, idioma, mod):
    g = abre(dict(VIEJA, idioma=idioma, mod=mod))
    for v in g.evaluate("[...document.querySelectorAll('nav button:not([hidden])')].map(b=>b.dataset.v)") + ["guia", "perfil"]:
        g.evaluate("v=>{vista=v;pf=null;pinta()}", v)
        assert len(texto(g)) > 80 and g.locator("[data-a=recarga]").count() == 0, v
        assert g.evaluate("document.documentElement.scrollWidth") <= 390, v
    for k in g.evaluate("Object.keys(PF())"):
        perfil(g, k)
        assert g.locator("[data-a=recarga]").count() == 0, k
    for m in ("bolsa", "fondos", "etfs", "cripto", "favs"):
        g.evaluate("m=>{vista='hoy';pf=null;mvista=m;pinta()}", m)
        assert g.locator("[data-a=recarga]").count() == 0, m


def test_copia_antigua_se_lee_entera(abre):
    g = abre(VIEJA)
    assert g.evaluate("[S.ops.length,S.mod,S.fuera.length,S.vol]") == [2, "completo", 0, None]
    assert g.evaluate("JSON.stringify(sanear(JSON.parse(JSON.stringify(S))))==JSON.stringify(S)")


def test_operacion_dañada_se_aparta(abre):
    g = abre(dict(VIEJA, ops=[OP, dict(OP, id="a2", n="diez"), None]))
    assert g.evaluate("S.ops.length") == 1
    assert "apartado" in texto(g)
    assert len(json.loads(g.evaluate("localStorage.getItem('vigia-apartadas')"))) == 2


def test_todo_ilegible_conserva_el_original(abre):
    g = abre('{"v":1,"ops":[')
    assert "versión anterior" in texto(g)
    assert g.evaluate("localStorage.getItem('vigia-dañado')") == '{"v":1,"ops":['


def test_la_copia_se_recuerda_con_un_icono(abre):
    g = abre(VIEJA)
    assert "Toca guardar" not in g.inner_text("#m") ; hay = lambda: g.evaluate("avVis().some(z=>z.ti=='Copia de seguridad')"); assert hay()
    g.click("#avi"); g.click("#d [data-a=irCop]"); assert "copia" in g.inner_text("#m") and not g.evaluate("$('d').open")
    g.evaluate("pf=null;pinta()"); assert "Toca guardar una copia" in g.inner_text("#m")
    g.evaluate("S.copia=Date.now();S.cambios=9;vista='hoy';pinta()"); assert not hay()
    g.evaluate("S.cambios=10;pinta()"); assert hay()
    # En Mercado, un icono lleva a los datos; en el resto no está
    g.evaluate("vista='hoy';pinta()"); g.click("[data-a=irDat]"); g.wait_for_url("**/precios.html"); assert g.locator(".pes a:visible").count() == 2
    # Al volver: sin animación y en Mercado; al abrirla otra vez, como siempre
    g.click(".pes a:last-child"); g.wait_for_url("**/precios.html-instrumentos.html"); g.click("a.vlv"); g.wait_for_selector("nav:not([hidden])"); assert g.evaluate("[vista,!!document.getElementById('in')]") == ["hoy", False]
    g.reload(); g.wait_for_selector("nav:not([hidden])", state="attached"); assert g.evaluate("[vista,!!document.getElementById('in')]") == ["ops", True]


def test_volver_a_una_version(abre):
    g = abre(VIEJA)
    g.evaluate("S.ops.pop();guarda(1)"); perfil(g, "copia")
    g.locator("[data-a=verR]").first.click()
    assert g.evaluate("S.ops.length") == 2
    assert g.evaluate("leeK('-versiones',[]).map(z=>z.n)") == [1, 2]


def test_versiones_no_crecen_sin_limite(abre):
    g = abre(VIEJA)
    g.evaluate("for(let i=0;i<40;i++){S.fav=['F'+i];version('objetivo')}")
    assert g.evaluate("leeK('-versiones',[]).length") == 12


def test_objetivo_completo_y_sin_codigo_ajeno(abre):
    g = abre(VIEJA)
    perfil(g, "meta"); g.evaluate("t=>{meB=leeMeta(sacaJ(t));pinta()}", "Aquí tienes: " + json.dumps(OBJ)); g.click("[data-a=metS]")
    for k in ("meta", "gen"):
        perfil(g, k)
    g.evaluate("metTxt();genIA()"); g.wait_for_timeout(200)
    assert g.evaluate("window.MALO") is None
    a = g.evaluate("JSON.stringify([S.meta,S.plan,S.vol,S.fuera])"); g.reload(); g.wait_for_selector("nav:not([hidden])")
    assert g.evaluate("JSON.stringify([S.meta,S.plan,S.vol,S.fuera])") == a


def test_los_encargos_no_llevan_importes(abre):
    g = abre(VIEJA)
    t = g.evaluate("metTxt().split('MI CARTERA HOY')[1]") + g.evaluate("(iaS={k:'merc',t:'',i:2},iaTxt().split('MERCADOS')[0])")
    assert not re.search(r"\d ?€", t)


def test_una_pantalla_rota_no_tumba_la_app(abre):
    g = abre(VIEJA)
    g.evaluate("()=>{D.noticias0=NT;NT={get n(){throw new Error('prueba rota')}};vista='not';pinta()}")
    assert "Esta pantalla ha fallado" in texto(g)
    assert "prueba rota" in g.evaluate("infE()") and "Santander" not in g.evaluate("infE()")
    g.click('nav button[data-v="ops"]')
    assert "Santander" in texto(g)


def test_sin_conexion(abre):
    g = abre(VIEJA)
    g.evaluate("navigator.serviceWorker.ready.then(()=>1)"); g.reload(); g.wait_for_selector("nav:not([hidden])"); g.wait_for_timeout(800)
    g.context.unroute_all(); g.context.set_offline(True); g.reload(); g.wait_for_selector("nav:not([hidden])", timeout=20000)
    assert "Sin conexión" in texto(g) and g.evaluate("S.ops.length") == 2
    g.context.set_offline(False)


def test_pruebas_no_toca_la_cartera_de_verdad(abre):
    g = abre(VIEJA, "pruebas/")
    assert "VERSIÓN DE PRUEBAS" in texto(g) and g.evaluate("S.ops.length") == 2
    g.evaluate("S.ops=[];guarda(1)")
    assert len(json.loads(g.evaluate("localStorage.getItem('vigia')"))["ops"]) == 2


def test_otra_pestaña_no_pisa_los_cambios(abre):
    g = abre(VIEJA); h = g.context.new_page(); h.goto(g.url); h.wait_for_selector("nav:not([hidden])")
    h.evaluate("S.ops.pop();guarda(1)"); g.wait_for_timeout(300)
    assert g.evaluate("S.ops.length") == 1


def test_bienvenida(abre):
    g = abre()
    assert "Bienvenido" in g.inner_text("#d")
    g.click("#d [data-a=bvI]"); g.click("#d [data-a=bvI][data-k='2']")
    assert "bróker" in g.inner_text("#er")
    g.click("#d [data-a=bvK][data-k=ing]"); g.click("#d [data-a=bvI][data-k='2']"); g.click("#d [data-k=ver]")
    assert g.evaluate("[S.mod,S.plat,S.brk.join()]") == ["sencillo", "ing", "ing"] and g.locator("[data-a=bvG]").count() == 0
    assert g.locator('nav button[data-v="hot"]').is_hidden()
    g.reload(); g.wait_for_selector("nav:not([hidden])")
    assert not g.evaluate("$('d').open")


def test_precio_raro_avisa(abre):
    g = abre(VIEJA)
    g.evaluate("()=>{V.raros=['SAN.MC'];vista='ops';pinta()}")
    g.click("#avi"); t = g.inner_text("#d"); assert "Precio por confirmar" in t and "Santander" in t and "Toca actuar" in t and "Precio por confirmar" not in g.inner_text("#m")


def pide(g, f):
    xs = []; g.on("request", lambda r: xs.append(r.url.split("/")[-1].split("?")[0]) if r.service_worker is None else None)
    f(); g.wait_for_selector("nav:not([hidden])"); g.wait_for_function("!arranca&&!ocupado"); return xs


def test_no_vuelve_a_descargar_el_analisis(abre, web):
    g = abre(VIEJA); g.wait_for_timeout(500)
    xs = pide(g, g.reload)
    assert not {"analisis.json", "activos.json", "datos2.json", "datos.json"} & set(xs) and "precios.json" in xs
    assert g.evaluate("[D.todas.length>100,D.filas.length<D.todas.length,D.criptos.length>0]") == [True, True, True]
    # al cambiar el análisis, sí
    f = web[1] / "datos.json"; a = f.read_text(encoding="utf-8")
    try:
        d = json.loads(a); d["gen"] = "2026-12-29T18:31+01:00"; f.write_text(json.dumps(d), encoding="utf-8"); vigia.sella(web[1])
        xs = pide(g, g.reload)
        assert "analisis.json" in xs and "activos.json" not in xs and g.evaluate("D.gen") == d["gen"]
        assert g.evaluate("D.todas.every(x=>x.nombre&&x.mer&&'fund'in x&&x.c)")
        # si solo cambia la info, solo se baja la info
        d["filas"][0]["nombre"] = "Nombre nuevo"; f.write_text(json.dumps(d), encoding="utf-8"); vigia.sella(web[1])
        w = json.loads((web[1] / "version.json").read_text(encoding="utf-8")); w["g"] = g.evaluate("DH.g"); (web[1] / "version.json").write_text(json.dumps(w), encoding="utf-8")
        xs = pide(g, g.reload)
        assert "activos.json" in xs and "analisis.json" not in xs and g.evaluate("D.todas[0].nombre") == "Nombre nuevo"
        g.evaluate("refresca(1)"); g.wait_for_function("!ocupado")
        assert g.evaluate("[D.todas.length>100,D.filas.length<D.todas.length]") == [True, True]
    finally:
        f.write_text(a, encoding="utf-8"); vigia.sella(web[1])


def test_abre_al_momento_con_la_red_lenta(abre):
    g = abre(VIEJA); g.evaluate("navigator.serviceWorker.ready.then(()=>1)"); g.wait_for_timeout(500)
    g.context.route("**/*.json?*", lambda r: (__import__("time").sleep(1.5), r.continue_()))
    g.reload(); g.wait_for_selector("nav:not([hidden])", timeout=1400)
    assert "Actualizando" in g.inner_text("#hora")
    g.wait_for_function("!arranca", timeout=15000)
    assert "Actualizando" not in g.inner_text("#hora")
    g.context.unroute_all(behavior="ignoreErrors")


def test_datos_guardados_de_otra_version_no_se_usan(abre):
    g = abre(VIEJA); g.evaluate("localStorage.setItem('vigia-dh',JSON.stringify({h:'x',app:'1.0'}))")
    assert "analisis.json" in pide(g, g.reload)


def test_analisis_comprimido_es_identico(abre, web):
    g = abre(VIEJA)
    assert g.evaluate("async()=>{const j=u=>fetch(u).then(r=>r.json());return JSON.stringify(desempaca(await j('datos2.json')))==JSON.stringify(await j('datos.json'))}")
    assert (web[1] / "datos2.json").stat().st_size < (web[1] / "datos.json").stat().st_size * .75


def test_analisis_e_info_juntos_son_lo_mismo(abre):
    g = abre(VIEJA)
    assert g.evaluate("""async()=>{const j=u=>fetch(u).then(r=>r.json()),o=z=>Array.isArray(z)?z.map(o):z&&typeof z=='object'?Object.fromEntries(Object.keys(z).sort().map(k=>[k,o(z[k])])):z;
        return JSON.stringify(o(une(desempaca(await j('analisis.json')),await j('activos.json'))))==JSON.stringify(o(await j('datos.json')))}""")
    assert g.evaluate("fetch('analisis.json').then(r=>r.json()).then(a=>a.filas.some(x=>'isin'in x||'nombre'in x))") is False


@pytest.mark.parametrize("faltan", [["activos.json"], ["analisis.json", "activos.json", "datos2.json"]])
def test_si_faltan_archivos_usa_los_anteriores(abre, web, faltan):
    fs = [web[1] / f for f in faltan]; [f.rename(f.with_suffix(".x")) for f in fs]
    try:
        assert abre(VIEJA).evaluate("[D.todas.length>100,D.todas.every(x=>x.nombre)]") == [True, True]
    finally:
        [f.with_suffix(".x").rename(f) for f in fs]


def test_lo_de_fuera_se_junta_sin_repetir(abre):
    g = abre(VIEJA)
    pon = lambda fuera: g.evaluate("t=>{meB=leeMeta(sacaJ(t));A.metS()}", json.dumps(dict(OBJ, fuera=fuera)))
    ver = lambda: g.evaluate("S.fuera.map(z=>[z.k,z.n,z.e,z.a,z.s])")
    pon([dict(tipo="jubilacion", nombre="", anios=17), dict(tipo="emergencia", nombre="", anios=None)])
    n = [dict(tipo="jubilacion", nombre="Plan A", anios=17, euros=100, sitio="Banco"), dict(tipo="jubilacion", nombre="Plan B", anios=17, euros=200), dict(tipo="emergencia", nombre="", anios=None)]
    pon(n); pon(n)
    assert ver() == [["jubilacion", "Plan A", 100, 17, "Banco"], ["emergencia", "", None, None, ""], ["jubilacion", "Plan B", 200, 17, ""]]


def test_revisar_cartera_lleva_todo_el_contexto(abre):
    g = abre(VIEJA)
    g.evaluate("t=>{meB=leeMeta(sacaJ(t));A.metS();S.gen={g:2345,a:321}}", json.dumps(dict(OBJ, fuera=[dict(tipo="emergencia", nombre="", anios=None, euros=7654, sitio="Banco X")])))
    t = g.evaluate("(iaS={k:'merc',t:'',i:2},iaTxt())")
    for x in ("MI OBJETIVO PARA ESTA CARTERA", "CÓMO VOY FRENTE AL OBJETIVO", "MIS LÍMITES", "DÓNDE TENGO EL DINERO", "Banco X", "AL MES", "Regla: ", "Santander", "MERCADOS"):
        assert x in t, x
    assert not re.search(r"7\.?654|2\.?345|321", t) and "undefined" not in t and "NaN" not in t
    assert "DÓNDE TENGO EL DINERO" in g.evaluate("genIA()")
    g.evaluate("S.idioma='en'"); assert "MY LIMITS" in g.evaluate("iaTxt()")


def pon_objetivo(g, **k):
    g.evaluate("t=>{meB=leeMeta(sacaJ(t));A.metS()}", json.dumps(dict(OBJ, **k)))


def test_una_sola_base_para_los_limites(abre):
    g = abre(VIEJA); pon_objetivo(g)
    assert g.evaluate("Math.abs(capi()-reparto('real').tot)<.01")
    perfil(g, "capital")
    for k, v in (("p_pct", "2"), ("lm_v", "15"), ("lm_n", "4")):
        g.fill("#" + k, v)
    assert g.evaluate("[S.pct,S.meta.li.v,S.meta.co.n,!!S.meta.ed]") == [2, 15, 4, True]
    perfil(g, "meta"); g.evaluate("document.querySelectorAll('#m details').forEach(d=>d.open=true)")
    assert "15 %" in texto(g) and "a mano" in texto(g)
    g.reload(); g.wait_for_selector("nav:not([hidden])")
    assert g.evaluate("[S.pct,S.meta.li.v,S.meta.co.n,!!S.meta.ed]") == [2, 15, 4, True]


def test_limites_imposibles_no_se_guardan(abre):
    g = abre(VIEJA); pon_objetivo(g); perfil(g, "capital")
    g.fill("#p_tope", "0,5")
    assert "menor" in g.inner_text("#pe") and g.evaluate("S.tope") == 5
    g.fill("#p_tope", "80")
    assert "Revisa" in g.inner_text("#pe") and g.evaluate("S.tope") == 5


def test_capital_fijo_se_respeta_y_el_de_fabrica_no(abre):
    assert abre(dict(VIEJA, cap=3000)).evaluate("[S.capA,capi()]") == [False, 3000]
    assert abre(dict(VIEJA, cap=10000)).evaluate("S.capA&&capi()<10000||S.capA") is True


def test_el_objetivo_avisa_si_se_contradice(abre):
    g = abre(VIEJA); perfil(g, "meta")
    g.evaluate("t=>{meB=leeMeta(sacaJ(t));pinta()}", json.dumps(dict(OBJ, corto=dict(operaciones=2, perdida=50))))
    assert "el más estricto" in texto(g)


def test_plan_de_compra_usa_el_maximo_del_objetivo(abre):
    g = abre(VIEJA); pon_objetivo(g, limites=dict(valor=7, sector=25, perdida_compra=1, perdida_total=5))
    assert g.evaluate("[maxV(),sugV()]") == [7, 7]


CAJONES = "['operaciones','objetivo','fuera','ajustes']"
RICA = dict(VIEJA, fuera=[dict(id="f1", k="ahorro", n="A", s="B", e=100, a=1)], gen=dict(g=1000, a=200), vol=dict(e=5000, m=24, f="2026-12-28"))


def carga(g):
    g.reload(); g.wait_for_selector("nav:not([hidden])")


def test_cajones_suman_lo_mismo(abre):
    g = abre(RICA); pon_objetivo(g); a = g.evaluate("JSON.stringify(sanear(JSON.parse(JSON.stringify(S))))")
    assert g.evaluate("Object.keys(base()).filter(k=>k!='v').every(k=>" + CAJONES + ".includes(cajDe(k)))")
    carga(g); assert g.evaluate("JSON.stringify(S)") == a
    # solo con los cajones y solo con la copia entera
    copia = g.evaluate("localStorage.getItem('vigia')")
    g.evaluate("localStorage.removeItem('vigia')"); carga(g); assert g.evaluate("JSON.stringify(S)") == a
    g.evaluate("c=>{" + CAJONES + ".forEach(k=>localStorage.removeItem('vigia:'+k));localStorage.setItem('vigia',c)}", copia); carga(g); assert g.evaluate("JSON.stringify(S)") == a


def test_cajon_dañado_se_recupera(abre):
    g = abre(RICA)
    g.evaluate("localStorage.setItem('vigia:operaciones','{roto')"); carga(g); assert g.evaluate("S.ops.length") == 2
    g.evaluate("localStorage.setItem('vigia','{roto')"); carga(g); assert g.evaluate("[S.ops.length,S.fuera.length]") == [2, 1]


def test_volver_a_una_version_antigua_y_regresar(abre):
    """La versión anterior solo escribe la copia entera: al volver, eso es lo que vale."""
    g = abre(RICA)
    g.evaluate("()=>{const o=JSON.parse(localStorage.getItem('vigia'));delete o.cj;o.ops.pop();localStorage.setItem('vigia',JSON.stringify(o))}"); carga(g)
    assert g.evaluate("S.ops.length") == 1 and len(json.loads(g.evaluate("localStorage.getItem('vigia:operaciones')"))["d"]["ops"]) == 1


def test_sin_sitio_para_un_cajon_no_pierde_datos(abre):
    g = abre(RICA)
    g.evaluate("()=>{const f=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k=='vigia:operaciones')throw new Error('lleno');f.call(this,k,v)};S.ops.pop();guarda(1)}"); carga(g)
    assert g.evaluate("S.ops.length") == 1


def test_borrar_y_restaurar_una_parte(abre, tmp_path):
    g = abre(RICA); pon_objetivo(g)
    p = tmp_path / "p.json"; p.write_text(g.evaluate("JSON.stringify({vigia:'parte',v:1,parte:'operaciones',d:{...parte(S,'operaciones'),fuera:[],idioma:'en'}})"), encoding="utf-8")
    perfil(g, "copia"); g.click("[data-a=cajV][data-k=operaciones]"); g.click("[data-a=cajB]")
    assert g.evaluate("[S.ops.length,S.fuera.length>0,!!S.meta]") == [0, True, True]
    g.set_input_files("#fi", str(p)); g.wait_for_function("S.ops.length==2")
    assert g.evaluate("[S.fuera.length>0,!!S.meta,S.idioma]") == [True, True, "es"]


def test_copiar_otra_vez_en_pruebas(abre):
    g = abre(RICA, "pruebas/"); g.evaluate("S.ops=[];guarda(1)"); carga(g); assert g.evaluate("S.ops.length") == 0
    g.click("[data-a=pruC]"); g.wait_for_function("typeof S!='undefined'&&S.ops?.length==2")
    assert len(json.loads(g.evaluate("localStorage.getItem('vigia')"))["ops"]) == 2


def test_nada_personal_sale_a_la_red(abre):
    g = abre(RICA); pon_objetivo(g); xs = []
    g.context.on("request", lambda r: xs.append((r.method, r.url, r.post_data or "")))
    for v in ("hoy", "ops", "not", "perfil"):
        g.evaluate("v=>{vista=v;pf=null;pinta()}", v)
    g.evaluate("refresca(1)"); g.wait_for_function("!ocupado")
    assert xs and all(m == "GET" and not b and "SAN" not in u and "BBVA" not in u for m, u, b in xs)


def test_la_letra_sigue_la_jerarquia(abre):
    g = abre(VIEJA); g.evaluate("vista='ops';pf=null;vO='pos';pinta()")
    px = lambda q: g.evaluate("q=>parseFloat(getComputedStyle(document.querySelector(q)).fontSize)", q)
    cartera, titulo, total, grupo, nombre, detalle = map(px, (".gr", "#top h1", ".gt1 b", ".gt1 .tn", ".gp .ph b", ".gp .ph .n"))
    assert cartera > titulo > total > grupo > nombre > detalle >= 12


@pytest.mark.parametrize("ancho", [360, 390])
@pytest.mark.parametrize("letra", ["grande", "enorme"])
def test_letra_grande_cabe_en_todas_las_pantallas(abre, letra, ancho):
    g = abre(dict(VIEJA, let=letra)); g.set_viewport_size(dict(width=ancho, height=844)); g.wait_for_function("w=>innerWidth==w", arg=ancho); g.wait_for_timeout(300); pon_objetivo(g)
    assert g.evaluate("parseFloat(getComputedStyle(document.body).fontSize)") > 17.9
    mal = []
    for v, pf in [(v, None) for v in ("hoy", "hot", "not", "ops", "perfil", "guia")] + [("perfil", k) for k in g.evaluate("Object.keys(PF())")]:
        g.evaluate("([v,q])=>{vista=v;pf=q;pinta()}", [v, pf])
        # nada se sale por la derecha, salvo lo que se desliza a propósito
        x = g.evaluate("""()=>[...document.querySelectorAll('#m b,#m p,#m span,#m button,#m td')].filter(e=>{const r=e.getBoundingClientRect();if(!r.width||r.right<=innerWidth+1)return false;
            for(let p=e;p&&p.id!='m';p=p.parentElement){const s=getComputedStyle(p);if(/auto|scroll|hidden|clip/.test(s.overflowX))return false}return true}).slice(0,2).map(e=>e.className+'|'+e.textContent.slice(0,40))""")
        if x or g.evaluate("document.documentElement.scrollWidth") > ancho: mal.append((v, pf, x))
    assert not mal, str(mal)[:600]


def test_el_tamaño_de_letra_se_guarda(abre):
    g = abre(VIEJA); g.evaluate("vista='perfil';pf='aspecto';pinta()"); g.click("[data-a=letra][data-k=enorme]"); carga(g)
    assert g.evaluate("[S.let,document.documentElement.dataset.letra]") == ["enorme", "enorme"]


def test_total_y_objetivo_cuentan_lo_mismo(abre):
    """El total de Cartera, el avance de Tu objetivo y lo que falta salen de la misma cifra: todo, con efectivo y ahorro aparte."""
    fondo = dict(OP, id="m1", cla="fondo", t="0P00000F24.F", nombre="Monetario", n=1, ent=100, stop=None, hor="largo")
    g = abre(dict(VIEJA, ops=[OP, fondo], cash=dict(tr=dict(e=250, f="2026-12-28")), vol=dict(e=50000, m=24, f="2026-12-28"))); pon_objetivo(g, tamano=dict(euros=50000, meses=24))
    assert g.evaluate("Math.abs(volA()-(S.ops.reduce((a,o)=>a+vale(o),0)+250))<.01")
    assert g.evaluate("volA()-reparto().tot>250&&Math.abs(volR()+vale(S.ops[1])-50000)<.01")
    g.evaluate("vista='ops';pf=null;vO='pos';pinta()")
    assert "50.000" in g.inner_text(".tob button") and g.inner_text(".tob .gr").replace("\n", "") == g.evaluate("sinM((e=>{e.innerHTML=ent2(eu(volA()));return e.textContent})(document.createElement('i')))")
    perfil(g, "meta"); assert g.evaluate("sinM(euR(volA()))") in texto(g)


def test_cita_la_segunda_fuente(abre):
    g = abre(VIEJA)
    perfil(g, "datos"); assert "Sparcero" not in texto(g)
    g.evaluate("V.s2=['SAN.MC']"); perfil(g, "datos"); assert "Data by Sparcero" in texto(g)
    g.evaluate("detalle('SAN.MC')"); assert "Data by Sparcero" in g.inner_text("#d")
    g.evaluate("detalle('BBVA.MC')"); assert "Sparcero" not in g.inner_text("#d")


def test_cartera_primero_y_noticias_al_final(abre):
    g = abre(VIEJA)
    assert g.evaluate("[...document.querySelectorAll('nav button')].map(b=>b.dataset.v).join()") == "ops,hoy,hot,not"
    assert g.evaluate("vista") == "ops"
    assert abre(dict(VIEJA, ops=[])).evaluate("vista") == "hoy"


SUELTO = r"""() => { // importes en euros a la vista que no están dentro de .ocu, y marcas sin quitar
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), xs = [];
  while (w.nextNode()) { const t = w.currentNode; if (/[\u2063\u2064]/.test(t.data) && !t.parentNode.closest('script')) xs.push('marca: ' + t.data) }
  return xs }"""


def test_importes_ocultos(abre):
    g = abre(VIEJA)
    tapado = lambda: g.evaluate("document.documentElement.hasAttribute('data-tapado')")
    total = g.locator(".no .gr .ocu, .no .gr.ocu").first
    borroso = lambda: total.evaluate("e=>getComputedStyle(e).filter") != "none"
    assert tapado() and borroso() and "€" in total.text_content()
    total.click(); assert not tapado() and not borroso()              # tocar el importe los enseña
    g.click(".ojo"); assert tapado() and "Mostrar" in g.inner_text(".ojo")
    g.click(".ojo"); assert not tapado()
    g.evaluate("Object.defineProperty(document,'hidden',{value:true,configurable:true});document.dispatchEvent(new Event('visibilitychange'));delete document.hidden")
    assert tapado()                                                   # al salir se vuelven a tapar
    # con importes tapados, tocar uno dentro de una fila no abre nada
    g.evaluate("scrollTo(0,500)"); g.locator("#m button .ocu").first.click(); assert not tapado() and not g.evaluate("$('d').open")
    # el ajuste se guarda
    g.evaluate("vista='perfil';pf='privacidad';pinta()"); g.click('[data-a=ocuS][data-k="0"]'); g.reload(); g.wait_for_selector("nav:not([hidden])")
    assert not tapado() and g.evaluate("S.ocu") is False


def test_todo_importe_propio_se_tapa(abre):
    g = abre(dict(VIEJA, vol=dict(e=9000, m=24), cash=dict(tr=dict(e=321.5, f="2026-01-05")), gen=dict(g=1500, a=400)))
    for v, o, pf in [("ops", o, None) for o in ("pos", "pyl", "ana", "cue")] + [("hoy", None, None), ("perfil", None, None)] + [("perfil", None, k) for k in g.evaluate("Object.keys(PF())")]:
        g.evaluate("([v,o,p])=>{vista=v;if(o)vO=o;pf=p;pinta();document.querySelectorAll('details').forEach(d=>d.open=true)}", [v, o, pf]); g.wait_for_timeout(30)
        assert g.evaluate(SUELTO) == [], (v, o, pf)
        if v == "ops":
            assert g.evaluate("(()=>{const c=$('m').cloneNode(true);c.querySelectorAll('.ocu').forEach(e=>e.remove());return[...c.textContent.matchAll(/.{30}\\d[\\d.,]*\\s?€/g)].map(z=>z[0]).filter(t=>!/Precio|Stop|Objetivo/.test(t))})()") == [], (v, o)
    for k in ("merc", "gen"):
        assert not g.evaluate("k=>{try{iaS={k,t:null,i:0};return /[\\u2063\\u2064]/.test(iaTxt())}catch(e){return false}}", k)


@pytest.mark.parametrize("idioma,titulo", [("es", "Cómo complementar tu cartera"), ("en", "How to round out your portfolio")])
def test_complementar_vive_en_cartera(abre, idioma, titulo):
    g = abre(dict(VIEJA, idioma=idioma))
    g.evaluate("vista='ops';vO='ana';pinta()")
    assert g.locator("#cpl").count() == 0                                  # sin reparto no hay con qué comparar
    g.evaluate("o=>{const r=leeMeta(o);S.plan=r.plan;S.meta=r.meta;pinta()}", OBJ)
    assert g.inner_text("#cpl") == titulo and g.locator("[data-a=metG]").count() > 0
    perfil(g, "meta")
    assert g.locator("#cpl, [data-a=metG]").count() == 0
    g.locator("[data-a=irCpl]").tap()
    assert g.evaluate("vista=='ops'&&vO=='ana'") and g.locator("#cpl").is_visible()
    assert -5 <= g.evaluate("$('cpl').getBoundingClientRect().top") <= 700
    g.locator("[data-a=est]").first.tap()
    assert g.evaluate("vista=='perfil'&&pf=='meta'")


# Cartera variada para comparar con el mercado y para la radiografía
VARIADA = """()=>{const mk=(x,cla,i,n,f)=>({id:'q'+i,cla,mer:x.mer||'es',mon:x.mon||'€',fx:1,t:x.ticker,nombre:x.nombre,tipo:'real',plat:'myi',fecha:f,n:n/x.cierre,ent:x.cierre*.9,stop:null,obj:null,r0:null,puesto:false,hor:'largo',cierre:null});
 const p=t=>fila(t);S.ops=[mk(p('IWDA.AS'),'etf',1,1000,'2026-06-01'),mk(p('SAN.MC'),'accion',2,500,'2026-07-01'),mk(D.criptos.find(k=>k.ticker=='BTC-EUR'),'cripto',3,300,'2021-11-18')];
 vista='ops';vO='pyl';S.pr='C';pinta()}"""


@pytest.mark.parametrize("idioma", ["es", "en"])
def test_frente_al_mercado(abre, idioma):
    g = abre(dict(VIEJA, idioma=idioma))
    g.evaluate(VARIADA)
    # Comprar el propio ETF de referencia, a su precio de ese día y sin comisión, tiene que dar lo mismo que la referencia
    igual = g.evaluate("""()=>{const x=fila('IWDA.AS'),f='2026-06-01',p=mirA(x.f,x.c,f),o={...S.ops[0],n:10,ent:p,co:0,fecha:f};return['C','YTD','1A','3M'].map(q=>{const r=frenteM([o],q);return Math.abs(r.g-r.m)})}""")
    assert max(igual) < .01, igual
    # Con una venta por medio, también
    assert g.evaluate("""()=>{const x=fila('IWDA.AS'),p=t=>mirA(x.f,x.c,t),h=n=>new Date(Date.now()-n*864e5).toISOString().slice(0,10),a=h(250),b=h(100),o={...S.ops[0],n:10,ent:p(a),co:0,fecha:a,cierre:{fecha:b,precio:p(b),fx:1,co:0}};const r=frenteM([o],'1A');return Math.abs(r.g-r.m)}""") < .01
    assert g.evaluate("frenteM(S.ops,'C').fu.length") == 0                 # la compra de 2021 usa la serie semanal
    assert g.evaluate("frenteM(S.ops,'1D')") is None
    # La cifra propia es la misma que la de arriba
    assert g.evaluate("['C','YTD','1A','6M','1S'].every(q=>{const z=ganG(S.ops,q,true),f=frenteM(S.ops,q,z.com);return!f||z.fu.length||Math.abs(z.g-f.g)<.01})")
    assert ("Frente a la bolsa mundial" if idioma == "es" else "Against world stocks") in texto(g)


def test_radiografia(abre):
    g = abre(VIEJA)
    g.evaluate(VARIADA)
    g.evaluate("vO='ana';pinta()")
    t = g.inner_text(".rads")
    assert all(x in t for x in ("Lo que te cuesta al año", "Dividendos en un año", "Peor caída en el último año", "Cuánto se parecen")), t
    r = g.evaluate("(()=>{const r=radio();return[r.ct.map(z=>z.e),vale(S.ops[0])*.002,r.dv.map(z=>z.o.t),r.ca,r.pa.length]})()")
    assert abs(sum(r[0]) - r[1]) < .001 and "IWDA.AS" not in r[2] and r[3] <= 0 and r[4] == 3, r
    assert g.evaluate("(()=>{const w=semanas(S.ops[0]);return Math.abs(parecido(w,w)-1)<1e-9})()")
    assert g.evaluate("caidaDe([10,12,6,9])") == -50
    g.evaluate("document.querySelectorAll('.rads details').forEach(d=>d.open=true)")
    g.set_viewport_size(dict(width=320, height=700))
    assert g.evaluate("document.documentElement.scrollWidth") <= 321
    # Sin posiciones no sale, y si falta la referencia nada se rompe
    g.evaluate("S.ops=[];pinta()"); assert g.locator(".rads").count() == 0
    g.evaluate(VARIADA); g.evaluate("D.prods=D.prods.filter(x=>x.indice!='MSCI World');pinta();vO='ana';pinta()")
    assert g.locator(".rads").count() == 1


def test_pedir_que_se_incluya(abre):
    g = abre(VIEJA)
    g.evaluate("abreB()")
    g.fill("#bq", "IE00B4L5Y98X".replace("X", "4")); assert "no es un ISIN válido" in g.inner_text("#bsl")
    g.fill("#bq", "IE00B3RBWM25"); assert "no está en Vigía" in g.inner_text("#bsl") and g.locator("#pia").count() == 0
    g.select_option("#pig", "accion"); assert "Claude" in g.inner_text("#pir") and g.locator("#pia").count() == 0
    g.select_option("#pig", "mundo")
    u = g.get_attribute("#pia", "href")
    assert u == "https://github.com/olongomartin/vigia-ibex/issues/new?title=Incluir%20IE00B3RBWM25&body=Categor%C3%ADa%3A%20mundo%0AISIN%3A%20IE00B3RBWM25%0A%0APetici%C3%B3n%20enviada%20desde%20Vig%C3%ADa."
    g.fill("#bq", "LU2037748774"); assert g.evaluate("[...document.querySelectorAll('#bsl .bsr')].map(b=>b.dataset.k)") == ["ECR3.DE"]
    import incluir
    assert set(incluir.GRUPOS) == set(g.evaluate("Object.keys(GR())"))      # la app y el proceso ofrecen lo mismo


def test_no_propone_bonos(abre):
    g = abre(VIEJA)
    o = dict(OBJ, reglas=["Lo nuevo va primero a la parte más atrasada: hoy, acciones y bonos", "Otra"])
    for tam in (dict(euros=5000, meses=24), None):
        g.evaluate("([o,t])=>{const r=leeMeta({...o,tamano:t||undefined});S.plan=r.plan;S.meta=r.meta;S.vol=r.vol||null;vista='ops';vO='ana';pinta()}", [o, tam])
        assert g.locator("#cpl").count() == 1 and "ono" not in texto(g).split("Cómo complementar")[1].split("Radiografía")[0]
    perfil(g, "meta")
    antes = g.evaluate("crisis(S.plan.m)")
    g.locator("[data-a=sinB]").tap()
    assert g.evaluate("S.plan.m") == dict(nuc=60, seg=0, acc=20, otr=20) and g.evaluate("crisis(S.plan.m)") > antes
    assert g.evaluate("S.meta.re") == ["Lo nuevo va primero a la parte más atrasada", "Otra"] and g.locator("[data-a=sinB]").count() == 0
    assert "Bonos" not in texto(g)
    # Se guarda y se vuelve a leer igual
    g.reload(); g.wait_for_selector("nav:not([hidden])")
    assert g.evaluate("[S.plan.m.seg,S.plan.m.nuc,S.meta.re.length]") == [0, 60, 2]
    # Si el monetario cuenta en el reparto, se ofrece monetario, no bonos
    g.evaluate("o=>{const r=leeMeta({...o,ahorro_dentro:true});S.plan=r.plan;S.meta=r.meta;S.plan.m={nuc:40,seg:20,acc:20,otr:20};S.vol=null;vista='ops';vO='ana';pinta()}", o)
    assert g.locator("[data-a=metG][data-k=monetario]").count() == 1 and g.locator("[data-a=metG][data-k=bonos]").count() == 0


def test_formato_de_los_numeros(abre):
    g = abre(dict(VIEJA, ops=[dict(OP, n=1000, ent=8)]))
    e = g.evaluate
    muestra = "[nf(7431,0),nf(1234567.891,2),nf(-1234.5,1,1),nf(999,0),uds({cla:'accion'},1234.5).replace(/[^0-9.,]/g,'')]"
    assert e(muestra) == ["7.431", "1.234.567,89", "-1.234,5", "999", "1.234,5"]
    # Lo escrito se lee igual que se enseña, en los dos formatos
    ida = "[1234.5,5000,0.25,12345678.9].every(v=>[0,1].every(()=>num(nf(v,2),1)===v)&&num(inp(v))===v)"
    assert e(ida) and e("[num('1.250,50',1),num('5.000',1),num('3.748'),num('12,5')]") == [1250.5, 5000, 3.748, 12.5]
    perfil(g, "aspecto"); g.locator("[data-a=numF][data-k=us]").tap()
    assert e(muestra) == ["7,431", "1,234,567.89", "-1,234.5", "999", "1,234.5"]
    assert e(ida) and e("[num('1,250.50',1),num('5,000',1),num('12,5')]") == [1250.5, 5000, 12.5]
    assert e("csv([[1234.5,'a,b']]).slice(1)") == '1234.5,"a,b"' and "Formato de los números" in texto(g)      # sigue en español
    g.reload(); g.wait_for_selector("nav:not([hidden])"); assert e("S.num") == "us"
    # Los miles destacan sobre las tres últimas cifras, y siguen tapándose enteros
    for k in ("eu", "us"):
        e("k=>{S.num=k;vista='ops';pf=null;vO='pos';ponOcu(true);pinta()}", k)
        assert e("parseFloat(getComputedStyle(document.querySelector('.gr .mi')).fontSize)<parseFloat(getComputedStyle(document.querySelector('.gr')).fontSize)")
        assert e("document.querySelector('.gr .mi').closest('.ocu')!==null&&document.querySelector('.gr .ocu').textContent.replace(/[^0-9]/g,'').length>=6")
    # El inglés sin elegir formato es americano; una copia antigua no lo trae
    assert e("(()=>{S=sanear({v:1,ops:[],idioma:'en'});return[S.num,nf(1234.5,1)]})()") == ["auto", "1,234.5"]


def test_actualizar_el_perfil_pegando_otro(abre):
    g = abre(dict(VIEJA, ops=[dict(OP, n=100, ent=8)])); pon_objetivo(g); e = g.evaluate
    antes = e("JSON.stringify([S.ops,S.fuera,S.vol])")
    perfil(g, "meta"); g.locator("#mer>summary").tap()
    assert g.locator("#met").count() == 1 and g.locator("#met").is_visible() and not g.locator("#mego").is_visible()
    nuevo = {k: v for k, v in OBJ.items() if k not in ("fuera", "tamano")}
    nuevo.update(reparto=dict(nuc=60, seg=0, acc=20, otr=20), reglas=["Otra regla", "Y otra"])
    g.fill("#met", "Aquí tienes:\n```json\n" + json.dumps(nuevo, ensure_ascii=False, indent=1) + "\n```"); g.locator("[data-a=metV]").tap()
    t = " ".join(g.locator("#cbm").inner_text().split())
    assert re.search(r"Fondos y ETFs de bolsa 55\s%\s→ 60\s%", t) and re.search(r"Bonos 5\s%\s→ 0\s%", t) and "1 fuera → 2 nuevas" in t and "Acciones" not in t
    assert e("S.plan.m.seg") == 5                    # nada cambia hasta guardar
    g.locator("[data-a=metS]").tap()
    assert e("[S.plan.m.seg,S.plan.m.nuc,S.meta.re.length]") == [0, 60, 2] and e("JSON.stringify([S.ops,S.fuera,S.vol])") == antes
    assert not g.locator("[data-a=sinB]").count()
    g.locator("[data-a=metU]").tap(); assert e("S.plan.m.seg") == 5
    # Un texto que no vale lo dice ahí mismo y no toca nada
    g.locator("#mer>summary").tap(); g.fill("#met", "hola"); g.locator("[data-a=metV]").tap()
    assert g.locator("#mer .e").is_visible() and e("S.plan.m.seg") == 5


def test_recordatorio_por_el_trabajo(abre):
    g = abre(VIEJA); e = g.evaluate                       # copia antigua: apagado y sin rastro
    assert e("S.rvt") == dict(on=False, q=["accion", "etf", "fondo", "cripto"], t="")
    e("vista='ops';pf=null;vO='pos';pinta()"); assert not e("avTodos().some(z=>/Revisado/.test(z.ac.join()))")
    e("detalle('SAN.MC')"); assert not g.locator("[data-rvt]").count(); e("$('d').close()")
    perfil(g, "rvt"); g.locator("[data-a=rvtS][data-k='1']").tap(); g.fill("#rv_t", "Dar de alta <img src=x onerror=window.MALO=1>")
    g.locator("[data-a=rvtQ][data-k=cripto]").tap()
    assert e("S.rvt.q") == ["accion", "etf", "fondo"] and e("abiertas().filter(rvtF).length") == 2
    g.reload(); g.wait_for_selector("nav:not([hidden])")
    # Antes de comprar, en la ficha; en cripto no, porque se ha quitado
    e("detalle('SAN.MC');verTab('com')"); assert "Dar de alta" in g.locator("#d [data-rvt]").inner_text(); e("$('d').close()")
    assert e("vRvt('fondo')") and not e("vRvt('cripto')") and not e("window.MALO")
    # Lo comprado avisa hasta marcarlo
    e("vista='ops';pf=null;vO='pos';pinta()"); b = g.locator("#d [data-a=avF][data-f=rvt]"); g.locator("#avi").tap(); assert b.count() == 2 and "Dar de alta" in g.inner_text("#d")
    b.first.tap(); assert b.count() == 1; b.first.tap(); assert b.count() == 0 and e("S.ops.every(o=>o.rvt==hoyISO())"); e("$('d').close()")
    # Una compra nueva vuelve a pedirlo: en simulada no sale la casilla
    e("formOp({cla:'accion',t:'SAN.MC',nombre:'Santander',mer:'es',mon:'€',fx:1,ent:5,n:3,stop:4.5,obj:null,tipo:'simulada',plat:'tr',hor:'medio'})")
    assert not g.locator("#o_rvt").is_visible(); g.select_option("#o_tipo", "real"); assert g.locator("#o_rvt").is_visible()
    g.locator("[data-a=guardaOp]").tap(); assert e("abiertas().filter(rvtF).length") == 1
    e("formOp(S.ops.at(-1))"); g.locator("#o_rvt").check(); g.locator("[data-a=guardaOp]").tap(); assert e("S.ops.at(-1).rvt==hoyISO()")
    # Se conserva al recargar y al vender una parte
    g.reload(); g.wait_for_selector("nav:not([hidden])"); assert e("S.ops.every(o=>o.rvt)&&!abiertas().some(rvtF)")
    e("sacaL(S.ops,[S.ops[0]],4,{fecha:hoyISO(),precio:6,fx:1})"); assert e("S.ops.every(o=>o.rvt)")


def test_dos_bloques(abre):
    ops = [dict(OP, n=100, ent=8, stop=None), dict(OP, id="b1", cla="fondo", t="0P00015OFP.F", nombre="Fidelity Tech", n=20, ent=50, stop=None, hor="largo"),
           dict(OP, id="b2", cla="cripto", t="BTC-EUR", nombre="Bitcoin", n=.01, ent=90000, stop=None, hor="largo"), dict(OP, id="b3", cla="fondo", t="0P0000A6ZK.F", nombre="x", n=1, ent=1, stop=None)]
    g = abre(dict(VIEJA, ops=ops)); e = g.evaluate; pon_objetivo(g)
    antes = e("JSON.stringify([S.plan,S.meta,S.pct,S.tope,S.fr,S.capA])"); hist = e("JSON.stringify(S.ops)")
    assert e("S.man") is None and e("encaja(D.filas[0])")
    perfil(g, "meta"); g.locator("[data-a=manOn]").tap()
    t = texto(g); assert "Tus dos bloques" in t and "Inversión activa" in t and "Trading" in t and "Repetir" not in t and "Actualizar mi perfil" not in t
    assert e("[S.plan,S.meta,S.pct,S.tope,S.fr.p]") == [None, None, 1, 4, 4] and e("JSON.stringify(S.ops)") == hist      # el histórico no se toca
    g.reload(); g.wait_for_selector("nav:not([hidden])"); assert e("S.man&&S.man.prev.plan&&S.man.li.c[0]") == 10
    # Los pesos salen de lo que hay hoy, y un fondo del sector cuenta con las acciones de ese sector
    x = e("(()=>{const m={};expM('real').forEach(z=>m[z.k]=[z.v,z.s]);return[m,capi(),reparto('real').tot]})()")
    assert x[1] == x[2] and "s:tecnologia" in x[0] and "c" in x[0] and "e:SAN.MC" in x[0]
    assert e("[...document.querySelectorAll('.pi')].length>=0") and e("manCom(fila('BTC-EUR')||D.criptos[0],'cripto',0,'inv').length") == (1 if x[0]["c"][0] > 10 else 0)
    # Sin avisos contradictorios: una inversión sin stop no pide stop, y no queda nada del reparto antiguo
    assert not e("abiertas().flatMap(avisosDe).some(z=>/stop/.test(z[1]))") and e("[desvio(),encaja(D.filas[0]),meAcc(),vCpl()]") == [None, None, "", ""]
    # Cartera se filtra por bloque
    form = "formOp({cla:'accion',t:'BBVA.MC',nombre:'BBVA',mer:'es',mon:'€',fx:1,ent:px(fila('BBVA.MC')),n:3,stop:%s,obj:null,tipo:'real',plat:'tr',hor:'medio'})"
    e(form % "px(fila('BBVA.MC'))*.9"); assert e("$('o_blq').value") == "tr" and g.locator("#o_lim").is_visible() and not g.locator("#o_hor").is_visible()
    e("$('o_lim').value='2030-01-01'"); g.locator("[data-a=guardaOp]").tap(); assert "6 meses" in g.locator("#er").inner_text()
    e("$('o_lim').value=masD(hoyISO(),60)"); g.locator("[data-a=guardaOp]").tap(); g.wait_for_function("()=>!$('d').open")
    assert e("(o=>[o.blq,o.lim==masD(hoyISO(),60)])(S.ops.at(-1))") == ["tr", True]
    e("vista='ops';pf=null;pinta()"); assert e("[...document.querySelectorAll('[data-a=chf]')].map(b=>b.textContent)") == ["Toda la cartera", "Inversión activa", "Trading"]
    g.locator("[data-a=chf][data-hk=tr]").tap(); assert "BBVA" in texto(g) and "Santander" not in texto(g); e("ch='todo'")
    e(form % "null"); g.select_option("#o_blq", "tr"); g.locator("[data-a=guardaOp]").tap(); assert "stop" in g.locator("#er").inner_text(); e("$('d').close()")
    # Trading en pérdidas no pasa a inversión; vencido, toca actuar
    e("S.ops.at(-1).fecha=fp(fila('BBVA.MC'));S.ops.at(-1).ent*=1.05;S.ops.at(-1).stop*=.9;pinta()"); n = e("S.ops.at(-1).id")
    e("id=>A.blq({dataset:{ids:id,k:'inv'}})", n); assert e("S.ops.at(-1).blq") == "tr"
    e("S.ops.at(-1).lim=S.ops.at(-1).fecha='2026-06-01'"); assert e("avisosDe(S.ops.at(-1)).some(z=>z[0]==2&&/fecha límite/.test(z[1]))")
    # A −20 % se revisa la tesis, y se calla al marcarla
    e("S.ops[0].ent=px(fila('SAN.MC'))*2"); assert e("teFa(S.ops[0])"); e("A.trvOk({dataset:{ids:S.ops[0].id}})"); assert not e("teFa(S.ops[0])")
    # El efectivo reservado cuenta en el capital y en su bloque; para la IA, ni un euro
    c = e("capi()"); e("S.man.ef=500"); assert abs(e("capi()") - c - 500) < .01 and abs(e("manD('real').vt-suM(manD('real').tr,vale)") - 500) < .01
    assert "€" not in e("objTxt()") and "MANDATO" in e("objTxt()") and "undefined" not in e("objTxt()") and "NaN" not in e("objTxt()")
    for ing in ("es", "en"):
        for v in ("meta", "capital", "gen", None): e("([l,v])=>{S.idioma=l;vista='perfil';pf=v;pinta()}", [ing, v]); assert not re.search("undefined|NaN|null", texto(g)), (ing, v)
        e("abreRev()"); assert not re.search("undefined|NaN|null", g.locator("#d").inner_text()); e("$('d').close()")
    e("S.idioma='es'"); g.wait_for_timeout(300)      # el cierre de la ventana repinta un instante después
    # Límites: se editan y se comprueban
    perfil(g, "capital"); g.fill("#mn_c0", "30"); assert g.locator("#mne").inner_text() and e("S.man.li.c[0]") == 10
    g.fill("#mn_c1", "40"); assert e("S.man.li.c") == [30, 40]
    # Y se puede volver a lo de antes
    g.on("dialog", lambda d: d.accept()); perfil(g, "meta"); g.locator("[data-a=manOff]").tap()
    assert e("S.man") is None and e("JSON.stringify([S.plan,S.meta,S.pct,S.tope,S.fr,S.capA])") == antes


def test_dos_bloques_frenos(abre):
    g = abre(VIEJA); e = g.evaluate; e("A.manOn()")
    e("""()=>{const h=hoyISO(),o=(i,p)=>({cla:'accion',mer:'es',mon:'€',fx:1,id:'z'+i,t:'SAN.MC',nombre:'S',tipo:'real',plat:'tr',fecha:h,n:10,ent:10,stop:9,obj:null,co:0,blq:'tr',cierre:{fecha:h,precio:p,fx:1,co:0}});S.ops=[o(1,9),o(2,9),o(3,9)]}""")
    f = " ".join(e("frenos('real')")); assert "Racha de stops" in f and "0,5" in f and "Trading en pausa" in f
    e("S.ops.forEach(o=>o.blq='inv')"); assert "Racha" not in " ".join(e("frenos('real')"))
    # Pasa de 2 a 4 operaciones tras cerrar 20
    e("()=>{const b=S.ops[0];S.ops=Array.from({length:20},(_,i)=>({...b,id:'q'+i,blq:'tr',fecha:`2026-0${1+i%9}-${10+i}`}))}"); assert e("trMx('real')") == 4


def test_nota_opcional(abre):
    g = abre(VIEJA); e = g.evaluate
    form = "formOp({cla:'accion',t:'SAN.MC',nombre:'Santander',mer:'es',mon:'€',fx:1,ent:5,n:3,stop:4.5,obj:null,tipo:'real',plat:'tr',hor:'medio'})"
    e(form); g.locator("[data-a=guardaOp]").tap(); g.wait_for_function("()=>!$('d').open"); assert e("S.ops.length") == 3      # vacía no molesta
    e("formOp(S.ops[1])"); g.fill("#o_nota", "Resultados <img src=x onerror=window.MALO=1>\nSalgo si baja el margen"); g.locator("[data-a=guardaOp]").tap(); g.wait_for_timeout(300)
    g.reload(); g.wait_for_selector("nav:not([hidden])"); assert "margen" in e("S.ops[1].nota") and not e("'nota' in S.ops[0]")
    e("abreOps(clP(S.ops[1]))"); assert "Salgo si baja" in g.locator("#d").inner_text(); e("$('d').close()")
    e("vista='ops';pf=null;vO='pos';abP.add(clP(S.ops[1]));pinta()"); assert g.locator("#m .nt1").count() == 1 and not e("window.MALO")
    assert "margen" not in e("iaCar().xs.join()")
    e("sacaL(S.ops,[S.ops[1]],4,{fecha:hoyISO(),precio:6,fx:1})"); assert e("S.ops.filter(o=>o.nota).length") == 2


def test_feed_de_precios_aparte(abre):
    g = abre(dict(VIEJA, ops=[dict(OP, cla="fondo", t="0P0001CLDK.F", nombre="MSCI World", n=10, ent=14, stop=None)])); e = g.evaluate
    # Gana la pasada más nueva; una vieja o rota no pisa nada
    assert e("masNuevo({hora:'2026-12-29T12:00+01:00',a:1},null,{hora:'2026-12-29T11:30+00:00',a:2}).a") == 2 and e("masNuevo(null,null)") is None
    n = "V=masNuevo(V,{hora:'2099-01-01T10:00+01:00',fx:V.fx,p:{...V.p,'0P0001CLDK.F':[%s,'%s','',%s]},i:V.i,raros:[],s2:null})"
    c = e("fila('0P0001CLDK.F').cierre"); f = e("masD(fila('0P0001CLDK.F').fecha,1)")
    e(n % (c * 1.02, f, c * 1.01)); e("vista='ops';pf=null;vO='pos';abP.add(clP(S.ops[0]));pinta()")
    assert abs(e("px(fila('0P0001CLDK.F'))") - c * 1.02) < 1e-6 and abs(e("dia(fila('0P0001CLDK.F'))") - 100 * (1.02 / 1.01 - 1)) < 1e-6      # el día se mide con su valor anterior
    e("detalle('0P0001CLDK.F')"); t = g.locator("#d").inner_text(); assert ", \n" not in t and "undefined" not in t; e("$('d').close()")
    perfil(g, "datos"); assert "Último valor de los fondos" in texto(g) and "un solo valor por día hábil" in texto(g)


def test_pagina_de_precios(nav, web):
    import feed_precios as F
    o = dict(hora="2026-12-29T12:00+01:00", fx={"€": 1}, raros=["HSBA.L"], s2=["BARC.L"], i={}, p={"0P0001CLDK.F": [14.7786, "2026-12-28", "", 14.7613, "2026-12-24"], "0P0001AINF.F": [9.5, "2026-12-23", ""], "0P00015OFP.F": [70.39, "2026-12-28", ""],
             "HSBA.L": [12.251, "2026-12-29", "11:45"], "BARC.L": [4.1, "2026-12-29", "11:45"], "ITX.MC": [59.94, "2026-12-29", "11:45"], "BTC-EUR": [74321.5, "2026-12-29", "11:55"], "<b>x</b>": [1, "2026-12-29", "10:00"]})
    o.update(a={"BTC-EUR": [73585.64, "2026-12-28"], "ITX.MC": [60.54, "2026-12-28"], "HSBA.L": [6.0, "2026-12-28"]}, i={"ITX.MC": ["09:00", [60.0, 60.2, 59.94]]})
    o["b"] = {"ITX.MC": [50.0, 50.0, 40.0, 40.0], "BTC-EUR": [80000.0, None, None, None]}
    hi = {"d": ["2025-12-29", "2026-11-30", "2026-12-28"], "c": [40.0, 50.0, 60.54]}
    n = int(time.time() // 60); o.update(pas=[n - 600, n - 300, n - 290], falta=["ITX.MC"])
    for w in (320, 1200):
        c = nav.new_context(viewport=dict(width=w, height=800)); g = c.new_page(); mal = []; g.on("pageerror", lambda e: mal.append(str(e)))
        g.route("https://raw.githubusercontent.com/**", lambda r: r.fulfill(json=F.fichas() if "catalogo" in r.request.url else hi if "historico/ITX.MC.json" in r.request.url else dict(hi, c=[3.0, 3.5, 4.0]) if "historico/BARC.L.json" in r.request.url else o, headers={"Access-Control-Allow-Origin": "*"}))
        g.goto(web[0] + "precios.html"); g.wait_for_selector("tbody"); t = g.inner_text("main")
        for x in ("29/12/2026, 12:00", "14,7786", "74.321,5", "IE00BYX5NX33", "1 por confirmar", "<b>x</b>", "Yahoo Finance", "Kraken", "Catálogo de Vigía"): assert x in t, x
        # Estado: parado, con el registro de pasadas, lo atrasado y lo que no llegó; y el enlace fijo a la tabla
        assert "Parado" in g.inner_text("#es") and g.locator("#ed").is_hidden(); g.click("#es"); e = g.inner_text("#ed")
        assert "3 pasadas" in e and "Mayor hueco: 5 h 0 min" in e and "Más atrasados que su grupo: 1" in e and "No llegaron en la última pasada: 1" in e and g.locator(".ti .no").count() > 5, e
        assert g.locator("#ed a", has_text="iShares Developed World").get_attribute("href") == "#0P0001AINF.F" and g.inner_text("#ug").startswith('=IMPORTDATA("https://raw.') and 'precios.csv";";";"es_ES")' in g.inner_text("#ug")
        assert g.evaluate("document.documentElement.scrollWidth") <= w; g.click("#es")
        assert g.locator("tbody i").all_inner_texts() == ["23/12", "Por confirmar"] and g.evaluate("document.documentElement.scrollWidth") <= w and not mal
        assert g.locator("tbody tr", has_text="BARC.L").inner_text().count("Data by Sparcero") == 1
        # Variación: contra el cierre anterior, y ninguna si el precio está por confirmar
        fila = lambda x: g.locator(f"tr[data-t='{x}']").last.inner_text()
        assert "+1,00 %" in fila("BTC-EUR") and "−0,99 %" in fila("ITX.MC") and "+0,12 %" in fila("0P0001CLDK.F") and "%" not in fila("HSBA.L")
        # Otro plazo cambia la lista y lo que más se mueve
        assert "Lo que más se mueve hoy" in g.inner_text(".mvs"); g.select_option("#pv", "3"); assert "+49,85 %" in fila("ITX.MC") and "%" not in fila("BTC-EUR") and "en el año" in g.inner_text(".mvs") and "Inditex" in g.inner_text(".mvs"); g.select_option("#pv", "0")
        # Ficha: enlace propio, gráfico del día y del histórico, favorito y vuelta atrás
        g.click("tr[data-t='ITX.MC']"); g.wait_for_selector("#hc"); f = g.locator("#d")
        assert g.url.endswith("#ITX.MC") and f.locator("a", has_text="Yahoo").get_attribute("href") == "https://finance.yahoo.com/quote/ITX.MC" and f.locator("a", has_text="Ver ficha").get_attribute("href") == "precios.html-instrumentos.html#ITX.MC" and "cierre anterior 60,54" in f.inner_text()
        assert "+49,85 %" in f.locator(".re").inner_text() and "EUR ·" not in f.locator(".px").inner_text()
        # Comparar: dos líneas desde el mismo día, y quitarlo vuelve a una
        g.select_option("#cm", "BTC-EUR"); g.wait_for_function("document.querySelector('#gr').textContent.includes('No hay histórico')"); g.select_option("#cm", "BARC.L"); g.wait_for_function("document.querySelectorAll('#gr polyline').length == 2")
        assert "Desde el 29/12/2025, cada uno en su moneda" in g.inner_text("#gl") and "Barclays" in g.inner_text("#gl") and g.evaluate("document.documentElement.scrollWidth") <= w
        g.select_option("#cm", ""); assert g.locator("#gr polyline").count() == 1
        g.click("[data-p='12']"); assert "Desde el 29/12/2025: +49,85 %" in g.inner_text("#gl") and g.evaluate("document.documentElement.scrollWidth") <= w
        g.click("#fv"); g.go_back(); g.wait_for_function("!document.querySelector('#d').open"); assert g.locator("section").first.inner_text().startswith("Favoritos") and "ITX.MC" in g.locator("section").first.inner_text()
        g.goto(web[0] + "precios.html?x=1#0P0001CLDK.F"); g.wait_for_selector("#d[open]"); assert "Día" not in f.inner_text() and "valor del 28/12/2026" in f.inner_text(); g.click("#ce"); g.wait_for_function("!document.querySelector('#d').open")
        assert g.locator("section").first.inner_text().startswith("Favoritos"); g.click("section:first-child tbody tr"); g.click("#fv"); g.click("#ce"); g.wait_for_function("!document.querySelector('#d').open"); assert "Favoritos" not in g.inner_text("#l")
        g.fill("#q", "ie00byx5"); assert g.locator("tbody tr").count() == 1
        # Contraer deja solo los títulos; buscar enseña lo contraído
        g.fill("#q", ""); g.click("#x"); assert g.locator("tbody").count() == 0 and g.inner_text("#x") == "Abrir todo"
        g.fill("#q", "hsbc"); assert g.locator("tbody tr").count() == 1
        g.fill("#q", ""); g.click(".k >> text=Fondos"); assert g.locator("tbody tr").count() == 3
        with g.expect_download() as d: g.click("#v")
        assert "0P0001CLDK.F;Fidelity MSCI World;fondo;mundo;IE00BYX5NX33;14,7786;EUR;2026-12-28;;0,12;14,7613;2026-12-24;;2026-12-29T12:00+01:00;Yahoo Finance" in Path(d.value.path()).read_text(encoding="utf-8-sig")
        # Sin el canal propio, enseña la copia de la web y lo dice
        g.unroute("https://raw.githubusercontent.com/**"); g.route("https://raw.githubusercontent.com/**", lambda r: r.abort()); g.reload(); g.wait_for_selector("tbody"); assert "copia de respaldo" in g.inner_text("main"); c.close()
    # Con el catálogo entero: cinco por grupo, los principales primero, y el resto al desplegar
    g = nav.new_page(viewport=dict(width=390, height=800)); fi = F.fichas(); o["p"] = {t: [1.5, "2026-12-29", "11:00"] for t in sorted(fi)}; o["a"] = {"BTC-EUR": [1.4, "2026-12-28"], "ETH-EUR": [1.45, "2026-12-28"]}
    g.route("https://raw.githubusercontent.com/**", lambda r: r.fulfill(json=fi if "catalogo" in r.request.url else o, headers={"Access-Control-Allow-Origin": "*"}))
    g.goto(web[0] + "precios.html"); g.wait_for_selector("tbody"); fo = g.locator("section", has_text="Fondos")
    assert max(g.locator("section").nth(k).locator("tbody tr").count() for k in range(g.locator("section").count())) == 7 and fo.locator("tbody tr .a").first.inner_text() == "Fidelity MSCI World"
    assert g.evaluate("TOP.filter(t => !C[t])") == []
    fo.locator(".m").click(); assert fo.locator("tbody tr").count() == sum(v[1] == "fondo" for v in fi.values()); fo.locator(".m").click(); assert fo.locator("tbody tr").count() == 5
    g.select_option("#o", "s"); assert "BTC-EUR" in g.locator("section", has_text="Criptomonedas").locator("tbody tr").first.inner_text(); g.close()


def test_pagina_de_instrumentos(nav, web):
    import feed_instrumentos as I
    ms = I.lee_maestro(); ya = I.datetime(2026, 12, 30, 6, tzinfo=I.MADRID)
    emp = dict(largo="Industria", pais="Spain", ciudad="Corunna", web="https://www.inditex.com", empleados=66440, mon="EUR", acciones=3115009235, bpa=2.4, roe=34.0, margen=15.6, crece=9.7, deuda=31, obj=[63.6, 41.5, 70.0, 24], res=["2027-03-10", False], pay=57)
    o, _, _ = I.pasada(ms, None, ya, lambda m, h: (dict(emp, web="javascript:alert(1)") if m["ticker"] == "AAPL" else emp) if m["tipo"] == "accion" else dict(mon="EUR", terf=.12, gestora="<b>G</b>", top=[["AAPL", "Apple", 5.8], ["X", "Otra", 2.9]], pesos=dict(technology=28.6)),
                       lambda m: dict(p=8, n=9), lambda e, h: {"ITX.MC": dict(t=1.8, u=[], a=[[2025, 1.68], [2026, 1.75]])})
    o["hora"] = I.datetime.now(I.MADRID).isoformat(); pr = dict(p={"ITX.MC": [60.0, "2026-12-30", "10:00"], "0P0001CLDK.F": [14.7, "2026-12-28", ""]}, raros=[])
    for w in (320, 1200):
        g = nav.new_page(viewport=dict(width=w, height=800)); mal = []; g.on("pageerror", lambda e: mal.append(str(e)))
        g.route("https://raw.githubusercontent.com/**", lambda r: r.fulfill(json=o if "instrumentos.json" in r.request.url else pr, headers={"Access-Control-Allow-Origin": "*"}))
        g.goto(web[0] + "precios.html-instrumentos.html"); g.wait_for_selector("tbody"); ancho = lambda: g.evaluate("document.documentElement.scrollWidth") <= w
        assert "Al día" in g.inner_text("#es") and f"{len(ms)} instrumentos" in g.inner_text("#es") and ancho() and max(g.locator("section").nth(k).locator("tbody tr").count() for k in range(g.locator("section").count())) == 7
        g.fill("#q", "ES0148396007"); assert g.locator("tbody tr").count() == 1; g.click("tbody tr"); g.wait_for_selector("#d[open]"); f = g.locator("#d"); t = f.inner_text()
        assert g.url.endswith("#ITX.MC") and all(x in t for x in ("I0019", "A Coruña, España", "66.440", "186.901 millones EUR", "25", "3 %", "8 de 9", "10/03/2027", "1,68 EUR", "63,6 EUR")), t
        assert ancho() and f.locator("a", has_text="Ver precio").get_attribute("href") == "precios.html#ITX.MC"; g.go_back(); g.wait_for_function("!document.querySelector('#d').open")
        g.goto(web[0] + "precios.html-instrumentos.html?1#0P0001CLDK.F"); g.wait_for_selector("#d[open]"); t = f.inner_text(); assert "0,12 %" in t and "<b>G</b>" in t and "Apple" in t and "Tecnología" in t and "PER" not in t and ancho()
        g.goto(web[0] + "precios.html-instrumentos.html?2#AAPL"); g.wait_for_selector("#d[open]"); assert f.locator("a").count() == 0 and "PER" not in f.inner_text(); g.click("#ce")
        # Con la ficha abierta, lo de detrás no se mueve; al cerrar, sigue donde estaba
        g.goto(web[0] + "precios.html-instrumentos.html?3"); g.wait_for_selector("tbody"); g.evaluate("scrollTo(0,600)"); g.locator("section").nth(3).locator("tbody tr").nth(1).click(); g.wait_for_selector("#d[open]"); y = g.evaluate("-parseFloat(document.body.style.top)")
        assert y > 0 and g.evaluate("getComputedStyle(document.body).position") == "fixed" and g.evaluate("document.activeElement.id") == "dn"
        g.mouse.move(5, 5); g.mouse.wheel(0, 500); g.wait_for_timeout(150); assert g.evaluate("scrollY") == 0; g.click("#ce"); g.wait_for_function("!document.querySelector('#d').open && !document.body.style.position"); g.wait_for_timeout(100); assert abs(g.evaluate("scrollY") - y) < 2
        g.fill("#q", ""); g.select_option("#fs", "salud"); n = g.locator("tbody tr").count(); assert n == sum(m["sector"] == "salud" for m in ms)
        g.select_option("#fs", ""); g.select_option("#fr", "1"); assert g.locator("tbody tr").count() == sum("av" in x for x in o["i"].values()) and "Revisar" in g.inner_text("#l"); assert mal == []; g.close()


def test_festivos_y_medias_sesiones(abre):
    g = abre(VIEJA); e = g.evaluate
    ses = lambda m, d: e(f"sesB('{m}','{d}')")
    assert ses("es", "2026-12-31") == [540, 840] and ses("de", "2026-12-31") is None and ses("us", "2026-12-31") == [570, 960] and ses("uk", "2026-12-31") == [480, 750]
    assert all(ses(m, "2027-01-01") is None and ses(m, "2027-01-04") and ses(m, "2027-01-02") is None for m in ("es", "de", "uk", "us")) and ses("de", "2026-12-30") == [540, 840]
    ci = lambda m, h: e(f"cierreT('{m}',new Date('{h}'))[1]")
    assert "14:00" in ci("es", "2026-12-31T09:00Z") and "festivo" in ci("de", "2026-12-31T09:00Z") and "4 ene" in ci("es", "2026-12-31T15:00Z") and "si no es festivo" not in ci("es", "2026-12-31T15:00Z")
    assert "si no es festivo" in ci("es", "2027-12-31T15:00Z")
    li = lambda h: e(f"linCal(new Date('{h}'))")
    e("S.brk=['xtb']"); t = li("2026-12-31T09:00Z"); assert "Hoy no abre la bolsa de Alemania" in t and "España, hasta las" in t and "Trade Republic" not in t and li("2026-12-29T09:00Z") == ""
    e("S.brk=['xtb','tr']"); assert "Trade Republic" in li("2026-12-31T09:00Z") and "Precio Directo" in li("2026-12-31T09:00Z") and "14:00" in li("2026-12-30T09:00Z") and "todas las bolsas" in li("2027-01-01T09:00Z") and "Trade Republic" not in li("2027-01-01T09:00Z")
    e("abreReg()"); assert "Festivos y sesiones cortas" in g.inner_text("#d")
    from datetime import date
    assert (date.fromisoformat(e("CALF")) - date.today()).days > 60, "Añade el calendario del año siguiente en 027-calendario.js"


def test_orden_enviada_no_cuenta_hasta_ejecutarse(abre):
    g = abre(VIEJA); e = g.evaluate; g.on("dialog", lambda d: d.accept())
    n, val, ia = e("S.ops.length"), e("abiertas().reduce((z,o)=>z+vale(o),0)"), e("JSON.stringify(iaCar())")
    # Desde el plan: real y enviada de entrada
    f = "formOp({cla:'accion',t:'SAN.MC',nombre:'Santander',mer:'es',mon:'€',fx:1,ent:5,n:30,stop:4.5,obj:null,plat:'tr',hor:'medio',est:'env'})"
    e(f); assert g.input_value("#o_tipo") == "real" and e("esEnv()") and "Fecha de envío" in g.inner_text("#d") and g.locator("#o_puesto").is_hidden()
    g.select_option("#o_tipo", "simulada"); assert g.locator("#o_ess").is_hidden() and not e("esEnv()"); g.select_option("#o_tipo", "real")
    g.locator("[data-a=guardaOp]").tap(); g.wait_for_function("()=>!$('d').open")
    assert e("[S.ops.length,S.pend.length]") == [n, 1] and e("abiertas().reduce((z,o)=>z+vale(o),0)") == val and e("JSON.stringify(iaCar())") == ia
    t = g.inner_text("#pend"); assert "Órdenes enviadas (1)" in t and "Santander" in t and "Trade Republic" in t
    # Sigue ahí al recargar y en la copia; una copia antigua, sin órdenes, también se lee
    g.reload(); g.wait_for_selector("nav:not([hidden])"); assert e("S.pend.length") == 1 and e("sanear(JSON.parse(JSON.stringify(S))).pend[0].ent") == 5 and e("(o=>{delete o.pend;return sanear(o).pend})(JSON.parse(JSON.stringify(S)))") == []
    # Editarla no la ejecuta
    g.evaluate("vista='ops';vO='pos';pinta()"); g.locator("[data-a=penM]").tap(); assert "Editar orden enviada" in g.inner_text("#d"); g.fill("#o_ent", "5,1"); g.locator("[data-a=guardaOp]").tap(); g.wait_for_function("()=>!$('d').open")
    assert e("[S.ops.length,S.pend.length,S.pend[0].ent]") == [n, 1, 5.1]
    # Ejecutada: pide los datos reales y entra en la cartera
    g.locator("[data-a=penE]").tap(); assert "Orden ejecutada" in g.inner_text("#d") and not e("esEnv()") and g.input_value("#o_fecha") == e("hoyISO()"); g.fill("#o_ent", "5,05"); g.locator("[data-a=guardaOp]").tap(); g.wait_for_function("()=>!$('d').open")
    assert e("[S.ops.length,S.pend.length,S.ops.at(-1).ent,S.ops.at(-1).tipo,S.ops.at(-1).cierre]") == [n + 1, 0, 5.05, "real", None]; g.wait_for_function("()=>!document.querySelector('#pend')")
    # Fondo, por importe; y cancelada
    e("formOp({cla:'etf',t:D.prods.find(p=>p.clase=='etf').ticker,nombre:'ETF',mer:'es',mon:'€',fx:1,ent:10,n:5,stop:null,obj:null,plat:'tr',hor:'largo',est:'env'})"); g.locator("[data-a=guardaOp]").tap(); g.wait_for_function("()=>!$('d').open")
    assert e("[S.ops.length,S.pend.length,S.pend[0].n]") == [n + 1, 1, 5]; g.locator("[data-a=penX]").tap(); assert e("S.pend.length") == 0
    # Registrar algo ya comprado sigue entrando directo
    e(f.replace("est:'env'", "x:1")); assert not e("esEnv()"); g.locator("[data-a=guardaOp]").tap(); g.wait_for_function("()=>!$('d').open"); assert e("[S.ops.length,S.pend.length]") == [n + 2, 0]


def test_avisos_en_la_campana_y_sin_stop(abre):
    g = abre(VIEJA); e = g.evaluate; abrir = lambda: e("abreAv()"); avs = lambda: e("avVis().map(z=>z.ti)")
    e("S.copia=Date.now();S.cambios=0;S.rev=Date.now();S.ops=[];CAL.es.me={};CAL.uk.me={};CAL.de.me={};Object.values(CAL).forEach(c=>c.no='');pinta()")
    assert avs() == [] and g.locator(".bdg").count() == 0; g.click("#avi"); assert "No hay nada pendiente" in g.inner_text("#d"); e("$('d').close()")
    f = "formOp({cla:'accion',t:'%s',nombre:'%s',mer:'es',mon:'€',fx:1,ent:px(fila('%s')),n:3,stop:%s,obj:null,plat:'tr',hor:'medio'})"; guarda = lambda: (g.locator("[data-a=guardaOp]").tap(), g.wait_for_function("()=>!$('d').open"))
    # Con stop sin poner en el bróker: sale en la campana y no en la tarjeta
    e(f % ("SAN.MC", "Santander", "SAN.MC", "px(fila('SAN.MC'))*.5")); guarda()
    assert "Santander" in avs() and "stop" not in g.inner_text("#m .pos").lower() and g.locator(".bdg").count() == 1
    abrir(); assert "falta poner el stop" in g.inner_text("#d").lower(); g.locator("[data-f=puesto]").tap(); assert e("S.ops[0].puesto") and "falta poner el stop" not in g.inner_text("#d").lower(); e("$('d').close()")
    # Sin stop a propósito: se marca, se guarda y no avisa. Vacío y sin marcar, avisa y se puede aceptar
    e(f % ("BBVA.MC", "BBVA", "BBVA.MC", "null")); g.locator("#o_sst").check(); assert g.locator("#o_stop").is_disabled() and g.locator("#o_puesto").is_hidden(); guarda()
    assert e("[S.ops[1].stop,S.ops[1].sst]") == [None, True] and not e("avisosDe(S.ops[1]).some(z=>/stop/.test(z[1]))") and e("sanear(JSON.parse(JSON.stringify(S))).ops[1].sst")
    e(f % ("ITX.MC", "Inditex", "ITX.MC", "null")); guarda(); assert "Inditex" in avs(); abrir(); g.locator("[data-f=sst]").tap(); assert e("S.ops[2].sst") and not e("avisosDe(S.ops[2]).some(z=>/stop/.test(z[1]))"); e("$('d').close()")
    # En trading también se puede, si se dice
    e("S.man=baseMan();S.plan=S.meta=null;pinta()"); e(f % ("IBE.MC", "Iberdrola", "IBE.MC", "null")); g.select_option("#o_blq", "tr"); g.locator("[data-a=guardaOp]").tap(); assert "Sin stop" in g.inner_text("#er")
    g.locator("#o_sst").check(); guarda(); assert e("[S.ops[3].blq,S.ops[3].sst]") == ["tr", True] and not e("avisosM(S.ops[3]).some(z=>/stop/.test(z[1]))")
    # Leído y no leído, uno a uno y todos; se conserva al recargar
    e("S.ops[0].sf=S.ops[1].sf=true;pinta()"); abrir(); sin = g.locator("#d .avc:not(.lei)"); n = sin.count(); sin.first.locator("[data-a=avO]").tap(); assert sin.count() == n - 1 and "Leídos (1)" in g.inner_text("#d") and e("avVis().length") == n - 1
    g.reload(); g.wait_for_selector("nav:not([hidden])"); assert e("Object.keys(S.avx).length") == 1
    abrir(); n = sin.count(); g.locator("#avl summary").tap(); g.locator("[data-a=avT]").tap(); assert e("S.avx") == {} and sin.count() == n + 1
    g.locator("[data-a=avO]:not([data-k])").tap(); assert sin.count() == 0 and "sin leer" in g.inner_text("#d") and g.locator(".bdg").count() == 0; e("S.avx={};pinta()")
    e("$('d').close()")
    # En el plan de compra
    e("S.man=null;detalle('BBVA.MC');verTab('com')"); g.locator("[data-rk='s:no']").tap(); t = g.inner_text("#rr"); assert "sin stop" in t and "Si cae un 20 %" in t and g.locator("#st").is_disabled() and g.locator("[data-rk='m:p']").count() == 0
    g.locator("[data-a=nueva]").tap(); assert g.locator("#o_sst").is_checked() and e("esEnv()"); guarda(); assert e("[S.pend[0].stop,S.pend[0].sst]") == [None, True]
    e("detalle('BBVA.MC');verTab('com')"); g.locator("[data-rk='s:no']").tap(); g.locator("[data-rk='h:medio']").tap(); assert not g.locator("#st").is_disabled() and float(g.input_value("#st").replace(",", ".")) > 0


def test_revisar_el_stop(abre):
    g = abre(VIEJA); e = g.evaluate
    # Compró hace meses y ha subido: el sugerido sale del cierre más alto desde la compra
    e("""()=>{const x=fila('SAN.MC'),A=(x.cierre-x.stop)/C.atr_stop,p=px(x);S.copia=Date.now();S.cambios=0;x.c=x.c.map((c,i)=>i<x.c.length-40?p*3:p*.8);x.c[x.c.length-5]=p+A;
      S.ops=[{id:'s1',cla:'accion',t:'SAN.MC',nombre:'Santander',mer:'es',mon:'€',fx:1,ent:p*.8,n:10,stop:+(p*.8-8*A).toFixed(3),r0:20,obj:null,plat:'tr',hor:'medio',tipo:'real',puesto:true,fecha:x.f[x.f.length-30],cierre:null}];vista='ops';pf=null;vO='pos';pinta()}""")
    s = e("(()=>{const x=fila('SAN.MC'),A=(x.cierre-x.stop)/C.atr_stop;return[stSug(S.ops),stDe(px(x)+A-8*A),px(x)]})()"); assert s[0]["e"] == "sube" and s[0]["s"] == s[1]
    e("abreOps(clP(S.ops[0]))"); g.locator("#d [data-a=verSt]").tap(); t = g.inner_text("#d"); assert "Sugerido hoy" in t and "Si salta" in t
    v = lambda: float(g.input_value("#st_v").replace(",", ".")); assert v() == s[1]; g.locator("[data-a=stM][data-k='12']").tap(); assert v() < s[1]; g.locator("[data-a=stM][data-k='8']").tap(); assert "36 de cada 100" in g.inner_text("#d")
    # No deja ponerlo por encima del precio, y avisa si lo bajas
    g.fill("#st_v", "9999"); g.locator("[data-a=stG]").tap(); assert "por debajo del precio" in g.inner_text("#er"); g.fill("#st_v", "0,01"); assert "arriesgas más" in g.inner_text("#st_r")
    g.fill("#st_v", str(s[1])); g.locator("[data-a=stG]").tap(); g.wait_for_function("()=>!$('d').open")
    assert e("[S.ops[0].stop,S.ops[0].r0,S.ops[0].puesto,S.ops[0].stf==hoyISO()]") == [s[1], 20, False, True] and e("avisosDe(S.ops[0]).some(z=>/falta poner el stop/.test(z[1]))")
    # Con el tuyo ya más alto, no propone bajarlo; si ha caído más que el margen, lo dice
    e("S.ops[0].stop=px(fila('SAN.MC'))*.999;abreSt(clP(S.ops[0]))"); assert "No hace falta tocarlo" in g.inner_text("#d")
    e("(()=>{const x=fila('SAN.MC');x.c[x.c.length-5]=px(x)*2;abreSt(clP(S.ops[0]))})()"); assert "saltaría ya" in g.inner_text("#d") and "Sugerido hoy" not in g.inner_text("#d")
    g.locator("[data-a=stX]").tap(); assert e("[S.ops[0].stop,S.ops[0].sst]") == [None, True]
    # Recién comprada y sin subir: no propone subirlo, pero dice si va corto para su plazo; más alejado solo si se pide
    e("""()=>{const x=fila('SAN.MC'),A=(x.cierre-x.stop)/C.atr_stop,p=px(x);S.ops=[{...S.ops[0],sst:undefined,stf:undefined,stm:undefined,ent:p*1.005,stop:p*1.005-6*A,fecha:fp(x)}];pinta()}""")
    assert e("[stSug(S.ops).e,stSug(S.ops).m]") == ["quieto", 8] and "Sugerido" not in e("stFila(clP(S.ops[0]))"); e("abreSt(clP(S.ops[0]))"); t = g.inner_text("#d"); assert "no hay motivo para subir" in t and "dejar más espacio" in t; v0 = v()
    g.locator("[data-a=stM][data-k='8']").tap(); assert "más alejado que el tuyo" in g.inner_text("#d") and v() < v0; g.locator("[data-a=stM][data-k='12']").tap(); g.locator("[data-a=stG]").tap(); g.wait_for_function("()=>!$('d').open")
    assert e("sanear(JSON.parse(JSON.stringify(S))).ops[0].stm") == 12 and e("stMg(S.ops)") == 12; e("S.ops[0].hor='corto'"); assert e("stMg(S.ops)") == 5      # al cambiar de plazo, manda el nuevo
    e("Object.assign(S.ops[0],{hor:'largo',stop:null,sst:undefined});pinta()"); assert "Sugerido" not in e("stFila(clP(S.ops[0]))") and not e("avisosDe(S.ops[0]).some(z=>/stop/.test(z[1]))"); e("S.ops[0].hor='medio';S.ops[0].sst=true")
    # Al planificar, el plazo mueve el margen y se guarda en la operación
    e("detalle('BBVA.MC');verTab('com')"); d = {}
    for h in ("corto", "medio"): g.locator(f"[data-rk='h:{h}']").tap(); d[h] = float(g.input_value("#st").replace(",", ".")); assert g.locator("#cs [aria-pressed=true]").inner_text() == "Normal"
    assert d["medio"] < d["corto"] and "36 de cada 100" in g.inner_text("#sn"); g.locator("[data-rk='h:largo']").tap(); assert g.locator("#st").is_disabled() and e("[plan.hor,plan.sst]") == ["largo", True]; e("$('d').close()")
    # En la tarjeta, abierta, y en Operaciones; un bróker cada vez
    e("S.ops.push({...S.ops[0],id:'s2',plat:'ing',stop:1,sst:undefined});S=sanear(JSON.parse(JSON.stringify(S)));pinta();abreOps(clP(S.ops[0]))"); assert "en 2 brókeres" in g.locator("#d .stf").inner_text(); g.locator("#d .stf").tap()
    g.locator("[data-a=stB][data-k='1']").tap(); assert g.locator("[data-a=stB][data-k='1']").get_attribute("aria-pressed") == "true"


def test_grafico_avanzado_en_radar(abre, nav, web):
    import feed_precios as F
    ds = [str(x.date()) for x in vigia.pd.bdate_range(end="2026-12-30", periods=300)]
    hi = dict(d=ds, c=[10 + i / 100 + (i % 7) / 50 for i in range(300)]); hi.update(o=[v - .02 for v in hi["c"]], h=[v + .05 for v in hi["c"]], l=[v - .05 for v in hi["c"]], v=[None] + [1000 + i for i in range(299)])
    o = dict(v=1, hora="2026-12-31T11:00+01:00", fx={"€": 1}, p={"SAN.MC": [13.1, "2026-12-31", "10:45"], "^IBEX": [13.1, "2026-12-31", "10:45"], "0P0001CLDK.F": [13.1, "2026-12-31", ""]}, a={"SAN.MC": [13, "2026-12-30"]}, b={}, i={}, raros=[])
    def ruta(r):
        u = r.request.url; j = F.fichas() if "catalogo" in u else ({k: hi[k] for k in "dc"} if "CLDK" in u else hi) if "historico" in u else o
        r.fulfill(json=j, headers={"Access-Control-Allow-Origin": "*"})
    for w in (320, 1200):
        c = nav.new_context(viewport=dict(width=w, height=844)); g = c.new_page(); mal = []; g.on("pageerror", lambda e: mal.append(str(e))); g.route("https://raw.githubusercontent.com/**", ruta)
        g.goto(web[0] + "precios.html#SAN.MC"); g.wait_for_selector("#hc"); g.wait_for_selector("text=Frente al IBEX 35"); g.click("[data-p='6']"); t = g.inner_text("#d")
        assert g.title().startswith("Radar") and "Media de 200 sesiones" in t and "RSI de 14 días" in t and "Cómo le fue a la regla" in t and g.locator("#gr path").count() == 2 and g.locator("#gr polyline").count() == 1
        # Velas, volumen, bandas e indicador de debajo; se recuerda al recargar
        g.click("[data-c1=velas]"); assert g.locator("#gr polyline").count() == 0 and g.locator("#gr g rect").count() > 100
        g.click("[data-c1=vol]"); g.click("[data-c1=bb]"); assert g.locator("#gr path").count() == 4
        for k in ("rsi", "macd", "caida"): g.select_option("#pn", k); assert {"rsi": "RSI", "macd": "MACD", "caida": "Caída"}[k] in g.locator("#gr svg").text_content()
        g.click("[data-c1=log]"); g.locator("#gr").hover(position=dict(x=100, y=80)); assert "ap. " in g.inner_text("#gl") and "acc." in g.inner_text("#gl")
        assert g.evaluate("document.documentElement.scrollWidth") <= w and g.evaluate("$('d').scrollWidth<=$('d').clientWidth+1")
        g.reload(); g.wait_for_selector("#hc"); g.click("[data-p='12']"); assert g.locator("[data-c1=velas]").get_attribute("aria-pressed") == "true" and g.input_value("#pn") == "caida"
        assert g.evaluate("[haceN('2026-12-31',6),haceN('2026-12-31',1),haceN('2027-03-30',1),haceN('2026-01-15',1),haceN('2026-12-31',12)]") == ["2026-06-30", "2026-11-30", "2027-02-28", "2025-12-15", "2025-12-31"]
        # Las cuentas: media, RSI de una subida continua y caída
        assert g.evaluate("[media([1,2,3,4],2),rsi(Array.from({length:20},(_,i)=>i+1)).at(-1),caida([2,4,3])]") == [[None, 1.5, 2.5, 3.5], 100, [0, 0, -25]]
        assert g.evaluate("(()=>{const c=Array.from({length:60},(_,i)=>10+Math.sin(i));const m=macd(c);return m.m.slice(0,25).every(v=>v==null)&&m.s[32]==null&&m.s[33]!=null&&m.m.length==60})()")
        # Un fondo no tiene velas ni volumen
        g.goto(web[0] + "precios.html?2#0P0001CLDK.F"); g.wait_for_selector("#hc"); assert g.locator("[data-c1=velas]").count() == 0 and g.locator("[data-c1=m50]").count() == 1 and mal == []; c.close()


def test_una_sola_grafica_y_vuelta_a_la_misma_ficha(abre):
    g = abre(VIEJA); e = g.evaluate
    for t in ("SAN.MC", "0P0001CLDK.F"):
        e("t=>detalle(t)", t); assert g.locator("#d .gav").count() == 1 and g.locator("#d #g1").count() == 0 and g.locator("#d #gh").count() == 1 and g.locator("[data-tb=gra]").count() == 0
    e("vista='hoy';pinta();detalle('SAN.MC')"); g.locator("#d .gav").tap(); g.wait_for_url("**/precios.html?de=vigia#SAN.MC"); g.wait_for_selector("tbody", state="attached")
    g.goto(g.url.split("precios.html")[0]); g.wait_for_selector("#d[open] .gav"); assert e("[vista,$('re').dataset.t,!!document.getElementById('in')]") == ["hoy", "SAN.MC", False]
    e("$('d').close();abreIndice('es')"); g.locator("#d .gav").tap(); g.wait_for_url("**/precios.html?de=vigia#%5EIBEX"); g.goto(g.url.split("precios.html")[0]); g.wait_for_selector("#ix"); e("$('d').close()")
    e("detalle('BTC-EUR')"); assert g.locator("#m .gav").count() == 1


def test_cerrar_radar_vuelve_a_vigia(abre, web):
    import feed_precios as F
    g = abre(VIEJA); o = dict(v=1, hora="2026-12-31T11:00+01:00", fx={"€": 1}, p={"SAN.MC": [13.1, "2026-12-31", "10:45"]}, a={}, b={}, i={}, raros=[])
    (web[1] / "precios.json").rename(web[1] / "p0.json"); (web[1] / "precios.json").write_text(json.dumps(o))
    try:
        g.evaluate("detalle('SAN.MC')"); g.locator("#d .gav").tap(); g.wait_for_selector("#d[open] .vv"); assert "Vigía" in g.inner_text("#ce") and g.locator("[data-p='6']").get_attribute("aria-pressed") == "true"; g.locator("#ce").tap(); g.wait_for_selector("nav:not([hidden])", state="attached"); g.wait_for_selector("#d[open] .gav"); assert "precios.html" not in g.url
    finally:
        (web[1] / "p0.json").replace(web[1] / "precios.json")


def test_indice_nasdaq_y_buscador(abre):
    g = abre(VIEJA); e = g.evaluate; e("vista='hoy';mvista='bolsa';S.mer='us';pinta()")
    assert e("[D.mer.us.indice.t,D.mer.nq.indice.t,ixO().length]") == ["^GSPC", "^NDX", 0]
    e("abreIndice('nq')"); g.wait_for_selector("#ix"); t = g.inner_text("#d")
    assert "Las 100 mayores empresas del Nasdaq" in t and "iShares Nasdaq 100" in t and "MyInvestor Nasdaq 100" in t and "Valores sobre su media" in t
    g.locator("#d [data-r='1A']").first.tap(); assert "Nasdaq 100" in g.inner_text("#d h1"); g.locator("#d .gav").tap(); g.wait_for_url("**/precios.html?de=vigia#%5ENDX"); g.goto(g.url.split("precios.html")[0]); g.wait_for_selector("#ix"); assert "Nasdaq 100" in g.inner_text("#d h1"); e("$('d').close()")
    e("abreB()"); g.fill("#bq", "nasdaq"); g.wait_for_selector("#bsl [data-ix]"); assert "iShares Nasdaq 100" in g.inner_text("#bsl"); g.locator("#bsl [data-ix]").tap(); g.wait_for_selector("#ix"); assert not e("$('bs').open")



def test_expandir_y_colapsar_todo(abre):
    ops = [OP, dict(OP, id="x2", t="BBVA.MC", nombre="BBVA"), dict(OP, id="x3", cla="fondo", t="0P0001CLDK.F", nombre="Fidelity MSCI World", stop=None)]
    g = abre(dict(VIEJA, ops=ops)); g.evaluate("vista='ops';pf=null;vO='pos';cv='todo';pinta()"); ex, co = g.locator(".exc button").first, g.locator(".exc button").last; n = lambda: g.locator("#m .pos.ab").count(); gr = lambda: g.locator("#m .gb:not([hidden])").count()
    assert n() == 0 and gr() == 2 and ex.is_disabled() and co.is_enabled()
    g.locator("#m .ph").first.tap(); assert n() == 1; co.tap(); assert n() == 0 and gr() == 0 and co.is_disabled() and g.evaluate("[cG.size,abP.size]") == [2, 0]
    g.evaluate("pinta()"); assert gr() == 0 and co.is_disabled()          # se conserva al repintar
    ex.tap(); assert gr() == 2 and n() == 0 and ex.is_disabled() and co.is_enabled() and not g.locator("#m .pd:not([inert])").count()      # la lista, sin el detalle de cada una


NAS = "S.mer='nq';mvista='bolsa';vista='hoy';pinta()"


def test_nasdaq_es_una_pagina_y_no_un_pais(abre):
    """Las acciones del Nasdaq son de EE. UU. para todo lo que se guarda y se paga; solo cambia con quién se comparan."""
    g = abre(VIEJA); e = g.evaluate
    assert e("mks()") == ["es", "us", "nq", "uk", "de"] and e("pais4()") == ["es", "us", "uk", "de"]
    n, u, r = e("deM('nq').length"), e("deM('us').length"), e("D.rec.map(x=>x.ticker)")
    assert n + len(r) == 100 and sorted(r) == ["ANT", "SPCX"] and u > 55
    assert e("[esDe(fila('NVDA'),'us'),esDe(fila('NVDA'),'nq'),esDe(fila('MU'),'us'),esDe(fila('MU'),'nq'),esDe(fila('KO'),'nq')]") == [True, True, False, True, False]
    assert e("D.todas.every(x=>['es','us','uk','de'].includes(x.mer))") and e("Object.keys(P).every(p=>stopEn(p,'nq')==stopEn(p,'us')&&cmil(p,'nq')==cmil(p,'us'))")
    e(NAS); assert "Nasdaq" in texto(g) and "Recién llegadas a bolsa" in texto(g) and "SpaceX" in texto(g) and "Coca-Cola\n" not in g.inner_text("#li")
    g.reload(); g.wait_for_selector("nav:not([hidden])")
    assert e("sanear({...JSON.parse(JSON.stringify(S)),mer:'nq'}).mer") == "nq" and e("sanear({...JSON.parse(JSON.stringify(S)),reg:'nq',regf:true}).reg") == "es"
    e("abreIndice('nq')"); assert "Nasdaq 100" in g.inner_text("#ix") and "iShares Nasdaq 100" in g.inner_text("#d"); e("$('d').close()")
    e("abreReg()"); assert "Nasdaq" not in g.inner_text("#d"); e("$('d').close()")
    e("vista='hot';hm='nq';pinta()"); assert len(texto(g)) > 200


@pytest.mark.parametrize("idioma", ["es", "en"])
def test_recien_llegada_a_bolsa(abre, idioma):
    """Sin historia para la media de 200 no hay señales, pero la ficha, el buscador, los favoritos y el plan funcionan."""
    g = abre(dict(VIEJA, idioma=idioma, fav=["ANT", "SPCX", "MU"], ops=[OP, dict(OP, id="a9", t="SPCX", nombre="SpaceX", mer="us", mon="$", fx=1.1, ent=90, stop=80)])); e = g.evaluate
    for t in ("ANT", "SPCX"):
        e(f"detalle('{t}')")
        for k in ("res", "gra", "emp", "com"):
            e(f"verTab('{k}')"); x = g.inner_text("#d"); assert not re.search(r"undefined|NaN|null|Infinity", x), (t, k, re.search(r".{30}(undefined|NaN|null|Infinity)", x))
        assert e("plan&&plan.mer") == "us" and e("plan.stop>0&&plan.stop<plan.ent"); e("iaAcc(fila('%s'))" % t); assert "null" not in e("iaAcc(fila('%s'))+iaFav('%s')" % (t, t)); e("$('d').close()")
    for v in ("mvista='favs';vista='hoy'", "vista='ops';vO='pos'", "vista='ops';vO='ana'", "vista='hot';hm='todos'"):
        e(v + ";pinta()"); assert len(texto(g)) > 80 and not re.search(r"undefined|NaN", texto(g)), v


def test_plan_por_titulos_importe_o_riesgo(abre):
    g = abre(VIEJA); e = g.evaluate
    e("detalle('SAN.MC');verTab('com')")
    assert g.locator("#cm button").all_inner_texts() == ["Importe", "Títulos", "Riesgo"] and g.locator("#bi").is_visible() and not g.locator("#bt").is_visible()
    n0 = e("plan.n"); g.click('[data-rk="m:n"]')
    assert g.locator("#bt").is_visible() and not g.locator("#bi").is_visible() and e("plan.n") == n0      # parte de lo que ya había
    g.fill("#tit", "7"); assert e("plan.n") == 7 and "con comisiones" in g.inner_text('[data-q="tit"]')
    g.click('[data-rk="n:25"]'); assert e("plan.n") == 25 and g.input_value("#tit") == "25"
    for mal in ("", "0", "2,5"):
        g.fill("#tit", mal); assert e("plan") is None and "número entero" in g.inner_text("#rr")
    g.fill("#tit", "7"); g.fill("#ent", str(e("+(num($('ent').value)*1.1).toFixed(2)")).replace(".", ",")); assert e("plan.n") == 7      # cambiar el precio no cambia los títulos
    g.click('[data-rk="m:i"]'); g.fill("#inv", "5000"); assert 0 < e("costeDe(plan)") <= 5000
    g.click('[data-rk="m:p"]'); assert g.locator("#bp").is_visible() and not g.locator("#bt").is_visible()


def test_lo_que_tengo_es_del_mercado_que_se_ve(abre):
    ops = [OP, dict(OP, id="u1", t="AAPL", nombre="Apple", mer="us", mon="$", fx=1.1), dict(OP, id="u2", t="MSFT", nombre="Microsoft", mer="us", mon="$", fx=1.1)]
    g = abre(dict(VIEJA, ops=ops)); ver = lambda m: g.evaluate("m=>{vista='hoy';mvista='bolsa';S.mer=m;pinta();return [...document.querySelectorAll('#hb [data-cv]')].map(b=>b.innerText).join('|')}", m)
    assert "Tengo 1 en España" in ver("es") and "Tengo 2 en EE. UU." in ver("us") and ver("uk") == "" and ver("de") == "" and "Tengo 2 en Nasdaq" in ver("nq")


def test_el_precio_lleva_su_hora(abre):
    ops = [OP, dict(OP, id="e1", cla="etf", t="IWDA.AS", nombre="IWDA", stop=None), dict(OP, id="f1", cla="fondo", t="0P0001CLDK.F", nombre="Fidelity MSCI World", stop=None)]
    g = abre(dict(VIEJA, ops=ops)); e = g.evaluate
    e("()=>{for(const t of['SAN.MC','IWDA.AS'])V.p[t]=[fila(t).cierre,'2099-01-04','10:15'];V.p['0P0001CLDK.F']=[14,'2099-01-04',''];vista='ops';pf=null;vO='pos';pinta()}"); t = g.locator("#m .gps").text_content()
    assert t.count("04/01/2099, 10:15") == 2 and t.count("04/01/2099") == 3; e("detalle('IWDA.AS')"); assert "Precio del 04/01/2099, 10:15 (Madrid)" in g.inner_text("#d"); e("detalle('0P0001CLDK.F')"); assert "Valor del 04/01/2099." in g.inner_text("#d"); e("$('d').close()")
    e("delete V.p['SAN.MC'];pinta()"); assert "cierre del " in g.locator("#m .gps").text_content()


def test_cruces_en_radar(nav, web):
    import numpy as np, feed_precios as F
    ds = [str(x.date()) for x in vigia.pd.bdate_range(end="2026-12-30", periods=500)]; v = np.r_[np.linspace(10, 14, 250), np.linspace(14, 9, 120), np.linspace(9, 15, 130)]
    hi = dict(d=ds, c=[round(float(x), 3) for x in v]); o = dict(v=1, hora="2026-12-31T11:00+01:00", fx={"€": 1}, p={"SAN.MC": [15, "2026-12-31", "10:45"], "0P0001CLDK.F": [15, "2026-12-31", ""]}, a={"SAN.MC": [15, "2026-12-30"]}, b={}, i={}, raros=[])
    c = nav.new_context(viewport=dict(width=320, height=844)); g = c.new_page(); mal = []; g.on("pageerror", lambda e: mal.append(str(e)))
    g.route("https://raw.githubusercontent.com/**", lambda r: r.fulfill(json=F.fichas() if "catalogo" in r.request.url else hi if "historico" in r.request.url else o, headers={"Access-Control-Allow-Origin": "*"}))
    g.goto(web[0] + "precios.html#SAN.MC"); g.wait_for_selector("#czd"); g.click("[data-p='24']"); assert g.locator("#gr .cz").count() == 2 and "muerte" in g.locator("#gr svg").text_content()
    import cruces; e = cruces.cruces(vigia.pd.Series(v.round(3))); assert g.evaluate("cruz(HI['SAN.MC'].map(p=>p[1]))") == [[i, t] for i, t in e]          # la página y el análisis cuentan igual
    t = g.inner_text("#d"); assert "Cruz dorada, desde el" in t; g.locator("#czd summary").click(); t = g.inner_text("#czd"); assert "Tras cruz de la muerte" in t and "Un día cualquiera" in t and "acciones a la vez" in t
    g.click("[data-c1=cru]"); assert g.locator("#gr .cz").count() == 0; assert g.evaluate("$('d').scrollWidth<=$('d').clientWidth+1") and g.evaluate("$('czd').open")
    g.goto(web[0] + "precios.html?2#0P0001CLDK.F"); g.wait_for_selector("#czd"); g.wait_for_timeout(200); g.locator("#czd summary").click(); assert "solo hay cruces de los dos últimos años" in g.inner_text("#czd") and mal == []; c.close()


def test_instrumentos_no_se_sale_de_radar(nav, web):
    m = json.loads((web[1] / "precios.webmanifest").read_text()); assert m["scope"] == "./"
    c = nav.new_context(); g = c.new_page(); g.goto(web[0] + "instrumentos.html?1#AAPL"); g.wait_for_url("**/precios.html-instrumentos.html?1#AAPL")      # enlaces antiguos
    g.goto(web[0] + "precios.html"); h = g.locator(".pes a").last.get_attribute("href"); assert h.startswith("precios.html")      # las instaladas antes tienen por zona precios.html
    assert g.locator('a.vlv').is_visible(); g.evaluate("sessionStorage.setItem('radar:sola','1')"); g.reload(); assert g.locator('a.vlv').is_hidden(); c.close()


def test_los_mercados_van_en_un_solo_carrusel(abre):
    g = abre(VIEJA); e = g.evaluate; e("S.mer='es';S.per=null;mvista='bolsa';vista='hoy';pinta()"); on = g.locator("#car > .on")
    assert g.locator(".pt .rd").count() == 0 and g.locator(".pt.dts button").count() == e("mks().length") and on.count() == 1; t = on.inner_text(); assert "IBEX 35" in t and "España" not in t and "Último año" not in t and "Gráfico: 1 año" in t
    g.locator(".pt [data-ir=nq]").tap(); g.wait_for_function("()=>merc()=='nq'&&/Nasdaq 100/.test(document.querySelector('#car>.on')?.innerText)"); assert "Nasdaq" in g.inner_text("#hb h2"); e("S.per='1A';pinta()"); assert "Gráfico:" not in on.inner_text()
    # Sin mercado principal: se abre en el último que se miró, y en el Perfil solo quedan los horarios
    e("vista='perfil';pf=null;pinta()"); t = g.inner_text("#m"); assert "Mercado principal" not in t and "Horarios de las bolsas" in t; e("S.ops=[];guarda()"); g.reload(); g.wait_for_selector("nav:not([hidden])"); assert e("merc()") == "nq"
    e("abreReg()"); t = g.inner_text("#d"); assert all(x in t for x in ("España", "EE. UU.", "R. Unido", "Alemania")) and g.locator("#d [data-reg]").count() == 0; e("$('d').close()"); assert not e("$('yo').className")


def test_las_dos_pestanas_de_radar_tienen_la_misma_cabecera(abre, web):
    g = abre(VIEJA); r = []
    for p in ("precios.html", "precios.html-instrumentos.html"):
        g.goto(web[0] + p); g.wait_for_function("()=>!/Cargando/.test(document.getElementById('es').textContent)")
        r.append(g.evaluate("[...document.querySelectorAll('.vlv,.ra1,.ra1 img,.pes,.pes a')].map(x=>{const b=x.getBoundingClientRect();return[x.tagName,b.x,b.y,b.width,b.height]}).concat([document.getElementById('e').getBoundingClientRect().y])"))
    assert len(r[0]) == 8 and r[0] == r[1], r


def test_radar_con_paris_y_milan(nav, web):
    import feed_precios as F
    fi = F.fichas(); d = ["2026-12-29", "2026-12-30"]; o = dict(v=1, hora="2026-12-30T12:00+01:00", fx={"€": 1, "$": 1.1, "£": .8}, i={}, raros=[], s2=None, falta=[], pas=[], b={}, hist="2026-12-30T12:00+01:00",
        p={t: [10.0, "2026-12-30", "11:00"] for t in fi}, a={t: [10.0, "2026-12-29"] for t in fi}); o["a"] |= {t: [8.0, "2026-12-29"] for t in ("AIR.DE", "AIR.PA", "ENI.MI")}
    g = nav.new_page(viewport=dict(width=390, height=844)); err = []; g.on("pageerror", lambda e: err.append(str(e)))
    g.route("https://raw.githubusercontent.com/**", lambda r: r.fulfill(json=fi if "catalogo" in r.request.url else dict(t="x", d=d, c=[9.0, 10.0]) if "historico" in r.request.url else o, headers={"Access-Control-Allow-Origin": "*"}))
    g.goto(web[0] + "precios.html"); g.wait_for_selector("tbody"); t = re.sub(r"\s+", " ", g.inner_text("#l"))
    assert "París 40" in t and "Milán 40" in t and "Otros" not in t and "CAC 40" in t and "FTSE MIB" in t and "LVMH" in t and "Ferrari" in t
    assert g.inner_text(".mvs").count("Airbus") == 1                       # cotiza en París y en Fráncfort: una sola vez
    g.evaluate("location.hash='ENI.MI'"); g.wait_for_selector("#d[open]"); assert "IT0003132476" in g.inner_text("#d") and "Comparar" in g.locator("#cm").get_attribute("aria-label") and not err; g.close()


def test_mesa_de_analisis(nav, web):
    import datetime as dt
    import feed_precios as F
    fi = F.fichas(); ds = [str(d) for k in range(1, 900) if (d := dt.date(2026, 12, 30) - dt.timedelta(k)).weekday() < 5][::-1]; c = [round(50 + k * .02 + k % 40 * .3, 2) for k in range(len(ds))]
    vela = lambda ds, c: dict(t="x", d=ds, c=c, o=[v - .1 for v in c], h=[v + .5 for v in c], l=[v - .6 for v in c], v=[1000 + k for k in range(len(c))])
    o = dict(v=1, hora="2026-12-30T12:00+01:00", fx={"€": 1, "$": 1.1, "£": .8}, i={"ITX.MC": ["09:00", [60.0, 63.0, 59.0]]}, raros=[], s2=None, falta=[], pas=[], b={}, hist="", p={t: [61.0, "2026-12-30", "11:00"] for t in fi}, a={t: [60.0, "2026-12-29"] for t in fi})
    def ruta(r):
        u = r.request.url; j = fi if "catalogo" in u else vela(ds[:-100], [v / 2 for v in c[:-100]]) if "/largo/" in u else vela(ds[-400:], c[-400:]) if "historico" in u else o
        r.fulfill(json=j, headers={"Access-Control-Allow-Origin": "*"})
    cx = nav.new_context(viewport=dict(width=1400, height=850)); g = cx.new_page(); err = []; g.on("pageerror", lambda e: err.append(str(e))); g.route("https://raw.githubusercontent.com/**", ruta); e = g.evaluate
    g.goto(web[0] + "precios.html-mesa.html#ITX.MC"); g.wait_for_function("()=>G[0]?.r?.length>500")
    assert "Inditex" in g.inner_text(".gp header") and "Media 200" in g.inner_text(".ley") and "Dónde está el precio" in g.inner_text("#d")
    # Lo antiguo se pega en la misma escala que lo reciente, y la vela de hoy sale de la línea de la sesión
    assert e("HI['ITX.MC'].length") == len(ds) and abs(e("HI['ITX.MC'][0][1]") - c[0]) < .01 and e("G[0].r.at(-1)") == ["2026-12-30", 61.0, 60.0, 63.0, 59.0, None]
    b = g.locator(".gz").bounding_box(); xy = lambda a, k: (b["x"] + b["width"] * a, b["y"] + b["height"] * k)
    def arrastra(h, p, q): g.click(f"[data-h={h}]"); g.mouse.move(*xy(*p)); g.mouse.down(); g.mouse.move(*xy(*q), steps=4); g.mouse.up()
    for k, h in enumerate(("tl", "ray", "r", "fib", "med")): arrastra(h, (.2 + k * .05, .3), (.4 + k * .05, .5))
    assert e("DIB['ITX.MC'].map(d=>d.k).join()") == "tl,ray,r,fib,med" and e("her") == ""
    g.click("[data-h=n]"); g.mouse.click(*xy(.75, .6)); g.wait_for_timeout(60); g.keyboard.type("Resultados"); assert e("DIB['ITX.MC'].at(-1).x") == "Resultados" and g.locator("#sel").is_visible()
    # Se mueve entero sin deformarse, y Ctrl+Z lo devuelve. El gráfico no se desplaza a la vez
    g.keyboard.press("Escape"); a0 = e("JSON.stringify(DIB['ITX.MC'][0])"); m = e("(()=>{const o=geo(0,DIB['ITX.MC'][0]);return[o.x+(o.X-o.x)*.25,o.y+(o.Y-o.y)*.25]})()"); v = e("JSON.stringify(G[0].ch.timeScale().getVisibleLogicalRange())")
    g.mouse.move(b["x"] + m[0], b["y"] + m[1]); g.mouse.down(); g.mouse.move(b["x"] + m[0] + 60, b["y"] + m[1] + 30, steps=4); g.mouse.up(); a1 = e("JSON.stringify(DIB['ITX.MC'][0])")
    assert a1 != a0 and e("JSON.stringify(G[0].ch.timeScale().getVisibleLogicalRange())") == v; g.keyboard.press("Control+z"); assert e("JSON.stringify(DIB['ITX.MC'][0])") == a0
    e("cam(p=>{IND.forEach(([k])=>p.ind[k]=1);p.cmp=['SAN.MC']})"); g.wait_for_function("()=>/Santander/.test(G[0].ley.innerText)&&/Estoc/.test(G[0].ley.innerText)&&/Fuerza/.test(G[0].ley.innerText)")
    for t in ("velas", "barras", "linea", "area", "ha"): e("t=>cam(p=>p.tipo=t)", t)
    for t in "SMD": e("t=>ACC.iv(t)", t)
    # Un punto: cómo estaba y qué hizo después
    e("punto={i:0,t:'ITX.MC',d:'2026-03-04'};pes='pun';panel()"); t = g.inner_text("#d"); assert "04/03/2026" in t and "Qué hizo después" in t and "6 meses" in t and "IBEX 35" in t
    # Con la gráfica fijada, la lista cambia la siguiente
    g.click("[data-b=di][data-v='4']"); g.wait_for_function("()=>G.length==4&&G.every(h=>h.r.length>100)"); g.mouse.move(*[v + 120 for v in e("(()=>{const b=G[0].z.getBoundingClientRect();return[b.x,b.y]})()")]); g.wait_for_timeout(80); g.mouse.move(b["x"] + 190, b["y"] + 140); g.wait_for_function("()=>{const f=G.slice(0,3).map(h=>h.ley.querySelector('b').textContent);return f[0]==f[1]&&f[1]==f[2]&&f[0]!='30/12/2026'}"); g.click("[data-fj='0']"); g.fill("#q", "iberdrola"); g.click("#li button"); assert e("[E.ps[0].t,E.ps[1].t,E.act]") == ["ITX.MC", "IBE.MC", 1]
    g.fill("#q", ""); e("$('vn').value='Mía';ACC.vg()"); e("ACC.di('1')"); g.reload(); g.wait_for_function("()=>G[0]?.r?.length>500"); assert e("DIB['ITX.MC'].length") == 6
    e("ACC.va('0')"); assert e("[E.dis,E.ps[1].t,E.ps[0].fijo]") == ["4", "IBE.MC", 1]
    assert e("JSON.stringify(sanoD({A:[{k:'h',a:{t:'2026-01-02',p:-1}},{k:'x'},null,{k:'h',a:{t:'2026-01-02',p:5},c:99}],B:3}))") == '{"A":[{"k":"h","a":{"t":"2026-01-02","k":0,"p":5},"c":0}]}' and e("sano({dis:'9',ps:[{t:5,ms:[['s',1],['e',20]]}]}).ps[0].ms") == [["e", 20]]
    assert not err, err; cx.close()
    # En el móvil no se ofrece, y si se abre, lo dice
    g = nav.new_page(viewport=dict(width=390, height=844)); g.route("https://raw.githubusercontent.com/**", ruta); g.goto(web[0] + "precios.html"); g.wait_for_selector("tbody"); assert g.locator(".gra").first.is_hidden()
    g.goto(web[0] + "precios.html-mesa.html"); assert "pantallas grandes" in g.inner_text("body") and g.locator("#mesa").is_hidden() and g.evaluate("document.documentElement.scrollWidth") <= 390; g.close()


def test_radar_en_ingles_y_con_banderas(nav, web):
    import feed_precios as F, feed_instrumentos as I
    fi = F.fichas(); ds = [f"{y}-{m:02}-{d:02}" for y in (2025, 2026) for m in range(1, 13) for d in range(1, 29)]; c = [10 + k % 60 * .1 + k * .002 for k in range(len(ds))]
    o = dict(v=1, hora="2026-12-30T12:00+01:00", fx={"€": 1, "$": 1.1, "£": .8}, i={"ITX.MC": ["09:00", [10.0, 10.2, 10.1]]}, raros=["SAN.MC"], s2=None, falta=["BBVA.MC"], pas=[29376000, 29376015], b={t: [9.0, 8.0, 9.5, 7.0] for t in fi}, hist="2026-12-30T12:00+01:00",
        p={t: [11.5, "2026-12-30", "11:00"] for t in fi}, a={t: [11.0, "2026-12-29"] for t in fi}); o["p"]["TEF.MC"] = [4.0, "2026-12-29", "17:00"]
    y = dict(dia="2026-12-30", pais="Spain", ciudad="Corunna", empleados=1000, acciones=3e9, bpa=1.5, roe=30.0, margen=12.0, crece=5.0, deuda=10, fs=dict(p=7, n=9), res=["2027-03-10", 1], dv=dict(t=.5, a=[[2026, .5]]), pdi=["2027-04-01", .2], obj=[12, 9, 15, 20], trim="2026-10-31")
    ins = dict(v=1, hora="2026-12-30T06:00+01:00", i={m["ticker"]: dict(id=m["id"], **{k: m[k] for k in I.SOLO if m[k]}, y=y if m["tipo"] == "accion" else dict(dia="2026-12-30", gestora="X", inicio="2020-01-02"), **({"av": ["Comisión: aquí 0,20 % y en la fuente 0,22 %"]} if m["tipo"] == "etf" else {})) for m in I.lee_maestro()})
    def ruta(r):
        u = r.request.url; r.fulfill(json=fi if "catalogo" in u else ins if "instrumentos" in u else dict(t="x", d=ds, c=c, o=c, h=[v + .2 for v in c], l=[v - .2 for v in c], v=[1000] * len(c)) if "historico" in u or "/largo/" in u else o, headers={"Access-Control-Allow-Origin": "*"})
    nombres = {n for m in I.lee_maestro() for n in re.findall(r"\w+", m["nombre"] + " " + m["indice"])} | {"Vigía", "DE"}
    def espanol(t): return sorted({w for w in re.findall(r"[^\W\d_]+", t) if (re.search("[áéíóúñ]", w) or w.lower() in {"de", "el", "los", "las", "por", "con", "sin", "desde", "hoy", "mes", "año", "ver", "cierre", "precio", "media", "del", "que", "una", "quitar", "fondo", "cada"}) and w not in nombres})
    cx = nav.new_context(viewport=dict(width=1400, height=850)); g = cx.new_page(); err = []; g.on("pageerror", lambda e: err.append(str(e))); g.route("https://raw.githubusercontent.com/**", ruta); e = g.evaluate
    todo = "[document.title,document.body.innerText,...[...document.querySelectorAll('[aria-label],[title],[placeholder]')].flatMap(x=>['aria-label','title','placeholder'].map(a=>x.getAttribute(a)||''))].join(' | ')"
    g.goto(web[0] + "precios.html"); g.wait_for_selector("tbody"); assert "Lo que más se mueve hoy" in g.inner_text("#l") and g.locator(".mv button").count() == g.locator(".mv .bn").count()
    # Por mercado, la bandera va en el título y no en las filas; donde se mezclan, en cada fila. En la ficha, siempre
    for pag in ("precios.html", "precios.html-instrumentos.html"):
        g.goto(web[0] + pag); e("localStorage.setItem('precios:favoritos','[\"MC.PA\"]')"); g.reload(); g.wait_for_selector("tbody")
        for s in g.locator("section:has(tbody)").all():
            tt, nf, nb = s.locator("h2").inner_text(), s.locator("tbody tr").count(), s.locator("tbody .bn").count(); uno = any(z in tt for z in ("España", "EE. UU.", "Reino Unido", "Alemania", "París", "Milán", "Cripto"))
            assert s.locator("h2 .bn").count() == uno and nb == (0 if uno else nf), (pag, tt)
        assert g.locator("section").first.locator("tbody .bn").get_attribute("aria-label") == "Francia"; e("location.hash='MC.PA'"); g.wait_for_selector("#d[open]"); assert g.locator("#dn .bn").count() == 1
    g.goto(web[0] + "precios.html-mesa.html"); g.wait_for_selector("#li button"); n = g.locator("#li .bn").count(); assert n == g.locator("#li button").count() and not g.locator("#fb .bn").count()
    g.select_option("#fg", "París"); assert not g.locator("#li .bn").count() and g.locator("#fb .bn").count() == 1; g.fill("#q", "inditex"); assert g.locator("#li .bn").count() == 1; e("localStorage.clear()"); g.goto(web[0] + "precios.html"); g.wait_for_selector("tbody")
    g.click("[data-idi=en]"); g.wait_for_selector("tbody"); assert e("IDI") == "en" and "Biggest moves today" in g.inner_text("#l") and "11.5" in g.inner_text("#l")
    e("document.querySelectorAll('details').forEach(d=>d.open=true)"); assert espanol(e(todo)) == []
    for t, p in (("ITX.MC", "12"), ("ITX.MC", "d"), ("^FCHI", "6"), ("BTC-EUR", "24")):
        e("t=>{location.hash=t}", t); g.wait_for_selector("#d[open]"); e("p=>{PER=p;ficha(FI);document.querySelectorAll('details').forEach(d=>d.open=true)}", p); g.wait_for_timeout(150); assert espanol(g.inner_text("#d")) == [], t
    g.goto(web[0] + "precios.html-instrumentos.html"); g.wait_for_selector("tbody"); e("document.querySelectorAll('details').forEach(d=>d.open=true)"); assert espanol(e(todo)) == []
    for t in ("ITX.MC", "IWDA.AS", "^IBEX", "0P0001CLDK.F"): e("t=>{location.hash=t}", t); g.wait_for_selector("#d[open]"); assert espanol(g.inner_text("#d")) == [], t
    g.goto(web[0] + "precios.html-mesa.html#ITX.MC"); g.wait_for_function("()=>G[0]?.r?.length>500"); e("ACC.di('2');cam(p=>{IND.forEach(([k])=>p.ind[k]=1);p.cmp=['MC.PA']})")
    for pe in ("lec", "pun", "not"):
        e("pe=>{punto={i:E.act,t:P().t,d:'2026-02-10'};DIB[P().t]=TD.map(k=>({k,a:{t:'2026-02-10',k:0,p:11},b:{t:'2026-03-10',k:0,p:12},c:0,x:''}));sel={t:P().t,n:7};pes=pe;barra();panel();document.querySelectorAll('details').forEach(d=>d.open=true)}", pe); g.wait_for_timeout(100); assert espanol(e(todo)) == [], pe
    assert e("L('a','b')") == "b" and not err, err; cx.close()
    # Lo escrito en las páginas tiene su traducción
    for f in ("precios.html", "precios.html-instrumentos.html", "precios.html-mesa.html"):
        h = (R / "web" / f).read_text(encoding="utf-8"); h = re.sub(r"<(script|style)\b.*?</\1>", "", h, flags=re.S); js = (R / "web/idioma.js").read_text(encoding="utf-8")
        falta = [t for t in {x.strip() for x in re.findall(r">([^<>]+)<", h)} if re.search("[a-zñ]{4}", t) and f'"{t}":' not in js and t not in ("Radar", "Google Sheets", "Excel", "Yahoo Finance", "Kraken", "‹ Vigía", "Instrumentos · Radar", "Radar · Vigía", "Mesa de análisis · Radar")]; assert falta == [], (f, falta)


@pytest.mark.parametrize("idioma", ["es", "en"])
def test_feedback_y_enlace_para_un_amigo(abre, idioma):
    from urllib.parse import parse_qs, urlparse
    g = abre(dict(VIEJA, idioma=idioma)); e = g.evaluate
    e("window.__s=[];navigator.share=async o=>{__s.push(o)};window.open=(u,t,f)=>{window.__u=[u,t,f]};vista='perfil';pf=null;pinta()")
    assert e("[...document.querySelectorAll('#m .lst')].at(-1).innerText").count("\n") >= 3 and e("[...document.querySelectorAll('#m button.c')].at(-1).dataset.a") == "fb"       # abajo del todo
    g.click("#m [data-a=amigo]"); g.wait_for_function("()=>__s.length==1"); s = e("__s[0]"); assert s["url"].endswith("/vigia-ibex/") and "?" not in s["url"]
    g.click("#m [data-a=fb]"); g.click("#d [data-a=fbG]"); assert g.inner_text("#er") and e("window.__u") is None           # vacío no se manda
    g.fill("#fbt", "No encuentro el Ibex & Cía #1"); g.click("#d [data-a=fbQ][data-k=fallo]"); assert g.input_value("#fbt").startswith("No encuentro")
    g.click("#d [data-a=fbG]"); u, t, f = e("window.__u"); q = parse_qs(urlparse(u).query); assert u.startswith("https://github.com/olongomartin/vigia-ibex/issues/new?") and (t, f) == ("_blank", "noopener")
    assert q["title"][0].startswith("Feedback: " + ("Fallo" if idioma == "es" else "Bug")) and "Ibex & Cía #1" in q["body"][0] and "Vigía " in q["body"][0] and not re.search(r"SAN\.MC|€|Santander", q["body"][0])
    g.uncheck("#fbd"); g.click("#d [data-a=fbG]"); assert parse_qs(urlparse(e("window.__u[0]")).query)["body"][0] == "No encuentro el Ibex & Cía #1"
    g.click("#d [data-a=fbC]"); g.wait_for_function("()=>__s.length==2"); assert "Ibex" in e("__s[1].text")


@pytest.mark.parametrize("idioma", ["es", "en"])
def test_perfil_agrupado_y_resetear(abre, idioma):
    g = abre(dict(VIEJA, idioma=idioma)); e = g.evaluate; e("vista='perfil';pf=null;pinta()")
    # El menú son filas que llevan a algo, sin repetir ninguna, y cada pantalla abre
    fs = e("[...document.querySelectorAll('#m .lst button.c')].map(b=>b.dataset.pf||b.dataset.a||b.dataset.v)"); assert len(fs) == len(set(fs)) and g.locator("#m .lst .seg").count() == 0 and g.locator("#m h2").count() == 7
    assert set(e("Object.keys(PF())")) - set(fs) == {"meta", "frenos"}
    for k in ("idioma", "modo", "privacidad", "aspecto"): e("k=>{pf=k;pinta()}", k); assert g.locator("#m .seg, #m .tms").count() >= 1 and not re.search("undefined|NaN", texto(g)), k
    e("localStorage.setItem('radar:dibujos','{}');localStorage.setItem('vigia-pruebas','x');pf=null;pinta()"); assert e("[...document.querySelectorAll('#m button')].at(-1).dataset.a") == "rst"
    # No se borra nada hasta marcar la casilla
    g.click("#m [data-a=rst]"); b = g.locator("#rsb"); assert b.is_disabled() and ("no se puede deshacer" if idioma == "es" else "can't be undone") in g.inner_text("#d"); e("A.rstS()"); assert e("leeTodo(localStorage.getItem(K)).ops.length") > 0
    e("version('x')"); g.check("#rsk"); b.click(); g.wait_for_function("()=>typeof S!='undefined'&&S&&document.querySelector('#d[open] [data-a=bvI]')")
    assert e("[S.ops.length,S.fav.length,S.plan]") == [0, 0, None] and e("Object.keys(localStorage).filter(k=>k=='vigia-versiones').length") == 0 and e("[localStorage.getItem('radar:dibujos'),localStorage.getItem('vigia-pruebas')]") == ["{}", "x"]


def test_radar_abre_con_lo_guardado_y_filtra_por_grupo(nav, web):
    import feed_precios as F
    fi = F.fichas(); o = dict(v=1, hora="2026-12-30T12:00+01:00", fx={"€": 1}, i={"ITX.MC": ["09:00", [60.0, 61.0, 62.0]]}, raros=[], s2=None, falta=[], pas=[], b={}, hist="", p={t: [61.0, "2026-12-30", "11:00"] for t in fi}, a={t: [60.0, "2026-12-29"] for t in fi})
    cx = nav.new_context(viewport=dict(width=390, height=844)); g = cx.new_page(); err, paro = [], [False]; g.on("pageerror", lambda e: err.append(str(e)))
    def ruta(r):
        if not paro[0]: r.fulfill(json=fi if "catalogo" in r.request.url else dict(t="x", d=["2026-12-28", "2026-12-29"], c=[59.0, 60.0]) if "historico" in r.request.url else o, headers={"Access-Control-Allow-Origin": "*"})
    g.route("https://raw.githubusercontent.com/**", ruta); g.goto(web[0] + "precios.html"); g.wait_for_selector("tbody"); g.wait_for_function("async()=>!!(await guardado(RAMA+'catalogo.json'))&&!!(await guardado(RAMA+'precios.json'))&&!document.documentElement.dataset.act")
    assert "Actualizando" not in g.inner_text("#es") and g.locator(".esq").count() == 0
    # Con la red parada, la lista sale igual y dice que está actualizando
    paro[0] = True; g.goto(web[0] + "precios.html"); g.wait_for_selector("tbody"); assert "Actualizando" in g.inner_text("#es") and "Inditex" in g.inner_text("#l") and g.locator("tr[data-t='ITX.MC'] .mi.su").count() == 1
    # Un grupo: solo lo suyo, entero. El buscador mira en todos
    g.click("#gc button >> text=España"); n = sum(v[2] == "es" and v[1] == "accion" for v in fi.values()); assert g.locator("section").count() == 1 and g.locator("tbody tr").count() == n and g.locator("#x").is_hidden()
    g.evaluate("scrollTo(0,900)"); g.wait_for_timeout(50); assert g.evaluate("['.pf','.bus'].map(k=>Math.round(document.querySelector(k).getBoundingClientRect().top))") == [0, 53]; g.click("#gc button >> text=París"); g.wait_for_timeout(400)
    assert "LVMH" in g.inner_text("#l") and g.evaluate("document.querySelector('section').getBoundingClientRect().top>=document.querySelector('.bus').getBoundingClientRect().bottom"); g.fill("#q", "inditex"); assert g.locator("tbody tr").count() == 1
    g.fill("#q", ""); g.click("#gc button[aria-label=Favoritos]"); assert "marca la estrella" in g.inner_text("#l"); g.click("#gc button >> text=Todo"); assert g.locator("section").count() > 8 and not err, err; cx.close()


def test_radar_favoritos_son_los_mismos_en_las_dos_paginas(nav, web):
    import feed_instrumentos as I, feed_precios as F
    o, _, _ = I.pasada(I.lee_maestro(), None, I.datetime(2026, 12, 30, 6, tzinfo=I.MADRID), lambda m, h: dict(mon="EUR"), lambda m: None, lambda e, h: {}); fi = F.fichas()
    pr = dict(v=1, hora="2026-12-30T12:00+01:00", fx={"€": 1}, i={}, raros=[], s2=None, falta=[], pas=[], b={}, hist="", p={t: [61.0, "2026-12-30", "11:00"] for t in fi}, a={t: [60.0, "2026-12-29"] for t in fi})
    cx = nav.new_context(viewport=dict(width=390, height=844)); g = cx.new_page(); err = []; g.on("pageerror", lambda e: err.append(str(e)))
    g.route("https://raw.githubusercontent.com/**", lambda r: r.fulfill(json=o if "instrumentos.json" in r.request.url else fi if "catalogo" in r.request.url else pr if "precios.json" in r.request.url else {}, headers={"Access-Control-Allow-Origin": "*"}))
    g.goto(web[0] + "precios.html-instrumentos.html"); g.wait_for_selector("tbody"); tit = lambda: g.locator("section h2").first.inner_text()
    assert "Favoritos" not in tit(); g.click("#gc button[aria-label=Favoritos]"); assert "marca la estrella" in g.inner_text("#l")
    # Se marca en Instrumentos y sale en Precios
    g.click("#gc button >> text=Todo"); g.evaluate("location.hash='ITX.MC'"); g.wait_for_selector("#d[open]"); g.click("#fv"); assert g.get_attribute("#fv", "aria-pressed") == "true" and g.evaluate("document.activeElement.id") == "fv"
    g.click("#ce"); assert "Favoritos" in tit() and g.locator("section").first.locator("tbody tr").count() == 1
    g.fill("#q", "inditex"); assert g.locator("tbody tr").count() == 1; g.goto(web[0] + "precios.html"); g.wait_for_selector("tbody"); assert "Favoritos" in tit() and "Inditex" in g.locator("section").first.inner_text()
    # Se quita en Precios y desaparece de Instrumentos
    g.evaluate("location.hash='ITX.MC'"); g.wait_for_selector("#d[open]"); g.click("#fv"); g.goto(web[0] + "precios.html-instrumentos.html"); g.wait_for_selector("tbody"); assert "Favoritos" not in tit() and not err, err; cx.close()
