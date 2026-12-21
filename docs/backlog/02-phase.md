# Fase 02 — Dominio puro

**Objetivo:** Núcleo determinista y sin IO: modelos, reloj virtual, estrategia, riesgo y ledger en memoria.

**Estado:** IN_PROGRESS (aprobada por el usuario el 2026-12-21). El detalle (requisitos, diseño y tareas) vive en cada change de `openspec/changes/`.

## Changes OpenSpec previstos
| Change | Alcance | Estado |
|---|---|---|
| `domain-core-models` | Signal, OrderIntent, RiskDecision, Order, Fill; reloj virtual y cola de eventos ordenada (Position pasa al ledger) | ARCHIVED |
| `risk-sizing-policy` | Sizing LONG/SHORT con costes, reservas, máx. 2 símbolos y 25 % por posición, pérdida diaria latched, sin promediar (fórmula D4 aprobada por el usuario) | ARCHIVED |
| `simulated-execution-ledger` | Ledger en memoria: posiciones FIFO, fills parciales, cancelación, cruce de cero y reversión rechazados, reservas y snapshot para el riesgo | ARCHIVED |
| `hybrid-risk-manager-rule` | Gestor de salidas como regla pura: stop, objetivos en R como OCO simulado, salida por tiempo, suspensión y handoff, sin superar nunca la posición | IMPLEMENTED (pendiente verify/archive) |

Los nombres son orientativos; se confirman al crear cada change con `/opsx:new`.

## Trazabilidad con el backlog original (v0.1)
- T2.1 Modelos, reloj virtual y dispatcher.
- T2.2 Risk Manager y reservas.
- T2.3 (parcial) Order/Position en memoria; UNKNOWN, fill tardío y duplicados pasan a fase 5.
- T2.4 → fase 5 (persistencia, idempotencia, E-stop, recovery).
- T2.5 Risk Manager híbrido como regla pura.

## Cierre de fase
- [ ] Changes de la fase aprobados, implementados, verificados (`/opsx:verify`) y archivados.
- [ ] Informes de calidad con evidencia real en cada change; ruff, mypy y pytest en verde.
- [ ] Sin secretos, red no autorizada, adaptador live ni cambios fuera de alcance.
- [ ] `docs/status.md` y ADR actualizados; el usuario aprueba el cierre o pide correcciones.
- [ ] No iniciar la fase siguiente sin nuevo permiso.

Si un criterio no se cumple, registrar FAIL o BLOCKED con causa, alternativa y evidencia; nunca PASS por suposición.
