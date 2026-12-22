# Arquitectura objetivo

## Diseño
Monolito modular local; proceso worker del motor independiente de Streamlit. Una cola interna serializa eventos por sesión, con un único escritor de estado. Sin servidores adicionales inicialmente; la UI consulta snapshots y emite comandos por una interfaz controlada (decidir mecanismo en fase 5 con ADR, por ejemplo una bandeja SQLite transaccional, con un solo escritor del estado de trading). Ningún rerun de Streamlit debe iniciar otro worker.

```mermaid
flowchart TD
 UI[Streamlit] --> CMD[Control y snapshots]
 CMD --> ENGINE[Trading Engine / worker]
 MD[CSV / Parquet / Alpaca feed] --> ENGINE
 ENGINE --> STR[Strategy]
 STR --> RISK[Risk Manager]
 RISK --> OMS[Order Manager]
 OMS --> BR[Broker port]
 BR --> SIM[Historical Sim / Alpaca Paper]
 BR -. futura aprobación .-> DAS[DAS SIM]
 SIM -->|fills y updates| ENGINE
 ENGINE --> STORE[SQLite / audit]
 MD --> HIST[Parquet / DuckDB]
 STORE --> UI
```

## Estructura objetivo (no generar stubs vacíos sin necesidad)
```text
src/trading_bot_lab/
  domain/             modelos sin IO
  engine/             loop, clock, command dispatcher
  strategies/         reglas puras/versionadas
  risk/               gates, presupuesto y sizing
  brokers/            port + simulated + alpaca_paper
  market_data/        port + csv + alpaca
  backtesting/        simulación, fills y reports
  replay/             reloj y sesión controlable
  analytics/          métricas y exportaciones
  persistence/        SQLite, Parquet, DuckDB
dashboard/            Streamlit, componentes y vistas
tests/                unit, integration, regression, fixtures
data/                 local, ignorado por Git; fixtures pequeñas en tests
reports/              local, ignorado por Git
scripts/              utilidades de bootstrap y ejecución
```

## Contratos conceptuales (Python; implementar solo al necesitar)
| Puerto / modelo | Semántica |
|---|---|
| Clock.now(), advance() | Reloj UTC; virtual solo en simulación |
| MarketDataPort | Histórico con timestamp/fecha de disponibilidad; stream de eventos normalizados |
| Strategy.evaluate(context) | Devuelve Signal/OrderIntent o no-op; sin IO, sin side effects |
| RiskPolicy.evaluate(intent, snapshot) | Decision ALLOW/REJECT con razones y cantidad autorizada; reserva atómica |
| BrokerPort | submit, cancel, replace, query_orders, query_positions, subscribe_updates; capacidades declaradas |
| ExecutionStore | eventos, comandos idempotentes, reconciliación, reportes |
| AccountSnapshot | posiciones, órdenes y reservas, P&L realizado/no realizado, equity, costes, timestamp |
| TradeOwnership | session_id, symbol, mode, strategy_id/version, owner, state |
| RunManifest | dataset hash, config hash, commit, seed, modelo fill/cost, calendario, versión |

## Entidades y eventos mínimos
MarketBar(symbol, open_at, close_at, available_at, OHLCV, feed); Quote(bid, ask, timestamp); Signal(strategy, symbol, side, evidence, decision_at); OrderIntent(client_id, purpose, side, quantity, order_type, limit/stop, TIF, strategy_version); RiskDecision; OrderUpdate(broker_order_id, status, sequence); Fill(fill_id, order_id, qty, price, commission, timestamp); Position; SessionState. Precios Decimal; cantidades unidades enteras para MVP, UTC aware. Guardar timestamps de mercado, recepción y decisión por separado.

