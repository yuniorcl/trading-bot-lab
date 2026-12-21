# Fase 04 — Market Replay y UI de lectura

**Objetivo:** Reproducir historia vela a vela y una primera UI Streamlit de solo lectura.

**Estado:** IN_PROGRESS (aprobada por el usuario el 2026-12-22). El detalle (requisitos, diseño y tareas) vive en cada change de `openspec/changes/`.

## Changes OpenSpec previstos
| Change | Alcance | Estado |
|---|---|---|
| `market-replay` | Reloj controlable (pausa/avance/hasta instante), misma secuencia que el backtest, entradas manuales simuladas locales | IMPLEMENTED (pendiente verify/archive) |
| `dashboard-readonly` | Streamlit con etiqueta SIMULACIÓN: runs, supuestos, comparación, gráfico 1m/5m con señal/orden/fill | PROPOSED |

Los nombres son orientativos; se confirman al crear cada change con `/opsx:new`.

## Trazabilidad con el backlog original (v0.1)
- T4.1 Reloj y replay.
- T4.2 Chart con anotaciones.
- T4.3 Entrada/salida manual local y escenarios de fallo.
- T3.5 Pantalla de backtest y comparación.
- T0.4 (parcial) UI mínima con etiqueta SIMULACIÓN.

## Cierre de fase
- [ ] Changes de la fase aprobados, implementados, verificados (`/opsx:verify`) y archivados.
- [ ] Informes de calidad con evidencia real en cada change; ruff, mypy y pytest en verde.
- [ ] Sin secretos, red no autorizada, adaptador live ni cambios fuera de alcance.
- [ ] `docs/status.md` y ADR actualizados; el usuario aprueba el cierre o pide correcciones.
- [ ] No iniciar la fase siguiente sin nuevo permiso.

Si un criterio no se cumple, registrar FAIL o BLOCKED con causa, alternativa y evidencia; nunca PASS por suposición.
