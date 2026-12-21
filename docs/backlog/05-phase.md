# Fase 05 — Alpaca Paper

**Objetivo:** Primer acceso externo de ejecución, exclusivamente paper.

**Estado:** PENDING_APPROVAL. Requiere aprobar fase 5 y cerrar dependencias del roadmap.

| ID | Prioridad | Tarea | Criterio de aceptación verificable |
|---|---|---|---|
| T5.1 | P0 | Auditar documentación y aprobar acceso | Confirmar titular/feed/horario/SHORT/stop/TIF; permiso explícito; secretos no presentes en Git. |
| T5.2 | P0 | Adaptador paper con guardas de entorno | Host fijo y cuenta esperada comprobada; mocks de endpoint/live rechazado y no fallback. |
| T5.3 | P0 | Streams, órdenes, reconciliación y retry seguro | Pruebas desconexión, ACK tardío, parciales, duplicados, órdenes huérfanas; no red tests default. |
| T5.4 | P0 | Smoke paper controlado por usuario | Solo tras aprobación separada; mínimo tamaño simulado, evidencia/redacción; no real. |
| T5.5 | P1 | Dashboard estado y alertas | Feed, stale, P&L, órdenes, estado, bloqueos y E-stop operables; no éxito simulado en fallo. |

## Cierre de fase
- [ ] Plan y alcance aprobados por usuario.
- [ ] Criterios por tarea con evidencia real; tests, lint y revisión.
- [ ] Sin secretos, red no autorizada, adaptador live ni cambios fuera de alcance.
- [ ] Actualizar status y riesgos/ADR; usuario aprueba cierre o pide correcciones.
- [ ] No iniciar la fase siguiente sin nuevo permiso.

Si no se cumple un criterio, registrar FAIL o BLOCKED, causa, alternativa y evidencia; no marcar PASS por suposición.
