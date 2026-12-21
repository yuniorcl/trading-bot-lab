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

## DAS SIM (futuro)
Solicitar autorización de API, confirmar compatibilidad simultánea manual/API, permisos, stops PM, locates, SSR, recover/reconcile, límites, rutas y cuotas. No prometer equivalencia con Alpaca. No implementar live ni utilizar credenciales reales; crear ADR separado para cualquier ampliación.
