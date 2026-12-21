# Roadmap y dependencias

Estimación provisional: 8–10 semanas a tiempo parcial para construir un laboratorio mínimo; validación histórica y Paper son trabajos separados y pueden superar ampliamente ese plazo. No comprometer fecha de producción.

| Fase | Semanas orientativas | Entrega | Dependencias |
|---|---|---|---|
| 0 | 1 | Bootstrap Python, CI/calidad y UI inicial | aprobación de arquitectura |
| 1 | 1–2 | CSV reproducible; históricos autorizados después | 0 |
| 2 | 2–3 | Motor determinista, riesgo, broker simulado | 0,1 |
| 3 | 3–4 | Backtest mínimo y primera hipótesis | 1,2 |
| 4 | 5 | Market Replay | 3 |
| 5 | 5–6 | Paper Alpaca seguro | 2,3,4; aprobación cuenta |
| 6 | 7–8 | Manual/híbrido robusto y handoff | 4,5 |
| 7 | 8–10+ | Validación de estrategias y reportes | 3–6 |
| Futuro | sin estimar | Evaluar LEAN y DAS SIM | ADR y autorización específica |

Fases sin solapamiento de implementación salvo autorización explícita; semanas son estimaciones, no permisos. Primer corte útil: CSV → motor determinista → un backtest con reportes; diferir interfaz rica y datos online. Antes de fase 5, priorizar pruebas de risk manager en replay. Después de cada fase, presentar evidencia, riesgos y pendiente; aprobar siguiente fase por separado.

## Decisiones que requieren aprobación
Bootstrap/gestor de dependencias y CI; proveedor de datos y licencia; modelo fill/cost inicial; fórmula de presupuesto y límites; definición exacta de primera estrategia; cuenta paper y permisos; soporte real de PM/short; adopción de LEAN; DAS SIM y costes. Nunca activar live como continuación automática.

Definition of Done global: criterios trazados a tareas; pruebas unitarias/integración relevantes y Ruff ejecutados; sin red por defecto; código documentado, no secretos, no live, no fallos críticos abiertos; evidencia y limitaciones en status; revisión del usuario.
