# Fase 05 — Hardening pre-Paper

**Objetivo:** Robustez operativa obligatoria antes de cualquier acceso externo.

**Estado:** PENDING_APPROVAL. El detalle (requisitos, diseño y tareas) vive en cada change de `openspec/changes/`.

## Changes OpenSpec previstos
| Change | Alcance | Estado |
|---|---|---|
| `execution-store-sqlite` | SQLite por entorno/run, un escritor, migraciones versionadas, audit trail | PROPOSED |
| `order-lifecycle-reconciliation` | UNKNOWN, ACK/fill tardío, duplicados, cancel/replace en carrera; reconciliación | PROPOSED |
| `engine-worker-control` | Worker separado de la UI, lock de sesión, comandos idempotentes (decidir mecanismo con ADR) | PROPOSED |
| `emergency-stop-recovery` | E-stop persistido, datos stale, reinicio y rearmado manual | PROPOSED |

Los nombres son orientativos; se confirman al crear cada change con `/opsx:new`.

## Trazabilidad con el backlog original (v0.1)
- T2.3 (resto) UNKNOWN, fill tardío y duplicados.
- T2.4 Estado persistente, idempotencia, E-stop y recovery.
- T0.1 (resto) Mecanismo UI/worker.
- FMEA de docs/security.md convertida en tests.

## Cierre de fase
- [ ] Changes de la fase aprobados, implementados, verificados (`/opsx:verify`) y archivados.
- [ ] Informes de calidad con evidencia real en cada change; ruff, mypy y pytest en verde.
- [ ] Sin secretos, red no autorizada, adaptador live ni cambios fuera de alcance.
- [ ] `docs/status.md` y ADR actualizados; el usuario aprueba el cierre o pide correcciones.
- [ ] No iniciar la fase siguiente sin nuevo permiso.

Si un criterio no se cumple, registrar FAIL o BLOCKED con causa, alternativa y evidencia; nunca PASS por suposición.
