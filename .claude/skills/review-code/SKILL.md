---
name: review-code
description: "Revisar una fase contra criterios de aceptación, seguridad y arquitectura."
disable-model-invocation: true
---

Lee CLAUDE.md, docs/status.md y el backlog de la fase. Argumentos opcionales del usuario: estrategia, run_id, fase, dataset o sesión. Si falta un parámetro esencial, pregunta. Esta skill no concede acceso externo ni permisos de edición. No operar en real, no activar Paper por sí sola ni inventar pruebas.

## Pasos
1. Lee alcance aprobado, diff y backlog; no realizar cambios sin permiso.
2. Revisa SOLID pragmático, concurrencia, código de riesgo, datos, determinismo, idempotencia y ausencia de live.
3. Comprueba tests/lint reales si autorizados; no fingir ejecución.
4. Devuelve severidad, archivo/línea, reproducción y criterios pendientes.

## Entregable
Recomendación de aprobación al usuario, hallazgos y riesgos residuales.
