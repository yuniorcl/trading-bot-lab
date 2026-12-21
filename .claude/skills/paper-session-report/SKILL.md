---
name: paper-session-report
description: "Generar informe de sesión simulada a partir de artefactos locales."
disable-model-invocation: true
---

Lee CLAUDE.md, docs/status.md y el backlog de la fase. Argumentos opcionales del usuario: estrategia, run_id, fase, dataset o sesión. Si falta un parámetro esencial, pregunta. Esta skill no concede acceso externo ni permisos de edición. No operar en real, no activar Paper por sí sola ni inventar pruebas.

## Pasos
1. Confirma entorno paper y fecha ET con run_id; no acceder a cuenta sin autorización.
2. Resume universo, estrategias, trades, costes, P&L bruto/neto, exposición, rechazos, parciales y bloqueos.
3. Compara contra hipótesis y backtest equivalente si existe; documenta limitaciones del feed y fills.
4. Lista incidentes, estado de posiciones al cierre y próximos tests; si faltan datos, marca desconocido.

## Entregable
Informe Markdown de sesión, evidencia y acciones; sin secrets.
