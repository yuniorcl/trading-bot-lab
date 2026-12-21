# Trading Bot Lab — instrucciones para Claude Code

## Misión
Construir incrementalmente un laboratorio independiente de small caps USA, para trading manual, híbrido y sistemático en entornos simulados. Usuario: desarrollador sénior Java/Python; prefiere SOLID, TDD, pragmatismo y documentación en español. Código, nombres y comentarios técnicos en inglés.

## Límites no negociables
- No conectar a dinero real ni implementar adaptadores live; no enviar órdenes reales, solicitar locates reales, ni iniciar sesiones reales. El acceso a brokers requiere aprobación explícita por entorno y fase.
- No solicitar ni imprimir secretos, no almacenarlos en Git, ni usar credenciales reales para pruebas. Durante fases 0–5 no se necesitan claves de ejecución.
- No delegar órdenes a un LLM, ni requerir Claude en tiempo de ejecución. Las decisiones operativas son deterministas, reproducibles y auditables.
- No tocar Trading Assistant ni otros repositorios. No construir microservicios, Angular, Redis, PostgreSQL, OpenShift, scanner global ni integración DAS en MVP.
- Planifica primero; no edites, instales dependencias, ejecutes llamadas externas o avances de fase sin aprobación explícita para la fase y las acciones relevantes.
- Ante ambigüedad que afecte dinero, seguridad, realismo o datos, detener y preguntar. Fail closed: no abrir/aumentar con datos obsoletos, estado desconocido o límites excedidos.
- No desactivar comprobaciones para hacer pasar pruebas. No inventar resultados, fills, datos ni costes. No presentar backtesting como rentabilidad asegurada.

## Método (OpenSpec)
El comportamiento se define y ejecuta con OpenSpec: `openspec/specs/` describe lo implementado y `openspec/changes/` lo que está en curso. Cada fase del roadmap se ejecuta como uno o varios changes.

1. Al empezar una sesión, lee `tasks/lessons.md`. Antes de un change, lee README, `docs/roadmap.md`, la fase en `docs/backlog/`, arquitectura, reglas de riesgo y los ADR que apliquen.
2. Inspecciona el estado de Git y el código real. Crea el change con `/opsx:new` o `/opsx:ff` (proposal → specs → design → tasks), siguiendo `docs/openspec-tasks-mandatory-steps.md`. Distingue hipótesis de hechos.
3. Espera aprobación de los artefactos. Implementa con `/opsx:apply`, test primero; cambios mínimos y explícitos. El `tasks.md` del change sustituye a `tasks/todo.md`.
4. Ejecuta ruff, mypy, pytest y los controles de seguridad aplicables. Registra comandos y resultados reales en `openspec/changes/<change>/reports/`. No declares éxito sin evidencia.
5. `/opsx:verify` y, tras la aprobación del usuario, `/opsx:archive`. Actualiza `docs/status.md` con PASS/FAIL/BLOCKED; no empieces la fase siguiente.
6. Si una decisión modifica el alcance, crea o actualiza un ADR y pide aprobación. Mantén la trazabilidad por change y por ID de tarea.
7. Tras cualquier corrección del usuario, añade el patrón y la regla que lo previene a `tasks/lessons.md`.
8. Nunca `git commit` ni `git push` sin permiso explícito; sin atribución a Claude en los mensajes.

## Convenciones técnicas
Python 3.12 y uv solo dentro del contenedor (podman/Docker vía `make`, como Trading Assistant); nunca instalar herramientas ni dependencias en el host; ruff y mypy strict obligatorios; monolito modular; puertos/adaptadores; tipos explícitos, Pydantic en límites, dataclasses o modelos de dominio donde convenga. Decimal o unidades enteras para importes/precios y cantidades; nunca floats para contabilidad. UTC internamente, America/New_York para calendario US; horario de verano y festivos probados. Streamlit solo UI; proceso del motor separado. SQLite persistencia operativa de un escritor; Parquet históricos; DuckDB análisis; Plotly; Pandas/NumPy; Pytest/Ruff. Config YAML validada y versionada, secretos externos. LEAN se evalúa, no se duplica funcionalidad sin ADR.

Evita abstracciones anticipadas: define puertos cuando haya consumidor y prueba. Separa señales, intención, autorización de riesgo, ejecución y fill. Ningún fill inferido de un ACK. Idempotencia, reconciliación, control de concurrencia y audit trail obligatorios antes de Paper. No utilizar información futura, ejecutar señales de cierre al mismo cierre sin justificación, inventar locates ni ignorar costes. Reporta cobertura, calidad y procedencia de datos. Tests: `test_should_<behavior>_when_<condition>`, sin red (guard en `tests/conftest.py`).

## Roles reutilizables
Usa las definiciones de .claude/agents cuando aporte valor; los revisores no deben aprobar sus propios cambios. Skills en .claude/skills son workflows locales, no integraciones con brokers. No usar agentes para eludir permisos. Los comandos de skills no ejecutan por sí mismos ninguna orden.

## Fuentes de verdad
Comportamiento: openspec/specs y openspec/changes. Visión y reglas: docs/requirements.md; docs/trading-rules.md; docs/security.md; docs/architecture.md; docs/validation.md; docs/backlog/; docs/decisions/; config/. Si difieren, detén implementación y resuelve con usuario. Los defaults son hipótesis para simulación, no asesoramiento financiero.
