# Vigía

App de móvil que cada día laborable, tras el cierre, muestra qué valores de España (IBEX y continuo), EE. UU., Alemania y Reino Unido cierran en máximos de un año. No envía órdenes: compras y vendes tú.

## Puesta en marcha

1. Repositorio **público** `vigia-ibex` (GitHub Pages gratis lo exige). Solo contiene código y datos de mercado; tus operaciones se quedan en tu móvil.
2. Settings > Pages > Source: **GitHub Actions**.
3. Actions > vigia > Run workflow. En unos minutos la app estará en `https://TU_USUARIO.github.io/vigia-ibex/`.
4. Ábrela en el móvil y añádela a la pantalla de inicio antes de anotar nada.

## Avisos por Telegram (opcional)

Crea un bot con @BotFather, escríbele un mensaje y guarda `TELEGRAM_TOKEN` y `TELEGRAM_CHAT_ID` en Settings > Secrets and variables > Actions. Nunca los pongas en un archivo. Avisa de máximos nuevos y de valores que cierran bajo su media: un mensaje para España y Alemania y otro, de noche, para EE. UU.

**Caídas fuertes:** `caidas.py` avisa por Telegram y en la portada cuando un índice o Bitcoin supera los umbrales de `caidas` en `config.json`. Se eligieron con `alertas_caida.py` (rama `investigacion`) para que salten unas 12 veces al año o menos por mercado. `sitio/caidas.json` recuerda lo avisado. Los favoritos solo se miran en el móvil. Para probar Telegram: Actions > vigia > Run workflow > «Enviar un mensaje de prueba».

**Resumen de la mañana:** al publicar el primer resumen de cada mañana, de lunes a viernes, `resumen.py` lanza `resumen.yml`, que manda la versión corta por Telegram.

## Publicar y volver atrás

1. Todo lo que se sube a `main` aparece solo en `/vigia-ibex/pruebas/`, con una copia aparte de tu cartera.
2. Para que llegue a todos: Actions > **publicar** > Run workflow, con la versión vacía. Antes pasa las pruebas de `tests/`; si fallan, no se publica.
3. Para volver atrás: lo mismo, escribiendo la versión, por ejemplo `v13.2`.

La app publicada es la rama `estable`; cada versión tiene su etiqueta. Un cambio en `valores.csv` o `productos.csv` también necesita publicarse.

**Precios raros:** si uno cambia más de un 35 % (50 % en cripto) frente al último cierre, se publica marcado y la app avisa a quien lo tenga. Si son muchos a la vez, o falta más del 30 % de un mercado, se queda lo anterior. Si has quitado muchos valores a propósito, ejecuta una vez con `FORZAR=1`.

**Segunda fuente (opcional):** con la clave de Sparcero en el secreto `SPARCERO_KEY` (Settings > Secrets and variables > Actions), `fuente2.py` confirma o corrige los precios raros y cubre los valores europeos que Yahoo no dé. Es gratis y se puede mostrar si nadie paga por los datos, con el texto «Data by Sparcero». Sin clave, todo funciona como antes. El histórico y las señales siguen saliendo solo de Yahoo.

## Cambios

- **Instrumentos:** se dan de alta y se cambian en `instrumentos/maestro.csv` (separado por `|`). Después, `python feed_instrumentos.py --listas` rehace las cuatro listas de abajo, que ya no se tocan a mano.
- **Valores:** `valores.csv`, con el ticker de Yahoo Finance. Necesitan unas 260 sesiones de histórico. La columna `mercado` es `es`, `us`, `de` o `uk`. Revísalo cuando cambien los índices. Si añades uno, pon su descripción (español e inglés) en `descripciones.csv`.
- **Regla y costes del backtest:** `config.json`. Las comisiones de cada plataforma están en `web/js/`.
- **Fondos y ETFs:** `productos.csv` (separado por `|`), con ISIN, comisión e índice. Las comisiones se ponen a mano: revísalas de vez en cuando.
- **Histórico alternativo:** si Yahoo trae mal el histórico de un producto, pon en `historico` (última columna de `productos.csv`) otras cotizaciones suyas, separadas por espacios. El precio actual sigue siendo el del ticker.
- **Riesgo:** 1R es lo que arriesgabas al comprar y se guarda en la operación. El tope de cartera (6 % por defecto) se cambia en Perfil.
- **Horarios:** Perfil > Horarios de las bolsas. La app se abre en el último mercado que se miró; `S.reg` ya no se usa. Las horas de las señales (`senalD` en `web/js/`) deben coincidir con los `cron` de `diario.yml`.
- **Previsiones macro:** `macro.json`, a mano y con sus fuentes. El tipo oficial y la inflación se leen solos (`macro.py`); si el tipo cambia, la app avisa de que las previsiones pueden estar anticuadas.
- **Probar en el ordenador:** `pip install -r requirements.txt` y `python vigia.py --demo` crea `demo.html` con precios inventados.

## Límites

- Yahoo Finance es una fuente no oficial y puede fallar. Comprueba el precio en tu plataforma.
- GitHub puede retrasar la ejecución.
- El histórico usa la lista actual de valores, así que sale mejor de lo que habría sido.
- En Reino Unido la regla falló en las pruebas (+2,5 % al año frente a +8,4 % de mantener): se muestra sin avisos (`sin_regla` en `config.json`).
- La regla se eligió entre 62 combinaciones (`investigar.py`, rama `investigacion`). Si la cambias, actualiza también `en_vivo` en `config.json`: es la única prueba limpia.
- **Semáforo y probabilidades (6.0):** los umbrales están en `juicio` y las tablas `TG` y `vEspera` de `web/js/`. Salen de `entradas.py` y `entradas2.py`, en la rama `investigacion`. Si cambias el stop o la lista de valores, repítelas.
- **Prueba en vivo:** `semaforo.csv` guarda el color de cada valor en cada sesión y no se corrige después. `semaforo()` en `vigia.py` y `juicio()` en `web/js/` tienen que dar lo mismo. Si cambias las condiciones, sube `VERSION_LUZ`.
- **Plan y revisión:** se guardan solo en el móvil, dentro de la copia de seguridad.
- **Aspecto:** los colores están al principio de `web/css/010-base.css`. `.no` es el panel azul noche y cambia los colores de lo que lleva dentro: úsalo una vez por pantalla. La letra es Barlow (licencia OFL), en `web/letra`.
- **Horarios:** GitHub se salta intentos programados. Hay uno cada hora y dos tras los cierres. Todos llaman a `vigia.py --toca`, que mira lo último publicado y hace el análisis si falta, o solo precios y noticias. Los avisos de Telegram se apuntan en `avisos`, dentro de `datos.json`, para no repetirlos.
