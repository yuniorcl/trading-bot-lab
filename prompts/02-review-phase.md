# Prompt reutilizable — revisión independiente

Revisa el change OpenSpec `[change-name]` contra sus specs, CLAUDE.md y `docs/openspec-tasks-mandatory-steps.md`. Usa un agente distinto del que implementó (`code-reviewer`, `risk-specialist` o `qa-engineer`). No edites ni instales nada.

Señala hallazgos por severidad (🔴 bloqueante, 🟡 mejora, 🔵 nitpick) con archivo:línea y reproducción. Comprueba especialmente lookahead, fills optimistas, riesgo, Decimal/UTC, idempotencia, reconciliación, endpoint de simulación, datos/licencia, ausencia de secretos y tests que solo verifican mocks. Distingue tests observados de no ejecutados. Devuelve PASS/FAIL/BLOCKED por requisito de la spec, riesgos residuales y recomendación; la aprobación corresponde al usuario.
