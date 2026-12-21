---
name: validate-strategy
description: "Revisar puertas de validación y resultados fuera de muestra."
disable-model-invocation: true
---

Lee CLAUDE.md, docs/status.md y el backlog de la fase. Argumentos opcionales del usuario: estrategia, run_id, fase, dataset o sesión. Si falta un parámetro esencial, pregunta. Esta skill no concede acceso externo ni permisos de edición. No operar en real, no activar Paper por sí sola ni inventar pruebas.

## Pasos
1. Comprueba versión congelada y ausencia de fuga de datos; verifica manifest y ventanas temporales.
2. Evalúa evidencia de trades, métricas netas, escenarios, drawdown aprobado, concentración y walk-forward.
3. Revisa evidencia replay, paper y fallos; no inventes ejecuciones.
4. Propón estado de estrategia según docs/validation.md, sin promoción automática.

## Entregable
Matriz de puertas, evidencia y próxima decisión humana.
