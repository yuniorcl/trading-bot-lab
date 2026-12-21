# Prompt reutilizable — implementación de un change autorizado

Implementa exclusivamente el change OpenSpec `[change-name]` de la fase [N], ya aprobado. Lee CLAUDE.md, `tasks/lessons.md`, `docs/backlog/[N]-phase.md`, los ADR aplicables, `docs/security.md` y los artefactos del change (proposal, specs, design, tasks). Confirma qué acciones externas están autorizadas.

Usa `/opsx:apply [change-name]`. Sigue el `tasks.md` en orden: paso 0 (rama), test que falla antes de cada implementación, mocks para APIs, datos sintéticos identificados y ninguna tarea de fases posteriores. Si aparece un cambio de alcance, seguridad o proveedor, detente y pide decisión (ADR).

Entrega: resumen de cambios, archivos, comandos reales y resultados, informe en `openspec/changes/[change-name]/reports/`, tabla tarea/criterio/PASS-FAIL-BLOCKED/evidencia, limitaciones y recomendación siguiente. Ejecuta `/opsx:verify` y pide aprobación antes de `/opsx:archive`. Nunca `git commit` ni `git push` sin permiso.
