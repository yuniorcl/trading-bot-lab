# Datos y modelo de ejecución

## Dataset y proveedor
CSV inicial: symbol, timestamp (UTC ISO8601), open, high, low, close, volume; documentar si timestamp significa apertura/cierre, intervalo, feed, ajuste y zona del origen. Opcionales bid/ask, trade_count, available_at, halt status. Validar OHLC, volumen no negativo, duplicados, orden, zona horaria, huecos, calendario y precios positivos; cuarentena y reporte en vez de rellenar huecos silenciosamente. Mantener raw y normalized separados y hash de archivos. 5m agregado con alineación ET/cierre; solo utilizar velas completas. Nunca confundir ausencia de operaciones con halt.

Dataset de universo: tickers y fecha seleccionados, corporate actions (splits/reverse splits, cambios de símbolo, delistings), float y catalyst point-in-time cuando exista. Guardar precios sin ajustar para ejecución; comparativas ajustadas documentadas con ratios y fechas efectivas. Evitar supervivencia y seleccionar ganadores conocidos. Documentar cobertura y licencia; no extraer datos de TradingView por métodos no autorizados.

## CSV canónico v1 (`bar-csv/1`)
Formato propio del lab, independiente del proveedor (ADR-010). Cada fuente (Alpaca primero) se convierte a él; el importador solo lee este formato. Spec: `bar-csv-import` y `data-coverage-report`.

- Cabecera exacta, en este orden: `symbol,timeframe,open_at_utc,open,high,low,close,volume,feed`. UTF-8; un solo timeframe (`1m` o `5m`) por archivo.
- `open_at_utc`: apertura de la vela en ISO 8601 con designador UTC explícito (`+00:00` o `Z`); otro offset o una hora sin zona va a cuarentena. `close_at` se deriva del timeframe.
- Precios en decimal exacto; volumen entero no negativo; `feed` declara el origen (`SIP`, `IEX`, `SYNTHETIC`...).
- Archivo rechazado entero (código 1) por cabecera, codificación, archivo vacío o timeframes mezclados. Fila a cuarentena (código 2), nunca reparada: valor inválido, invariante de `MarketBar`, duplicado (exacto: se conserva el primero; en conflicto: todas), fuera de 04:00–20:00 ET de un día de mercado o fuera de la cobertura del calendario.
- `make import-csv FILE=<csv> OUT=<dir>` escribe `report.json` (determinista: SHA-256 del archivo, contadores, feeds, cobertura y huecos de sesión regular por símbolo y día) y `quarantine.csv` (`line,reason,raw`). No sobrescribe. Un hueco es un dato ausente, no un halt.

## Store histórico (`bar-store/1`)
Parquet normalizado, consultado con DuckDB (ADR-003). El raw no se duplica: siguen siendo las páginas JSON de Alpaca y el CSV canónico.

- `make store-bars CSV=data/canonical/<nombre>/<nombre>.csv [STORE=data/store]` (sin red): valida el CSV con el importador y guarda las velas válidas en `data/store/bars/feed=<FEED>/timeframe=<TF>/symbol=<SYM>/date=<día NY>/` con `bars.parquet` y `manifest.json` (archivo de origen y SHA-256, SHA-256 del Parquet, filas, retraso de disponibilidad, cobertura del día y filas en cuarentena de la importación).
- Precios `DECIMAL(20,8)`: un precio con más de 8 decimales se rechaza (DuckDB redondearía en silencio, así que se comprueba antes de escribir). Volumen `BIGINT`, instantes en UTC.
- Particiones inmutables: reingestar los mismos datos no cambia nada; datos distintos para una partición existente rechazan la ingesta completa antes de escribir.
- `load_bars(...)` lee en solo lectura, verifica el hash de cada partición, informa de los días de mercado sin partición y devuelve una huella del dataset (SHA-256 de las particiones usadas) para el `RunManifest` del backtest.
- 5m: `aggregate_to_five_minutes(bars_1m, data_end=...)` al leer; bloques alineados al reloj, disponibles al cerrar el bloque, sin emitir bloques posteriores a `data_end` ni rellenar minutos sin operaciones.

## Watchlist point-in-time (`watchlist/1`)
Registro del universo: qué símbolo-día se seleccionó, cuándo y por qué fuente (`docs/trading-rules.md`: registrar selección y timestamp). Vive en `data/watchlists/` (fuera de Git); su SHA-256 identificará el universo de cada run.

