# Fase 08 — Investigación y validación

**Objetivo:** Validar hipótesis y resultados; no habilita real.

**Estado:** PENDING_APPROVAL. El detalle (requisitos, diseño y tareas) vive en cada change de `openspec/changes/`.

## Changes OpenSpec previstos
| Change | Alcance | Estado |
|---|---|---|
| `experiment-protocol` | Split temporal, manifest y bloqueo del test reservado | PROPOSED |
| `walk-forward-sensitivity` | Walk-forward, sensibilidad y estrés por régimen/ticker | PROPOSED |
| `paper-longitudinal-report` | Paper longitudinal (objetivo 30 sesiones) y reporte comparativo | PROPOSED |

Los nombres son orientativos; se confirman al crear cada change con `/opsx:new`.

## Trazabilidad con el backlog original (v0.1)
- T7.1 Protocolo de experimento.
- T7.2 Lower High y First Pullback versionados.
- T7.3 Walk-forward y sensibilidad.
- T7.4 Paper longitudinal.
- T7.5 Evaluar LEAN, DAS SIM y resto de estrategias (ADR).

## Cierre de fase
- [ ] Changes de la fase aprobados, implementados, verificados (`/opsx:verify`) y archivados.
- [ ] Informes de calidad con evidencia real en cada change; ruff, mypy y pytest en verde.
- [ ] Sin secretos, red no autorizada, adaptador live ni cambios fuera de alcance.
- [ ] `docs/status.md` y ADR actualizados; el usuario aprueba el cierre o pide correcciones.
- [ ] No iniciar la fase siguiente sin nuevo permiso.

Si un criterio no se cumple, registrar FAIL o BLOCKED con causa, alternativa y evidencia; nunca PASS por suposición.
