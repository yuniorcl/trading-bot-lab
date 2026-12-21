# Datos y modelo de ejecución

## Dataset y proveedor
CSV inicial: symbol, timestamp (UTC ISO8601), open, high, low, close, volume; documentar si timestamp significa apertura/cierre, intervalo, feed, ajuste y zona del origen. Opcionales bid/ask, trade_count, available_at, halt status. Validar OHLC, volumen no negativo, duplicados, orden, zona horaria, huecos, calendario y precios positivos; cuarentena y reporte en vez de rellenar huecos silenciosamente. Mantener raw y normalized separados y hash de archivos. 5m agregado con alineación ET/cierre; solo utilizar velas completas. Nunca confundir ausencia de operaciones con halt.

Dataset de universo: tickers y fecha seleccionados, corporate actions (splits/reverse splits, cambios de símbolo, delistings), float y catalyst point-in-time cuando exista. Guardar precios sin ajustar para ejecución; comparativas ajustadas documentadas con ratios y fechas efectivas. Evitar supervivencia y seleccionar ganadores conocidos. Documentar cobertura y licencia; no extraer datos de TradingView por métodos no autorizados.

## TradingView
Usar Pine Script y Strategy Tester para hipótesis técnicas, Bar Replay para revisar ejemplos. Registrar símbolo/fecha, feed, timeframe, sesión, settings, comisiones, indicadores y versión Pine. Comparar señales con Python con barras equivalentes; explicar diferencias de VWAP, timezone, volumen, fills. No depender de webhooks ni de exportación masiva. Verificar plan y capacidades reales si se plantea una integración.

## Alpaca
Empezar con CSV y datos históricos autorizados; validar cuenta, feed IEX/SIP, derechos, histórico premarket y límites antes de activar. Una cuenta Paper permite experimentar pero no representa locates reales ni todos los costes, liquidez o latencia; no usar el P&L paper como único argumento. Documentar capacidades de SHORT, TIF, stops, extended hours, datos y APIs. Sin feed suficientemente completo, limitar el alcance.

## Fills históricos
Atención a causalidad: señal a cierre → elegible próxima observación; nunca asumir fill al mismo cierre sin datos y modelo explícito. Para órdenes limit, tocar precio no garantiza fill; modelar probabilidad/volumen y límites de participación. Si barra toca TP y SL sin orden intrabar conocida, política conservadora (stop primero) o marcar ambigüedad y repetir con ticks/quotes. No usar volumen futuro para decisiones. Gap más allá de stop: ejecutar siguiente precio observable y modelar peor caso plausible, no precio del stop. Si no existen quotes, usar spread hipotético declarado; sin barras durante halt no crear fills. Barras 1m son insuficientes para certificar scalping de segundos.

## Costes
Comisión por lado, ECN/tasas, spread, slippage y locate/borrow son entradas configurables. Coste desconocido no equivale a cero: escenario exploratorio explícitamente marcado, resultados de sensibilidad base/conservador/estrés. Tratar locates como disponibilidad y coste por ticker/día/cantidad, no solo tasa constante; cargos de locates pueden ocurrir sin fill. No inventar tarifas Zimtra/Sage. Registrar costes por ejecución y por sesión sin duplicar spread/slippage en fill y coste explícito.

## DAS SIM (futuro)
Solicitar autorización de API, confirmar compatibilidad simultánea manual/API, permisos, stops PM, locates, SSR, recover/reconcile, límites, rutas y cuotas. No prometer equivalencia con Alpaca. No implementar live ni utilizar credenciales reales; crear ADR separado para cualquier ampliación.