- CSV con cabecera exacta `trading_day,symbol,selected_at_utc,source,float_shares,float_as_of,float_source,note`. El float es opcional y va completo (acciones, fecha de referencia y fuente) o vacío; vacío significa desconocido y no se estima.
- Se rechaza el archivo entero, listando cada problema con su línea, si una selección es posterior al fin de la sesión extendida de su día (20:00 ET, retrospectiva), si el float tiene fecha posterior al día (lookahead), si el día no es de mercado, o por símbolos, fechas, fuentes, floats incompletos o duplicados inválidos.
- Elegibilidad: un símbolo solo es elegible en su día de Nueva York y desde su `selected_at`; una señal anterior a la selección no puede usarlo.
- `make check-watchlist FILE=data/watchlists/<archivo>.csv` (sin red): resumen y hash, o la lista de problemas (exit 1).
- No calcula filtros de estrategia (precio, gap, volumen relativo) ni gestiona renombres o splits.

## Backtest (`make backtest`)
```
make backtest RUN=<id> WATCHLIST=data/watchlists/<archivo>.csv STRATEGY=config/strategies/lower-high-short.yaml [STORE=data/store] [OUT=reports/backtests]
```
Funciona sin red y hace lo siguiente:
- carga la configuración del lab, la de la estrategia y la watchlist;
- lee las velas de 1 minuto SIP guardadas de cada símbolo y día de la watchlist; los días que faltan los informa y los salta;
- ejecuta el backtest con los límites de riesgo y los costes de `config/`;
- escribe el informe en `OUT/<RUN>/`.

El commit lo pone `make` (con `-dirty` si hay cambios sin commitear). La huella del dataset cubre las velas y la watchlist. Si el informe ya existe, no escribe nada (exit 1).

## Replay (`make replay`)
```
make replay WATCHLIST=data/watchlists/<archivo>.csv STRATEGY=config/strategies/lower-high-short.yaml [BOT=on|off]
```
Funciona sin red y en interactivo. Usa el mismo motor que `make backtest` y, entre un comando y otro, el tiempo no avanza.

| Comando | Qué hace |
|---|---|
| `n [k]` | Avanza k velas (1 si no se indica) |
| `until HH:MM` | Avanza hasta esa hora ET |
| `end` | Avanza hasta el final de los datos |
| `long QTY STOP [SYM]` / `short QTY STOP [SYM]` | Entrada manual: pasa por el riesgo, se llena en la vela siguiente y lleva las salidas de la configuración de la estrategia |
| `flat [SYM]` | Cancela las salidas y la entrada vivas y cierra a mercado |
| `status` | Muestra la vista actual |
| `save RUN` | Escribe el informe en `reports/replays/RUN/` |
| `quit` | Sale |

- Cada vista empieza con `SIMULACIÓN` y muestra la vela actual, el VWAP, las posiciones, las órdenes vivas, el P&L y lo ocurrido desde la vista anterior (decisiones de riesgo y fills).
- `BOT=off` desactiva el bot y deja solo las entradas manuales.

## Dashboard (`make ui`)
`make ui` arranca la aplicación web de solo lectura en http://localhost:8501 (se para con Ctrl+C). Lee `reports/backtests/`, `reports/replays/` y `data/store`, y tiene tres páginas:
- **Ejecuciones:** la lista de ejecuciones con sus métricas, si están certificadas y por qué no. Las incompletas aparecen con el motivo.
- **Ejecución:** las métricas y el gráfico de 1m o 5m de cada símbolo y día operado, con el VWAP, las entradas del bot y las manuales, los fills, los stops y los objetivos, más la equity, los trades y el manifiesto.
- **Comparar:** varias ejecuciones lado a lado, con los campos del manifiesto en que difieren.

- **Laboratorio** (ADR-012): eliges acción y día de los guardados (cada día muestra sus velas, por ejemplo 382/390), ajustas los parámetros de Lower High y pulsas **Ejecutar**. Ves el gráfico con la entrada, el stop, los objetivos y la salida, los trades y las métricas. Al volver a ejecutar, la comparación dice qué cambió. **Guardar** escribe el informe en `reports/lab/`. El universo elegido a mano no es point-in-time: la ejecución queda no certificada.

No envía órdenes ni descarga datos, y todas las páginas llevan el banner SIMULACIÓN. Para tener días nuevos: `make fetch-bars`, `make convert-bars` y `make store-bars`. Desde este change los informes incluyen `orders.csv`, con el momento en que terminó cada orden. Los informes antiguos se abren mostrando solo los fills.

## TradingView
Usar Pine Script y Strategy Tester para hipótesis técnicas, Bar Replay para revisar ejemplos. Registrar símbolo/fecha, feed, timeframe, sesión, settings, comisiones, indicadores y versión Pine. Comparar señales con Python con barras equivalentes; explicar diferencias de VWAP, timezone, volumen, fills. No depender de webhooks ni de exportación masiva. Verificar plan y capacidades reales si se plantea una integración.

