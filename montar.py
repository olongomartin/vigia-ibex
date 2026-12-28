"""Junta la app en un solo index.html: web/index.html + web/css/*.css + web/js/*.js, por orden de nombre.
Uso: python montar.py ORIGEN DESTINO     (por ejemplo: python montar.py web sitio)
No necesita instalar nada."""
import hashlib, json, shutil, sys
from pathlib import Path


def junta(web):
    """El HTML completo. Una versión antigua, con todo en index.html, se devuelve tal cual."""
    web = Path(web)
    html = (web / "index.html").read_text(encoding="utf-8")
    for marca, patron in (("/*CSS*/", "css/*.css"), ("/*JS*/", "js/*.js")):
        fs = sorted(web.glob(patron))
        if fs:
            assert html.count(marca) == 1, marca
            html = html.replace(marca, "".join(f.read_text(encoding="utf-8") for f in fs))
    return html


def monta(web, destino):
    """Deja la app lista para publicar, con su huella: así el móvil sabe si está anticuado."""
    web, destino = Path(web), Path(destino)
    shutil.copytree(web, destino, dirs_exist_ok=True, ignore=lambda d, fs: [f for f in fs if f in ("css", "js") and Path(d) == web])
    html = junta(web)
    v = hashlib.sha256(html.encode()).hexdigest()[:7]
    assert html.count("__HUELLA__") == 1
    (destino / "index.html").write_text(html.replace("__HUELLA__", v), encoding="utf-8")
    (destino / "version.json").write_text(json.dumps(dict(v=v)), encoding="utf-8")


if __name__ == "__main__":
    monta(*sys.argv[1:3])
