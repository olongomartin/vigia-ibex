# Vigía: cómo se trabaja aquí

- **Un push a `main` NO llega a los usuarios.** Se publica en `/vigia-ibex/pruebas/`. La app de todos sale de la rama `estable`.
- **Publicar:** Actions > publicar (sin versión). Pasa las pruebas, crea la etiqueta `vX.Y` y mueve `estable`. Hazlo solo cuando Oscar haya visto la versión de pruebas y lo pida.
- **Volver atrás:** Actions > publicar, con `version` = `v13.2`, por ejemplo.
- **No toques `estable` a mano** ni publiques si fallan las pruebas.
- **Antes de subir:** `python vigia.py --demo && pytest -q tests`. Sube `APP` en `web/index.html` en cada cambio visible.
- Puede haber otra sesión trabajando: `git pull` antes de empezar y antes de subir.
- **Datos de las personas:** viven en su `localStorage`, en cuatro cajones (`vigia:operaciones`, `vigia:objetivo`, `vigia:fuera`, `vigia:ajustes`) más la copia entera de siempre (`vigia`), que es el respaldo. Todo pasa por `guarda()` y `leeTodo()`: no escribas esas claves en otro sitio. Un campo que no sea un ajuste va en `CAJ`. Un campo nuevo necesita valor por defecto en `base()` y lectura tolerante en `sanear()`. Nunca renombres ni borres un campo sin leer también el antiguo. Añade a `tests/` una copia con el formato anterior.
- **Letra:** usa la escala `--l0` a `--l7` de `web/index.html`. Nunca un tamaño en px suelto por debajo de 24, y nada puede ser más grande que el nivel del que depende.
- Todo texto visible va en español e inglés con `L()`. Escapa con `esc()` lo que escriba la persona o devuelva una IA.
- **Capas:** app (`web/`), mercado (`analisis.json`: series y señales; `activos.json`: qué es cada activo, sus cuentas y dividendos; `precios.json`; `noticias.json`; `caidas.json`; `datos.json` y `datos2.json` son lo mismo junto, para `vigia.py` y las versiones antiguas) y personas (cajones). Ningún dato personal va en archivos de mercado, en el repositorio ni en la red.
- El repositorio es público: nada de carteras, claves ni nombres.
