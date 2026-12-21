# Fase 07 — Investigación y validación

**Objetivo:** Validar hipótesis y resultados, no habilitar real.

**Estado:** PENDING_APPROVAL. Requiere aprobar fase 7 y cerrar dependencias del roadmap.

| ID | Prioridad | Tarea | Criterio de aceptación verificable |
|---|---|---|---|
| T7.1 | P0 | Protocolo de experimento y datasets separados | Split temporal, manifest, bloqueo test; no leaking por indicadores ni optimización. |
| T7.2 | P1 | Lower High y First Pullback versionados | Cada uno implementado/aprobado por separado; costes y short constraints explícitos. |
| T7.3 | P0 | Walk-forward y sensibilidad | Resultados agregados y por régimen/ticker; estrés; no elegir winner mirando test. |
| T7.4 | P0 | Paper longitudinal y reporte comparativo | Objetivo 30 sesiones/muestra suficiente; reconciliación y pruebas de fallos; LIMITADO si evidencia insuficiente. |
| T7.5 | P1 | Evaluar LEAN, DAS SIM y resto de estrategias | ADR y decisión de alcance; ninguna integración nueva automática; live prohibido. |

## Cierre de fase
- [ ] Plan y alcance aprobados por usuario.
- [ ] Criterios por tarea con evidencia real; tests, lint y revisión.
- [ ] Sin secretos, red no autorizada, adaptador live ni cambios fuera de alcance.
- [ ] Actualizar status y riesgos/ADR; usuario aprueba cierre o pide correcciones.
- [ ] No iniciar la fase siguiente sin nuevo permiso.

Si no se cumple un criterio, registrar FAIL o BLOCKED, causa, alternativa y evidencia; no marcar PASS por suposición.