## Implementado (fase 2)
- `domain/trading.py`: `Signal`, `OrderIntent` y `RiskDecision`. Son válidos por construcción. La dirección sale del lado (BUY o SELL) y del propósito (OPEN o CLOSE). Toda entrada lleva su stop de protección. Cada intent lleva su origen: estrategia y versión, con el `signal_id` en las entradas, o manual (trazabilidad NFR03). Los precios límite y stop deben ser múltiplos de $0.01 desde $1 y de $0.0001 por debajo.
- `domain/orders.py`: `Order` y `Fill`. Una orden solo nace de un ALLOW. Los estados cambian según una tabla explícita, y solo un fill rellena. Por ahora se rechazan un fill que llega tras CANCELLED y un `fill_id` repetido; ambos se resuelven en la fase 5.
- `engine/clock.py` y `engine/events.py`: un reloj virtual que solo avanza y una cola que entrega los eventos por hora y, si coinciden, en el orden en que se programaron.
- `risk/`: `RiskPolicy.evaluate` decide sobre una intención a partir de entradas explícitas: `RiskSnapshot`, `CostEstimate` (o `None` si los costes se desconocen), precio de referencia y disponibilidad de cortos. Devuelve la decisión, el riesgo reservado y el desglose del cálculo. La pérdida diaria y la comprometida están en `risk/daily_loss.py`.
- `domain/position.py` y `ledger/ledger.py`: posiciones por lotes FIFO, con P&L exacto y sin reversiones. `ExecutionLedger` es el único que escribe el estado en memoria. Registra cada orden con su evaluación de riesgo, sus estados y sus fills, y lleva reservas que se reducen con los fills parciales. Cada operación es atómica. Su `snapshot()` alimenta a `RiskPolicy`, y el equity no incluye las ganancias no realizadas.
- `hybrid/plan.py` y `hybrid/rule.py`: gestor de salidas, una regla pura que sirve para estrategias automáticas y para entradas manuales. Un `ExitPlan` lleva stop absoluto, objetivos en R, salida por tiempo y breakeven opcional. En cada paso, `step()` devuelve las órdenes de salida que deberían estar activas (estado deseado). Los objetivos se disparan como un OCO simulado, con protección si el precio cruza el stop. El stop más todas las salidas nunca superan la posición. Si la posición cambia fuera del plan, el gestor se suspende y deja solo el stop limitado; también hay handoff. Convertir esas órdenes en `OrderIntent` es trabajo del runner de la fase 3.
### Implementado (fase 3)
- `risk/costs.py`: `cost_estimate()` convierte los costes de `backtest.yaml` (hipótesis aprobadas) en el estimado de riesgo. El spread va dentro del slippage y el locate es un porcentaje del precio. `short_availability()` solo da locate disponible bajo una suposición exploratoria explícita.
- `backtest/fill_model.py`: `fill_orders()` llena las órdenes abiertas con cada vela cerrada.
  - Las limitadas solo se llenan si el precio las atraviesa (tocarlas no basta).
  - Los stops se llenan con coste adverso, y si hay hueco, al precio de apertura.
  - Stops y órdenes a mercado van antes que las limitadas, y todas comparten un tope de volumen por vela.
  - Con volumen 0 no hay fill.
  - Los costes explícitos (comisión, tasas, locate) van en `Fill.commission`.
  - Nunca se usan velas anteriores al envío de la orden.
- `backtest/strategy.py`: el contrato `Strategy`. La estrategia recibe la vela cerrada y solo el historial ya conocido de ese símbolo, y devuelve `EntryProposal`. Los ids y las horas los pone el runner.
- `backtest/runner.py`: `run_backtest()` recorre las velas de la sesión regular, y también las de premarket si la estrategia lo pide (ADR-014), en orden `(available_at, símbolo)`. En premarket, `backtest/premarket.py` traduce las órdenes a mercado en limitadas ejecutables, el stop es mental y los costes y el volumen son los de premarket. En cada vela, siempre en este orden:
  1. reloj y sesión (al cambiar de día caducan las órdenes DAY);
  2. fills, con el stop adjunto evaluado en la misma vela de la entrada;
  3. valoración al extremo adverso y bloqueo diario;
  4. salidas: el gestor híbrido se valora al cierre y se reconcilia con las órdenes vivas;
  5. entradas: estrategia y luego riesgo.

  Devuelve órdenes, fills, decisiones de riesgo, curva de equity y estado final. Es determinista.
