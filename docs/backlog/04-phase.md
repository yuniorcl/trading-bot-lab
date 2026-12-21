# Fase 04 — Market Replay

**Objetivo:** Reproducir historia con control manual simulado.

**Estado:** PENDING_APPROVAL. Requiere aprobar fase 4 y cerrar dependencias del roadmap.

| ID | Prioridad | Tarea | Criterio de aceptación verificable |
|---|---|---|---|
| T4.1 | P0 | Reloj, pausa, avance, replay hasta instante seleccionado | No acceso futuro; misma secuencia que backtest; tests deterministas. |
| T4.2 | P1 | Chart 1m/5m y anotaciones de señal/fill | Plotly separa señal, orden y fill; sesión ET, timestamp y no-trade visibles. |
| T4.3 | P0 | Entrada/salida manual local y escenarios de fallos | Parciales y riesgo; historial y emergency stop probado; no red. |

## Cierre de fase
- [ ] Plan y alcance aprobados por usuario.
- [ ] Criterios por tarea con evidencia real; tests, lint y revisión.
- [ ] Sin secretos, red no autorizada, adaptador live ni cambios fuera de alcance.
- [ ] Actualizar status y riesgos/ADR; usuario aprueba cierre o pide correcciones.
- [ ] No iniciar la fase siguiente sin nuevo permiso.

Si no se cumple un criterio, registrar FAIL o BLOCKED, causa, alternativa y evidencia; no marcar PASS por suposición.
