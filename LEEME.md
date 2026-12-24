# Vigía IBEX

App de móvil que cada día laborable, tras el cierre, muestra qué valores del IBEX y del continuo cierran en máximos de un año. No envía órdenes: compras y vendes tú.

## Puesta en marcha

1. Repositorio **público** `vigia-ibex` (GitHub Pages gratis lo exige). Solo contiene código y datos de mercado; tus operaciones se quedan en tu móvil.
2. Settings > Pages > Source: **GitHub Actions**.
3. Actions > vigia > Run workflow. En unos minutos la app estará en `https://TU_USUARIO.github.io/vigia-ibex/`.
4. Ábrela en el móvil y añádela a la pantalla de inicio antes de anotar nada.

## Avisos por Telegram (opcional)

Crea un bot con @BotFather, escríbele un mensaje y guarda `TELEGRAM_TOKEN` y `TELEGRAM_CHAT_ID` en Settings > Secrets and variables > Actions. Nunca los pongas en un archivo. Avisa de máximos nuevos y de valores que cierran bajo su media.

## Cambios

- **Valores:** `valores.csv`, con el ticker de Yahoo Finance. Necesitan unas 260 sesiones de histórico. Revísalo cuando cambie el IBEX.
- **Regla y costes del backtest:** `config.json`. Las comisiones de cada plataforma están en `web/index.html`.
- **Probar en el ordenador:** `pip install -r requirements.txt` y `python vigia.py --demo` crea `demo.html` con precios inventados.

## Límites

- Yahoo Finance es una fuente no oficial y puede fallar. Comprueba el precio en tu plataforma.
- GitHub puede retrasar la ejecución.
- El histórico usa la lista actual de valores, así que sale mejor de lo que habría sido.
- La regla se eligió entre 62 combinaciones (`investigar.py`, rama `investigacion`). Si la cambias, actualiza también `en_vivo` en `config.json`: es la única prueba limpia.