- `backtest/trades.py`: reconstruye los trades a partir de los fills. Un trade va de plano a plano por símbolo y guarda P&L bruto, comisiones, neto, R y MAE/MFE (aproximados con las velas). Las posiciones abiertas al final se listan aparte.
- `backtest/metrics.py`: las métricas de `docs/validation.md` (win rate, profit factor, expectancy en USD y en R, drawdown, entradas, desglose). Un ratio sin denominador queda indefinido (`None`).
- `backtest/manifest.py`: el `RunManifest` (huella del dataset, hash de la configuración, commit, semilla, modelos) e indica si la ejecución está certificada y por qué no.
- `strategies/lower_high_short.py` y `strategies/config.py`: Lower High SHORT v0.1.0 con sus parámetros validados en YAML.
- `backtest/cli.py`: `make backtest` une configuración, watchlist, store, runner, métricas e informe.
- `backtest/session.py`: `BacktestSession` es el bucle por vela del backtest, que se puede avanzar de vela en vela. Además admite entradas manuales (`submit_manual`), cierre a mercado (`flatten`) y estrategia opcional. `backtest/runner.py` es solo un bucle sobre la sesión.
- `replay/`: el replay vela a vela (`Replay`, con una vista que nunca muestra el futuro) y su CLI interactiva (`ReplayShell`, `make replay`). Usa la misma sesión que el backtest.
- `dashboard/`: la aplicación web de solo lectura (`make ui`, http://localhost:8501).
  - `runs.py` lee las carpetas de informes y marca como INCOMPLETA la que no se puede leer.
  - `charts.py` construye los gráficos con Plotly: velas, VWAP, entradas por origen, fills, stops y objetivos, y la equity.
  - `app.py` es la capa de Streamlit, sin lógica.
  - `lab.py` es el laboratorio (ADR-012): ejecuta Lower High SHORT sobre un símbolo-día del store con parámetros ajustados, en el propio proceso y con las mismas funciones que `make backtest`. Solo escribe al pulsar Guardar, en `reports/lab/`.
- `backtest/report.py`: escribe `manifest.json`, `metrics.json`, `trades.csv`, `fills.csv`, `equity.csv` y `summary.md`. Los ficheros son idénticos byte a byte para las mismas entradas y nunca se sobrescriben.

- El detalle está en los specs `trading-intents`, `order-lifecycle`, `virtual-clock`, `risk-sizing`, `daily-loss-guard`, `position-accounting`, `execution-ledger` `hybrid-exit-rule`, `cost-model`, `fill-model`, `backtest-runner`, `backtest-metrics-report`, `first-strategy-hypothesis`, `market-replay` y `dashboard-readonly`. `Position` y la contabilidad de fills llegan con `simulated-execution-ledger`.

## Ciclo de órdenes y posiciones
Intent → RESERVED/REJECTED → SUBMIT_PENDING → ACK/UNKNOWN → PARTIALLY_FILLED → FILLED/CANCELLED/REJECTED/EXPIRED. Cancel/replace pueden competir con fills; aceptar fills tardíos y recalcular posición. UNKNOWN no equivale a cancelada ni permite reintento ciego. Identificador cliente persistido antes de enviar; deduplicar eventos por ID de broker, recuperar tras reinicio con snapshot y comparar reservas. Estado de posición solo se actualiza con fills confirmados o reconciliación auditada. Preparar manejo de parciales, cancelaciones y cruces de cero; rechazar reversión accidental.

## Modos y propiedad
Manual: usuario emite entrada/salida; motor audita y valida comandos propios. Híbrido: el usuario arma explícitamente símbolo/posición y parámetros antes de entrada o adopta posición existente con confirmación; al fill, bot administra salida. Sistemático: estrategia genera intención y gestión. Un propietario activo por símbolo/cuenta en MVP; no adoptar otra posición automáticamente, no permitir cambio con órdenes pendientes sin handoff reconciliado. Bot no puede impedir acciones externas al broker; detectarlas y suspender su gestión si divergen.

## Ejecución y recuperación
Heartbeat, stale data, state UNKNOWN, lock de sesión y emergencia impiden nuevas entradas. Reconciliar órdenes abiertas, fills, posición y reservas antes de rearmar. No confundir cancelación ni stop del proceso con liquidación. Si falta capacidad del broker o mercado, informar y bloquear la acción en lugar de simular éxito.

## Entorno y persistencia
Separar archivos SQLite por entorno/run; IDs y manifiestos inmutables, migraciones versionadas. Parquet por fuente/símbolo/fecha con raw inmutable y dataset normalizado; DuckDB consultas de solo lectura al histórico. Reportes reproducibles. Para futuro Trading Assistant, exportar CSV/JSON y versionar contrato API solo cuando se apruebe.
