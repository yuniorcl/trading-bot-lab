---
name: run-backtest
description: "Planificar o ejecutar un backtest local reproducible ya implementado."
disable-model-invocation: true
---

Lee CLAUDE.md, docs/status.md y el backlog de la fase. Argumentos opcionales del usuario: estrategia, run_id, fase, dataset o sesión. Si falta un parámetro esencial, pregunta. Esta skill no concede acceso externo ni permisos de edición. No operar en real, no activar Paper por sí sola ni inventar pruebas.

## Pasos
1. Confirma fase aprobada, entorno BACKTEST y dataset/estrategia/hash/config/semilla.
2. Valida calendario, cobertura, split, fill model y coste; si datos o coste desconocido, bloquear corrida certificable o etiquetar exploratoria explícitamente.
3. Ejecuta comando local documentado si existe y está autorizado; si no existe, reporta BLOCKED.
4. Registra manifiesto, métricas, fills, equity y reporte con limitaciones.

## Entregable
Run ID y artefactos, métricas netas/brutas y evidencia de ejecución.
