# Roadmap y dependencias

Orden «backtest primero» (ADR-009): llegar cuanto antes a un backtest reproducible con costes. El endurecimiento operativo (worker, persistencia, idempotencia, reconciliación, E-stop) se construye justo antes del primer acceso Paper, que es cuando tiene consumidor.

Estimación provisional: 8–10 semanas a tiempo parcial para el laboratorio mínimo. La validación histórica y Paper son trabajos separados y pueden alargarse mucho más. No se compromete fecha de producción.

| Fase | Semanas orientativas | Entrega | Dependencias |
|---|---|---|---|
| 0 | 0,5 | Bootstrap: uv, pyproject, ruff, mypy strict, pytest sin red, carga y validación de YAML, entorno sin LIVE | aprobación de arquitectura |
| 1 | 1–2 | Data: contrato Bar, importador/validador CSV, Parquet + manifest (Alpaca diferido) | 0 |
| 2 | 2–3 | Dominio puro: modelos, reloj virtual, estrategia, sizing de riesgo, ledger en memoria con fills simulados | 0, 1 |
| 3 | 3–4 | Backtest: modelo fill/coste, runner, métricas, RunManifest, reporte; primera hipótesis | 1, 2 |
| 4 | 5 | Replay (CLI primero) + Streamlit mínimo de solo lectura | 3 |
| 4b | — | **Investigación, solo backtesting (ADR-012, ADR-013):** `strategy-lab` (hecho), `bulk-day-loader`, `multi-day-lab`, `validation-split`, `short-realism`, `visual-replay`, nuevas estrategias | 4 |
| 5 | EN PAUSA (ADR-013) | Hardening pre-Paper: worker, SQLite, idempotencia, reconciliación, E-stop, recovery | 2, 3, 4 |
| 6 | EN PAUSA (ADR-013) | Alpaca Paper seguro | 5; aprobación de cuenta |
| 7 | EN PAUSA (ADR-013) | Manual/híbrido robusto y handoff | 5, 6 |
| 8 | 8–10+ | Validación walk-forward (adelantada a 4b por ADR-013), Paper longitudinal y reportes | 3–7 |
| Futuro | sin estimar | Evaluar LEAN y DAS SIM | ADR y autorización específica |

**Fase de investigación (ADR-013, ACEPTADO):** ahora solo backtesting. Las fases 5–7 se reanudan cuando una estrategia llegue a `OUT_OF_SAMPLE_REVIEWED` con aprobación del usuario y un ADR nuevo que reabra la conexión.

Independencia del broker (ADR-011, ACEPTADO): nada de pago hasta tener estrategias validadas; el broker final se elige después con un ADR propio, y Paper usa una opción gratuita si hace falta.

Cada fase se ejecuta como uno o varios changes de OpenSpec, listados en `docs/backlog/NN-phase.md`. No se solapan implementaciones de fases sin autorización explícita; las semanas son estimaciones, no permisos. Después de cada fase se presentan evidencia, riesgos y pendientes, y la siguiente se aprueba por separado.

## Decisiones que requieren aprobación
Gestor de dependencias y CI (fase 0); proveedor de datos y licencia (1); fórmula de presupuesto y límites (2); modelo fill/coste inicial y definición exacta de la primera estrategia (3); mecanismo de control UI/worker (5); cuenta Paper y permisos (6); soporte real de premarket y short (7); adopción de LEAN, DAS SIM y costes (futuro). Nunca activar live como continuación automática.

## Definition of Done global
Criterios trazados a tareas del change; tests unitarios/integración relevantes, ruff y mypy ejecutados con informe en el change; sin red por defecto; sin secretos ni live; sin fallos críticos abiertos; specs archivadas en `openspec/specs/`; evidencia y limitaciones en `docs/status.md`; revisión del usuario.