## Alpaca
Primera fuente real de velas, solo descarga (ADR-010). Hechos comprobados el 2026-12-21 en la documentación oficial (`GET /v2/stocks/bars`, OpenAPI actualizada el 2026-12-14): plan Basic con histórico SIP desde 2016 salvo los últimos 15 minutos y 200 peticiones/min; `limit` máximo 10 000 por página (total, no por símbolo); paginación con `next_page_token`; velas con `t` (apertura, RFC-3339), `o/h/l/c` (número JSON), `v` (entero), `n`, `vw`; solo existen velas en minutos con operaciones.

- `make fetch-bars SYMBOLS=ABCD START=2026-03-06T09:00:00Z END=2026-03-07T01:00:00Z OUT=data/raw/alpaca/<nombre> [TIMEFRAME=1m]`: única orden con red y con claves (servicio `fetch`, `.env`). Envía siempre `feed=sip`, `adjustment=raw`, `asof=-` (sin remapeo de tickers, para que la descarga sea reproducible), `sort=asc`, `limit=10000`. Guarda cada página tal cual (`page-0001.json`...) y `manifest.json` (parámetros, SHA-256 por página, estado `complete`/`incomplete`). 401/403/400 paran; 429 espera a `X-RateLimit-Reset` (máx. 5); 5xx y errores de red reintentan 3 veces.
- `make convert-bars RAW=data/raw/alpaca/<nombre> OUT=data/canonical/<nombre>`: sin red. Verifica manifiesto y hashes, convierte a `bar-csv/1` con `feed=SIP` y precios decimales exactos, y valida con el importador (`report.json`, `quarantine.csv`).
- Una cuenta Paper permite experimentar pero no representa locates reales ni todos los costes, liquidez o latencia; no usar el P&L paper como único argumento. Los datos descargados son para investigación personal y no se redistribuyen (`data/` está fuera de Git).

## Fills históricos
Atención a causalidad: señal a cierre → elegible próxima observación; nunca asumir fill al mismo cierre sin datos y modelo explícito. Para órdenes limit, tocar precio no garantiza fill; modelar probabilidad/volumen y límites de participación. Si barra toca TP y SL sin orden intrabar conocida, política conservadora (stop primero) o marcar ambigüedad y repetir con ticks/quotes. No usar volumen futuro para decisiones. Gap más allá de stop: ejecutar siguiente precio observable y modelar peor caso plausible, no precio del stop. Si no existen quotes, usar spread hipotético declarado; sin barras durante halt no crear fills. Barras 1m son insuficientes para certificar scalping de segundos.

## Costes
Comisión por lado, ECN/tasas, spread, slippage y locate/borrow son entradas configurables. Coste desconocido no equivale a cero: escenario exploratorio explícitamente marcado, resultados de sensibilidad base/conservador/estrés. Tratar locates como disponibilidad y coste por ticker/día/cantidad, no solo tasa constante; cargos de locates pueden ocurrir sin fill. No inventar tarifas Zimtra/Sage. Registrar costes por ejecución y por sesión sin duplicar spread/slippage en fill y coste explícito.

## Premarket (ADR-014, change `premarket-session`)
Solo para estrategias con `premarket: true` y solo en backtest y Laboratorio. Las hipótesis están en el bloque `premarket` de `config/backtest.yaml`; si alguna es `null`, la ejecución se bloquea.
- **Velas:** de 04:00 a 09:30 ET. El día empieza a las 04:00, y el VWAP y los límites diarios cuentan las dos sesiones. After-hours, nunca.
- **Órdenes:** a mercado se convierte en limitada al cierre de la vela ± `marketable_limit_offset_bps` (por defecto 50, redondeado al tick válido). Una entrada que no se llena en la vela siguiente se cancela; si se llenó en parte, la parte llena se queda.
- **Stop mental:** no hay orden stop. Si una vela toca el stop, desde la siguiente trabaja una limitada de cierre, que se reajusta cada vela al último cierre hasta salir. La pérdida puede pasar de 1R. En la primera vela regular se pone el STOP nativo; si el stop ya había saltado, se cierra a mercado.
- **Costes:** spread 80 bps y slippage 20 bps (el doble que en regular), con participación máxima del 5 % del volumen de la vela.
- **Trazabilidad:** el manifiesto añade `premarket execution is a hypothesis`, y `metrics.json` separa por sesión (`by_session`).

## DAS SIM (futuro)
Solicitar autorización de API, confirmar compatibilidad simultánea manual/API, permisos, stops PM, locates, SSR, recover/reconcile, límites, rutas y cuotas. No prometer equivalencia con Alpaca. No implementar live ni utilizar credenciales reales; crear ADR separado para cualquier ampliación.
