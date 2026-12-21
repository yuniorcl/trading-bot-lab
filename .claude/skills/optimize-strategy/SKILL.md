---
name: optimize-strategy
description: "Proponer optimización controlada y reproducible sin usar el test reservado."
disable-model-invocation: true
---

Lee CLAUDE.md, docs/status.md y el backlog de la fase. Argumentos opcionales del usuario: estrategia, run_id, fase, dataset o sesión. Si falta un parámetro esencial, pregunta. Esta skill no concede acceso externo ni permisos de edición. No operar en real, no activar Paper por sí sola ni inventar pruebas.

## Pasos
1. Preregistra parámetros, rangos, métrica objetivo, presupuesto de experimentos y split cronológico.
2. Optimiza solo train; usa validación para elección; no consultar test mientras ajustas.
3. Contrasta sensibilidad, complejidad, escenarios conservadores y baseline; registra también runs fallidos.
4. Congela versión y parámetros antes de test; solicita autorización si cambias protocolo.

## Entregable
Tabla de candidatos, criterios de selección y limitaciones; nunca activar por beneficio histórico.
