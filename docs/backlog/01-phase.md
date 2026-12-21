# Fase 01 — Data Center

**Objetivo:** Importación determinista CSV antes de APIs.

**Estado:** PENDING_APPROVAL. Requiere aprobar fase 1 y cerrar dependencias del roadmap.

| ID | Prioridad | Tarea | Criterio de aceptación verificable |
|---|---|---|---|
| T1.1 | P0 | Contrato Bar y fixtures sintéticos etiquetados | Test UTC/ET, DST, intervalos y OHLCV; sin lookahead. |
| T1.2 | P0 | Importador y validador CSV, reporte de cobertura | Duplicados, datos corruptos, gaps, ventanas y cuarentena probados. |
| T1.3 | P1 | Parquet y DuckDB; manifest y agregación 5m | Hash y dataset reproducibles; vela parcial excluida; raw intacto. |
| T1.4 | P1 | Históricos Alpaca opcionales con permiso | Si se autoriza, fuente/licencia/feed documentados y errores simulados; si no, diferir sin bloquear CSV. |
| T1.5 | P1 | Importar watchlist y almacenar universo point-in-time | Timestamp selección; ajustes y delistings documentados; no inventar float. |

## Cierre de fase
- [ ] Plan y alcance aprobados por usuario.
- [ ] Criterios por tarea con evidencia real; tests, lint y revisión.
- [ ] Sin secretos, red no autorizada, adaptador live ni cambios fuera de alcance.
- [ ] Actualizar status y riesgos/ADR; usuario aprueba cierre o pide correcciones.
- [ ] No iniciar la fase siguiente sin nuevo permiso.

Si no se cumple un criterio, registrar FAIL o BLOCKED, causa, alternativa y evidencia; no marcar PASS por suposición.
