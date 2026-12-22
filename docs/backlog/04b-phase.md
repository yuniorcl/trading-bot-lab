# Fase 04b — Investigación: solo backtesting

**Objetivo:** probar y validar estrategias sobre datos históricos hasta saber, con evidencia suficiente, si alguna tiene ventaja. Sin ninguna integración con plataformas reales (ADR-013).

**Estado:** IN_PROGRESS (ADR-012 y ADR-013 aceptados el 2026-12-22). El detalle de cada change vive en `openspec/changes/`.

## Changes OpenSpec previstos
| Change | Alcance | Estado |
|---|---|---|
| `strategy-lab` | Laboratorio: elegir acción y día, ajustar parámetros, ejecutar, comparar, guardar | ARCHIVED |
| `premarket-session` | Premarket opt-in 04:00–09:30 ET en backtest y Laboratorio con supuestos conservadores (ADR-014) | PROPOSED |
| `top-short-strategy` | «Corto en techo», portada de la estrategia v7 de TradingView del usuario; probada con y sin premarket sobre los plays del tutor | PROPOSED |
| `bulk-day-loader` | Un comando que descarga, convierte y guarda una lista de símbolo-días (red con aprobación) | PROPOSED |
| `multi-day-lab` | Ejecutar sobre muchos días y ver resultados agregados: win rate, expectancy en R, PF, distribución, por hora, por acción y días sin entrada | PROPOSED |
| `validation-split` | Ajuste, validación y reserva por fecha (60/20/20), registro de experimentos, estados de la estrategia con evidencia | PROPOSED |
| `short-realism` | SSR, halts como pausas y sensibilidad de costes | PROPOSED |
| `visual-replay` | Gráfico vela a vela con entradas manuales simuladas | PROPOSED |
| Nuevas estrategias | Reglas dadas por el usuario y selector en el Laboratorio | PROPOSED |
| Comparación con DAS (opcional) | Ejecuciones reales del usuario junto a las del bot | PROPOSED |

Los nombres son orientativos; se confirman al crear cada change.

## Cierre de fase
- [ ] Al menos una estrategia evaluada con 300+ trades cerrados, separación de ajuste y comprobación y costes conservadores.
- [ ] Su estado (`BACKTESTED`, `OUT_OF_SAMPLE_REVIEWED`, `REJECTED` o `NEEDS_DATA`) registrado con evidencia y aprobado por el usuario.
- [ ] Informes de calidad en cada change; ruff, mypy y pytest en verde.
- [ ] Sin secretos, adaptadores de broker ni red no aprobada.
- [ ] Reanudar las fases 5–7 solo con un ADR nuevo.

Si un criterio no se cumple, registrar FAIL o BLOCKED con causa, alternativa y evidencia; nunca PASS por suposición.
