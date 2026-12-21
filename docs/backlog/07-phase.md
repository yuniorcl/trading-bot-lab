# Fase 07 — Manual e híbrido

**Objetivo:** Gestión de posiciones sin interferencias.

**Estado:** PENDING_APPROVAL. El detalle (requisitos, diseño y tareas) vive en cada change de `openspec/changes/`.

## Changes OpenSpec previstos
| Change | Alcance | Estado |
|---|---|---|
| `manual-commands-ownership` | Comandos manuales y un owner por símbolo | PROPOSED |
| `hybrid-adoption-handoff` | Adopción confirmada, gestión stop/TP, handoff seguro | PROPOSED |
| `session-windows` | Sesión regular y premarket condicionado | PROPOSED |

Los nombres son orientativos; se confirman al crear cada change con `/opsx:new`.

## Trazabilidad con el backlog original (v0.1)
- T6.1 Comandos manuales y ownership.
- T6.2 Adoptar tras confirmación.
- T6.3 Handoff y cambio de modo.
- T6.4 Regular y premarket condicionado.

## Cierre de fase
- [ ] Changes de la fase aprobados, implementados, verificados (`/opsx:verify`) y archivados.
- [ ] Informes de calidad con evidencia real en cada change; ruff, mypy y pytest en verde.
- [ ] Sin secretos, red no autorizada, adaptador live ni cambios fuera de alcance.
- [ ] `docs/status.md` y ADR actualizados; el usuario aprueba el cierre o pide correcciones.
- [ ] No iniciar la fase siguiente sin nuevo permiso.

Si un criterio no se cumple, registrar FAIL o BLOCKED con causa, alternativa y evidencia; nunca PASS por suposición.
