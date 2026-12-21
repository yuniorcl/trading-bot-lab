# Fase 03 — Backtesting

**Objetivo:** Corte útil desde CSV hasta reporte reproducible.

**Estado:** PENDING_APPROVAL. Requiere aprobar fase 3 y cerrar dependencias del roadmap.

| ID | Prioridad | Tarea | Criterio de aceptación verificable |
|---|---|---|---|
| T3.1 | P0 | Definir fill/cost model y órdenes soportadas | Aprobado por usuario; coste desconocido bloquea corrida certificable; intrabar conservador. |
| T3.2 | P0 | Simulación histórica con mismo motor | Sin ejecución anticipada; gaps y halts no generan fills ficticios; no asumir short disponible. |
| T3.3 | P1 | Primera hipótesis Lower High o First Pullback | Especificación inequívoca; tests positivos/negativos/no trade; versión y parámetros. |
| T3.4 | P0 | Métricas y reportes | Fixtures con cálculo manual net/gross, PF, drawdown, expectancy y CSV/JSON/MD; edge cases. |
| T3.5 | P1 | Pantalla de backtest y comparación | Run IDs y supuestos visibles, misma configuración/dataset para comparar; hashes reproducibles. |

## Cierre de fase
- [ ] Plan y alcance aprobados por usuario.
- [ ] Criterios por tarea con evidencia real; tests, lint y revisión.
- [ ] Sin secretos, red no autorizada, adaptador live ni cambios fuera de alcance.
- [ ] Actualizar status y riesgos/ADR; usuario aprueba cierre o pide correcciones.
- [ ] No iniciar la fase siguiente sin nuevo permiso.

Si no se cumple un criterio, registrar FAIL o BLOCKED, causa, alternativa y evidencia; no marcar PASS por suposición.
