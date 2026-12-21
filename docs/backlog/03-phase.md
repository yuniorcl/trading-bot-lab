# Fase 03 — Backtesting

**Objetivo:** Corte útil desde CSV hasta reporte reproducible con costes.

**Estado:** IN_PROGRESS (aprobada por el usuario el 2026-12-22). El detalle (requisitos, diseño y tareas) vive en cada change de `openspec/changes/`.

## Changes OpenSpec previstos
| Change | Alcance | Estado |
|---|---|---|
| `cost-model` | Costes aprobados como hipótesis, locate del 1 % y shorts desbloqueados en modo exploratorio; coste desconocido sigue bloqueando | ARCHIVED |
| `fill-model` | Cuándo y a qué precio se llena una orden sobre velas cerradas; intrabar conservador; participación máxima del 10 % | ARCHIVED |
| `backtest-runner` | Simulación histórica con el mismo dominio; sin ejecución anticipada; gaps/halts sin fills ficticios; stop adjunto y salidas híbridas | ARCHIVED |
| `backtest-metrics-report` | Métricas net/gross, PF, drawdown, expectancy, MAE/MFE; RunManifest; CSV/JSON/MD | ARCHIVED |
| `first-strategy-hypothesis` | Lower High SHORT v0.1.0 con especificación inequívoca y versión; `make backtest` | IMPLEMENTED (pendiente verify/archive) |

Los nombres son orientativos; se confirman al crear cada change con `/opsx:new`.

## Trazabilidad con el backlog original (v0.1)
- T3.1 Fill/cost model.
- T3.2 Simulación histórica.
- T3.3 Primera hipótesis.
- T3.4 Métricas y reportes.
- T3.5 Pantalla de backtest → fase 4.

## Cierre de fase
- [ ] Changes de la fase aprobados, implementados, verificados (`/opsx:verify`) y archivados.
- [ ] Informes de calidad con evidencia real en cada change; ruff, mypy y pytest en verde.
- [ ] Sin secretos, red no autorizada, adaptador live ni cambios fuera de alcance.
- [ ] `docs/status.md` y ADR actualizados; el usuario aprueba el cierre o pide correcciones.
- [ ] No iniciar la fase siguiente sin nuevo permiso.

Si un criterio no se cumple, registrar FAIL o BLOCKED con causa, alternativa y evidencia; nunca PASS por suposición.
