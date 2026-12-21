# Fase 06 — Manual e híbrido

**Objetivo:** Gestión de posiciones sin interferencias.

**Estado:** PENDING_APPROVAL. Requiere aprobar fase 6 y cerrar dependencias del roadmap.

| ID | Prioridad | Tarea | Criterio de aceptación verificable |
|---|---|---|---|
| T6.1 | P0 | Comandos manuales y ownership por símbolo | Solo uno activo; entrada/salida auditada y riesgo validado; no adopter implícito. |
| T6.2 | P0 | Adoptar tras confirmación y seguir fills | Gestión stop/TP, OCO o fallback aprobado, parciales/rechazos, no sobrecierre. |
| T6.3 | P0 | Handoff y cambio de modo seguro | Cancelar/reconciliar antes de transferir; cambio externo suspende bot; pruebas race. |
| T6.4 | P1 | Pruebas de sesión regular y premarket condicionado | PM bloqueado hasta capacidad verificada; calendario, stop/TIF y target flat; informe si no posible. |

## Cierre de fase
- [ ] Plan y alcance aprobados por usuario.
- [ ] Criterios por tarea con evidencia real; tests, lint y revisión.
- [ ] Sin secretos, red no autorizada, adaptador live ni cambios fuera de alcance.
- [ ] Actualizar status y riesgos/ADR; usuario aprueba cierre o pide correcciones.
- [ ] No iniciar la fase siguiente sin nuevo permiso.

Si no se cumple un criterio, registrar FAIL o BLOCKED, causa, alternativa y evidencia; no marcar PASS por suposición.
