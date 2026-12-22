# Reglas operativas e hipótesis iniciales

Valores propuestos (config/risk.yaml): USD 3.000 de capital simulado, USD 15 riesgo teórico por trade, USD 35 pérdida diaria, 2 posiciones simultáneas, precio máximo USD 8; no after-hours; no promediar en contra. Máximo por posición: 25 % del capital (`max_position_equity_fraction`, decisión del usuario 2026-12-21). No constituyen garantía de pérdidas ni rentabilidad. Los valores no se optimizan sobre el test final.

## Costes de prueba (hipótesis, aprobados por el usuario el 2026-12-22)
Comisión 0,005 $/acción con mínimo de 1,00 $ por orden; tasas regulatorias 0,0003 $/acción vendida; spread estimado 40 pb (se paga la mitad en cada cruce) y slippage adicional de 10 pb; locate en shorts del 1 % del precio de entrada. Se asume que siempre hay locate disponible, así que los resultados con shorts son exploratorios, no certificables. Todo esto se sustituye por las tarifas y los datos de locate del broker que se elija (ADR-011).

## Invariantes de riesgo
- Sizing: floor((presupuesto restante - estimación conservadora de comisiones/costes) / distancia entrada-stop ajustada por slippage). Rechazar si faltan stop, datos, coste o si distancia no positiva. Reservar riesgo de órdenes pendientes; considerar exposición de toda la posición, costes y fills parciales.
- LONG stop por debajo; SHORT por encima. No aumentar el riesgo moviendo el stop lejos. Si se añade a favor, solo con regla explícita, total de riesgo dentro del presupuesto y capacidad disponible; en MVP sin adiciones (simplificación deliberada).
- Pérdida diaria usa P&L realizado + no realizado marcado conservadoramente menos costes devengados + reservas prudentes de riesgo; fórmula exacta aprobada por el usuario el 2026-12-21 (D4 de `risk-sizing-policy`, sin doble contabilidad): la **pérdida del día** = −P&L realizado neto + pérdidas no realizadas al precio conservador con costes de salida estimados; solo esta cifra bloquea el día al llegar al límite. La **pérdida comprometida** = −P&L realizado neto + peor caso de cada posición (stop, o precio actual si ya lo atravesó) con costes de salida + riesgo reservado de las órdenes pendientes; limita el margen para nuevas entradas. Un stop movido a breakeven o mejor no compromete pérdida. Bloqueo persistente hasta siguiente sesión US, no reset por reinicio ni por recuperación posterior. Cierre/órdenes protectoras deben seguir disponibles cuando sean seguras y soportadas.
- Dos posiciones máximo incluyendo símbolos con órdenes de entrada pendientes. No permitir leverage implícito; política inicial exposición bruta <= equity simulado, sin asumir buying power.
- Ventanas objetivo 04:00–09:30 ET premarket y 09:30–16:00 ET regular, sujetas a calendario, capacidad de datos/broker y órdenes; Por defecto solo regular. Desde ADR-014 el premarket es opt-in por estrategia (`premarket: true`) solo en backtest y Laboratorio, con ejecución conservadora: limitadas ejecutables, stop mental y costes propios. Antes de usarlo en Paper o real hay que verificar TIF y stops con el broker. After-hours fuera (regla R9 del usuario). Cierre de sesión anticipado configurable, no overnight intencional; halt puede impedir cierre.
- Sin short si locate/borrow/SSR desconocido o no modelado; para backtest exploratorio puede utilizarse escenario hipotético explícito sin certificar ejecutabilidad.
- Datos stale, spread extremo, halt conocido, orden UNKNOWN, desconexión o pérdida de reconciliación: bloquear nuevas exposiciones, preservar gestión protectora viable y alertar.
- Stop es orden/intención cuya ejecución no se garantiza. No usar mercado ilíquido, fuera de horario o halt como si una orden pudiera ejecutarse al precio del stop.

## Risk Manager Hybrid (P0)
Armar plan por símbolo: stop absoluto, objetivos en R, cantidad máxima, salida temporal y condiciones de ownership. Tras fill parcial recalcular cantidades y riesgo; ajustar órdenes de salida sin exceder posición restante; si broker no soporta OCO/stop, bloquear o usar mecanismo simulado explícito. Ejemplo investigativo: parcial 50% a 1R y restante a 2R; breakeven opcional solo tras fill del parcial, definido neto de coste o precio de entrada según versión. No asumir simultaneidad de fills. Permitir handoff al humano tras cancelar/reconciliar las órdenes que deja el bot.

## Lower High SHORT v0.1.0 (reglas aprobadas por el usuario el 2026-12-22)
Velas de 1 minuto, solo sesión regular, solo velas ya cerradas. Estado: DRAFT (hipótesis no validada).
- **Swing high:** máximo estrictamente superior al de las 2 velas anteriores y las 2 posteriores. Se confirma al cerrar la 2.ª vela posterior; un empate no cuenta.
- **Setup:** el último swing confirmado (H2) es más bajo que el anterior (H1). El soporte es el mínimo de las velas entre ambos.
- **Entrada:** la primera vela posterior a la confirmación de H2 que cierra bajo el soporte genera un SELL a mercado, que se llena en la apertura de la vela siguiente.
- **Anulación:** si antes de esa vela el precio llega a H2 + 0,01, el setup se descarta.
- **Filtros en la vela de entrada:**
  - precio entre 0,50 y 8 $;
  - por debajo del VWAP de la sesión;
  - entre las 09:35 y las 15:30 ET;
  - el símbolo está en la watchlist y ya estaba seleccionado a esa hora;
  - un solo trade por símbolo y día.
- **Gap ≥ 20 % y float ≤ 20M:** los aplica la selección de la watchlist; la estrategia no los calcula.
- **Salida:**
  - stop en H2 + 0,01;
  - 50 % a 1R y 50 % a 2R;
  - breakeven tras el primer objetivo;
  - salida forzosa a las 15:45 ET.

  El riesgo decide la cantidad.
- **Parámetros:** `config/strategies/lower-high-short.yaml`, validado y versionado.

## Catálogo de hipótesis
| Estrategia | Prioridad | Hipótesis | Invalidación inicial |
|---|---|---|---|
| Risk Manager híbrido | P0 | Gestionar salida de entrada manual | stop, pérdida de ownership, cierre |
| Lower High SHORT | P1 | máximo decreciente confirmado + ruptura de soporte | nuevo máximo/stop |
| First Pullback LONG | P1 | impulso y primer retroceso controlado + recuperación | pérdida del mínimo del retroceso |
| Short Into Resistance | P2 | rechazo de nivel histórico validado | aceptación por encima |
| VWAP Reclaim LONG | P2 | recuperación de VWAP con confirmación | pérdida del nivel |
| Gap & Extension SHORT | P3 | extensión y debilidad confirmada | continuación/stop |
| Gap & Go LONG | P3 | gap con continuación confirmada | fallo del breakout |
| Halt Continuation LONG | P4 | continuación posterior a reapertura | estructura inválida; suspendido hasta datos adecuados |

Lower High: investigar precios USD 0,50–8, gap >=20%, float <=20M (solo si point-in-time), tendencia bajo VWAP opcional; definir swing con barras de confirmación, precio de activación y soporte sin anticipación. First Pullback: definir impulso previo, profundidad y número de velas de retroceso, trigger, stop y ventanas. Todos necesitan versión, contrato de reglas, fixtures, costes, test contrafactual, condiciones no-trade y salida. No son estrategias operables todavía. El scanner manual es una fuente de universo; registrar selección y timestamp para evitar sesgo.
