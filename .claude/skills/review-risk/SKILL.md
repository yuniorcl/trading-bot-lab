---
name: review-risk
description: "Auditar control de riesgo, ownership y fallos de ejecución."
disable-model-invocation: true
---

Lee CLAUDE.md, docs/status.md y el backlog de la fase. Argumentos opcionales del usuario: estrategia, run_id, fase, dataset o sesión. Si falta un parámetro esencial, pregunta. Esta skill no concede acceso externo ni permisos de edición. No operar en real, no activar Paper por sí sola ni inventar pruebas.

## Pasos
1. Revisa config/risk.yaml, reglas y contratos aprobados.
2. Simula escenarios de pérdida, reservas, parciales, adiciones, órdenes UNKNOWN, stale data y halt.
3. Verifica E-stop, reconciliación, handoff, rearmado y guardas paper con tests existentes.
4. Señala gaps críticos con reproducción y recomienda bloquear si falta evidencia.

## Entregable
Hallazgos y criterios PASS/FAIL/BLOCKED; no tocar órdenes.
