# Fase 03 — Backtesting

**Objetivo:** Corte útil desde CSV hasta reporte reproducible con costes.

**Estado:** PASS (cerrada con aprobación del usuario el 2026-12-22). El detalle (requisitos, diseño y tareas) vive en cada change de `openspec/changes/`.

## Changes OpenSpec previstos
| Change | Alcance | Estado |
|---|---|---|
| `cost-model` | Costes aprobados como hipótesis, locate del 1 % y shorts desbloqueados en modo exploratorio; coste desconocido sigue bloqueando | ARCHIVED |
| `fill-model` | Cuándo y a qué precio se llena una orden sobre velas cerradas; intrabar conservador; participación máxima del 10 % | ARCHIVED |
| `backtest-runner` | Simulación histórica con el mismo dominio; sin ejecución anticipada; gaps/halts sin fills ficticios; stop adjunto y salidas híbridas | ARCHIVED |
| `backtest-metrics-report` | Métricas net/gross, PF, drawdown, expectancy, MAE/MFE; RunManifest; CSV/JSON/MD | ARCHIVED |
| `first-strategy-hypothesis` | Lower High SHORT v0.1.0 con especificación inequívoca y versión; `make backtest` | ARCHIVED |

Los nombres son orientativos; se confirman al crear cada change con `/opsx:new`.

## Trazabilidad con el backlog original (v0.1)
- T3.1 Fill/cost model.
- T3.2 Simulación histórica.
- T3.3 Primera hipótesis.
- T3.4 Métricas y reportes.
- T3.5 Pantalla de backtest → fase 4.

## Cierre de fase
- [x] Changes de la fase aprobados, implementados, verificados (`/opsx:verify`) y archivados: los 5.
- [x] Informes de calidad con evidencia real en cada change. En `main`: ruff OK, mypy strict OK (117 archivos), pytest 831 passed, `openspec validate --specs --strict` 25/25.
- [x] Sin secretos (comprobado antes de cada commit), sin red en esta fase (la primera ejecución usó velas ya guardadas), sin adaptador live y sin cambios fuera de alcance.
- [x] `docs/status.md` actualizado; sin ADR nuevos en la fase. El usuario aprueba el cierre el 2026-12-22.
- [x] No se inicia la fase 4 sin nuevo permiso.

**Qué entrega:** un backtest completo y reproducible. Va desde las velas guardadas y una watchlist point-in-time hasta el informe con costes, y lo lanza un solo comando (`make backtest`).

**Sin resultado de estrategia todavía:** la primera ejecución (CSBR 2026-12-18) solo tenía 13 de 390 velas regulares, así que dio 0 trades. Hacen falta días completos de small caps activas seleccionadas en el momento. El primer paso de lo siguiente es descargarlos con `make fetch-bars`, con permiso para la llamada de red.

**Pendientes que se heredan (no hechos en la fase 3):**
- ADR de walk-forward y de un universo exploratorio líquido (SPY/AAPL): fase 8 o antes, si se aprueba.
- Ajuste por eventos corporativos (FR02): las velas se descargan sin ajustar (`adjustment=raw`). Sigue pendiente.
- `max_drawdown_budget` y bloqueos por horario de sesión en el riesgo: el drawdown ya se mide en el informe, pero no limita.
- Comisiones de cada fill en un solo total, sin desglosar el locate.
- Todo el estado vive en memoria; la persistencia llega en la fase 5.
- Costes y locates son hipótesis: ninguna ejecución está certificada.

Si un criterio no se cumple, registrar FAIL o BLOCKED con causa, alternativa y evidencia; nunca PASS por suposición.
