# Fase 00 — Bootstrap

**Objetivo:** Proyecto local reproducible con calidad automática y configuración validada. Sin UI (pasa a fase 4).

**Estado:** DONE (2026-12-21). El detalle (requisitos, diseño y tareas) vive en cada change de `openspec/changes/`.

## Changes OpenSpec previstos
| Change | Alcance | Estado |
|---|---|---|
| `bootstrap-project` (archivado `2026-12-21-bootstrap-project`) | pyproject + uv lock, ruff, mypy strict, pytest con guard de red, carga/validación Pydantic de `config/*.yaml`, enum de entorno sin LIVE | ARCHIVED |

Los nombres son orientativos; se confirman al crear cada change con `/opsx:new`.

## Trazabilidad con el backlog original (v0.1)
- T0.1 Decisiones pendientes y ADR → resuelto en ADR-009; mecanismo UI/worker se decide en fase 5.
- T0.2 pyproject Python 3.12 y entorno reproducible.
- T0.3 Ruff, Pytest, estructura src y pipeline local; tests sin red.
- T0.4 (parcial) Configuración validada: YAML inválido rechazado. La UI Streamlit pasa a fase 4.

## Cierre de fase
- [x] Changes de la fase aprobados, implementados, verificados (`/opsx:verify`) y archivados.
- [x] Informes de calidad con evidencia real en cada change; ruff, mypy y pytest en verde.
- [x] Sin secretos, red no autorizada, adaptador live ni cambios fuera de alcance.
- [x] `docs/status.md` y ADR actualizados; el usuario aprueba el cierre o pide correcciones.
- [x] No iniciar la fase siguiente sin nuevo permiso.

Si un criterio no se cumple, registrar FAIL o BLOCKED con causa, alternativa y evidencia; nunca PASS por suposición.
