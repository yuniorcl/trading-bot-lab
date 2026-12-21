# Fase 06 — Alpaca Paper

**Objetivo:** Primer acceso externo de ejecución, exclusivamente paper.

**Estado:** PENDING_APPROVAL. El detalle (requisitos, diseño y tareas) vive en cada change de `openspec/changes/`.

## Changes OpenSpec previstos
| Change | Alcance | Estado |
|---|---|---|
| `alpaca-paper-adapter` | Adaptador con host fijo, cuenta esperada comprobada, live rechazado y sin fallback | PROPOSED |
| `paper-streams-reconciliation` | Streams, órdenes, reconciliación y retry seguro | PROPOSED |
| `paper-status-dashboard` | Estado, feed, stale, bloqueos y E-stop en la UI | PROPOSED |

Los nombres son orientativos; se confirman al crear cada change con `/opsx:new`.

## Trazabilidad con el backlog original (v0.1)
- T5.1 Auditar documentación y aprobar acceso.
- T5.2 Adaptador paper con guardas.
- T5.3 Streams, órdenes y reconciliación.
- T5.4 Smoke paper controlado por el usuario (aprobación separada).
- T5.5 Dashboard de estado y alertas.

## Cierre de fase
- [ ] Changes de la fase aprobados, implementados, verificados (`/opsx:verify`) y archivados.
- [ ] Informes de calidad con evidencia real en cada change; ruff, mypy y pytest en verde.
- [ ] Sin secretos, red no autorizada, adaptador live ni cambios fuera de alcance.
- [ ] `docs/status.md` y ADR actualizados; el usuario aprueba el cierre o pide correcciones.
- [ ] No iniciar la fase siguiente sin nuevo permiso.

Si un criterio no se cumple, registrar FAIL o BLOCKED con causa, alternativa y evidencia; nunca PASS por suposición.
