# Fase 02 — Motor y riesgo

**Objetivo:** Núcleo determinista, todavía local.

**Estado:** PENDING_APPROVAL. Requiere aprobar fase 2 y cerrar dependencias del roadmap.

| ID | Prioridad | Tarea | Criterio de aceptación verificable |
|---|---|---|---|
| T2.1 | P0 | Modelos e interfaces mínimas, reloj virtual y dispatcher | Eventos ordenados, replay idéntico, tipos de dinero exactos. |
| T2.2 | P0 | Risk Manager y reservas | Tests sizing LONG/SHORT, costes, max 2 símbolos, pérdida diaria latched, no averaging; fórmula aprobada. |
| T2.3 | P0 | Order/Position Manager y simulador básico | Parcial, cancel/replace, fill tardío, duplicado, UNKNOWN, cero/reversión; ledger coherente. |
| T2.4 | P0 | Estado persistente, idempotencia, E-stop y recovery | Reinicio, worker duplicado, datos stale y rearmado manual probados; no nuevas entradas en fallo. |
| T2.5 | P1 | Risk Manager híbrido como regla pura | Fixture entrada/stop/TP; parciales no exceden qty; ownership explícito. |

## Cierre de fase
- [ ] Plan y alcance aprobados por usuario.
- [ ] Criterios por tarea con evidencia real; tests, lint y revisión.
- [ ] Sin secretos, red no autorizada, adaptador live ni cambios fuera de alcance.
- [ ] Actualizar status y riesgos/ADR; usuario aprueba cierre o pide correcciones.
- [ ] No iniciar la fase siguiente sin nuevo permiso.

Si no se cumple un criterio, registrar FAIL o BLOCKED, causa, alternativa y evidencia; no marcar PASS por suposición.
