# Vigía: cómo se trabaja aquí

- **Un push a `main` NO llega a los usuarios.** Se publica en `/vigia-ibex/pruebas/`. La app de todos sale de la rama `estable`.
- **Publicar:** Actions > publicar (sin versión). Pasa las pruebas, crea la etiqueta `vX.Y` y mueve `estable`. Por ahora, publica siempre después de cada cambio, sin preguntar: Oscar es el único que usa la app (lo pidió el 28/12/2026). Si pide probar algo antes, déjalo solo en `/pruebas/`. Cuando haya más usuarios, vuelve a esperar a que lo vea y lo pida.
- **Volver atrás:** Actions > publicar, con `version` = `v13.2`, por ejemplo.
- **Código por módulos:** la app se edita en `web/css/` y `web/js/`, no en `web/index.html`, que es solo el armazón. `montar.py` los junta por orden de nombre en un único `<script>`: comparten nombres, así que no repitas uno. Si tu copia es anterior a la 15.3, pasa tus cambios a su módulo; no vuelvas a subir el `index.html` entero.
- **No toques `estable` a mano** ni publiques si fallan las pruebas.
- **Antes de subir:** `python vigia.py --demo && pytest -q tests`. Sube `APP` (`web/js/020-datos-personales.js`) en cada cambio visible.
- Puede haber otra sesión trabajando: `git pull` antes de empezar y antes de subir.
- **Datos de las personas:** viven en su `localStorage`, en cuatro cajones (`vigia:operaciones`, `vigia:objetivo`, `vigia:fuera`, `vigia:ajustes`) más la copia entera de siempre (`vigia`), que es el respaldo. Todo pasa por `guarda()` y `leeTodo()`: no escribas esas claves en otro sitio. Un campo que no sea un ajuste va en `CAJ`. Un campo nuevo necesita valor por defecto en `base()` y lectura tolerante en `sanear()`. Nunca renombres ni borres un campo sin leer también el antiguo. Añade a `tests/` una copia con el formato anterior.
- **Dos bloques** (`web/js/115-dos-bloques.js`): con `S.man` puesto, la cartera va por inversión activa y trading, `S.plan` y `S.meta` valen null y lo anterior queda en `S.man.prev`. No añadas avisos del reparto antiguo sin mirar `S.man`.
- **Importes ocultos:** lo que es de la persona (importes, unidades) se pinta con `eu()`, `euR()`, `uds()` o `priv()`, que lo marcan para taparlo (`web/js/025-privacidad.js`). Para tarifas y simulaciones, `eu0()`. Un texto que salga de la app se limpia con `sinM()`.
- **Letra:** usa la escala `--l0` a `--l7` de `web/css/010-base.css`. Nunca un tamaño en px suelto por debajo de 24, y nada puede ser más grande que el nivel del que depende.
- Todo texto visible va en español e inglés con `L()`. Escapa con `esc()` lo que escriba la persona o devuelva una IA.
- **Capas:** app (`web/`), mercado (`analisis.json`: series y señales; `activos.json`: qué es cada activo, sus cuentas y dividendos; `precios.json`; `noticias.json`; `caidas.json`; `datos.json` y `datos2.json` son lo mismo junto, para `vigia.py` y las versiones antiguas) y personas (cajones). Ningún dato personal va en archivos de mercado, en el repositorio ni en la red.
- **Feed de precios, pieza aparte:** `feed_precios.py` + `.github/workflows/precios.yml` publican `precios.json` en la rama `precios` (un solo commit) y la app lo lee con `web/js/035-feed-precios.js`. No depende del análisis ni de la web. `vigia.py` solo guarda una copia de respaldo. Los fondos van aquí también: se toma lo más nuevo entre el histórico y la ficha de Yahoo.
- **Precios:** Yahoo manda; `fuente2.py` (Sparcero) confirma, corrige o rellena. Donde salga un precio suyo tiene que leerse «Data by Sparcero».
- El repositorio es público: nada de carteras, claves ni nombres.
