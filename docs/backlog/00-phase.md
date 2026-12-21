# Fase 00 — Bootstrap

**Objetivo:** Aprobar arquitectura y disponer de un proyecto local reproducible.

**Estado:** PENDING_APPROVAL. Requiere aprobar fase 0 y cerrar dependencias del roadmap.

| ID | Prioridad | Tarea | Criterio de aceptación verificable |
|---|---|---|---|
| T0.1 | P0 | Documentar decisiones pendientes y validar ADR | Plan aprobado; dependencias y mecanismo UI/worker justificados; no servicios externos. |
| T0.2 | P0 | Inicializar pyproject Python 3.12 y entorno reproducible | Instalación local documentada, lock reproducible, sin secretos; dependencia por necesidad. |
| T0.3 | P0 | Configurar Ruff, Pytest, estructura src y pipeline local | Un test mínimo real y lint pasan; tests no necesitan red; CI opcional según repositorio. |
| T0.4 | P1 | UI Streamlit mínima y configuración validada | Etiqueta SIMULACIÓN; no conectividad broker; YAML inválido rechazado; documentación de arranque. |

## Cierre de fase
- [ ] Plan y alcance aprobados por usuario.
- [ ] Criterios por tarea con evidencia real; tests, lint y revisión.
- [ ] Sin secretos, red no autorizada, adaptador live ni cambios fuera de alcance.
- [ ] Actualizar status y riesgos/ADR; usuario aprueba cierre o pide correcciones.
- [ ] No iniciar la fase siguiente sin nuevo permiso.

Si no se cumple un criterio, registrar FAIL o BLOCKED, causa, alternativa y evidencia; no marcar PASS por suposición.
