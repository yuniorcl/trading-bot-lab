---
name: analyze-backtest
description: "Analizar un run existente y detectar sesgos o métricas engañosas."
disable-model-invocation: true
---

Lee CLAUDE.md, docs/status.md y el backlog de la fase. Argumentos opcionales del usuario: estrategia, run_id, fase, dataset o sesión. Si falta un parámetro esencial, pregunta. Esta skill no concede acceso externo ni permisos de edición. No operar en real, no activar Paper por sí sola ni inventar pruebas.

## Pasos
1. Lee manifest, fills, trades, costes, cobertura de datos y configuración.
2. Recalcula P&L, PF, expectancy, win rate, drawdown; separa abiertos y cerrados.
3. Revisa causalidad, ambigüedad intrabar, gaps/halts, short availability, concentración y estrés.
4. Concluye con PASS/FAIL/BLOCKED de investigación, no promesa de rentabilidad.

## Entregable
Informe con n, supuestos, métricas, sesgos y experimentos pendientes.
