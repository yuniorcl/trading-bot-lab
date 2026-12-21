# Trading Bot Lab — instrucciones para Claude Code

## Misión
Construir incrementalmente un laboratorio independiente de small caps USA, para trading manual, híbrido y sistemático en entornos simulados. Usuario: desarrollador sénior Java/Python; prefiere SOLID, TDD, pragmatismo y documentación en español. Código, nombres y comentarios técnicos en inglés.

## Límites no negociables
- No conectar a dinero real ni implementar adaptadores live; no enviar órdenes reales, solicitar locates reales, ni iniciar sesiones reales. El acceso a brokers requiere aprobación explícita por entorno y fase.
- No solicitar ni imprimir secretos, no almacenarlos en Git, ni usar credenciales reales para pruebas. Durante fases 0–4 no se necesitan claves de ejecución.
- No delegar órdenes a un LLM, ni requerir Claude en tiempo de ejecución. Las decisiones operativas son deterministas, reproducibles y auditables.
- No tocar Trading Assistant ni otros repositorios. No construir microservicios, Angular, Redis, PostgreSQL, OpenShift, scanner global ni integración DAS en MVP.
- Planifica primero; no edites, instales dependencias, ejecutes llamadas externas o avances de fase sin aprobación explícita para la fase y las acciones relevantes.
- Ante ambigüedad que afecte dinero, seguridad, realismo o datos, detener y preguntar. Fail closed: no abrir/aumentar con datos obsoletos, estado desconocido o límites excedidos.
- No desactivar comprobaciones para hacer pasar pruebas. No inventar resultados, fills, datos ni costes. No presentar backtesting como rentabilidad asegurada.

## Método
1. Lee README, docs/roadmap.md, el backlog de la fase, arquitectura y reglas de riesgo; revisa ADR aplicables.
2. Inspecciona estado Git y código real; propone alcance pequeño, archivos, contratos, dependencias, plan de pruebas y riesgos. Distingue hipótesis de hechos.
3. Espera aprobación. Implementa un corte vertical útil, con tests primero cuando sea práctico; cambios mínimos y explícitos.
4. Ejecuta lint, tests y controles de seguridad aplicables; registra comandos y resultados reales. No declares éxito sin evidencia.
5. Presenta resumen, cambios, limitaciones, criterios PASS/FAIL/BLOCKED, decisiones y siguiente propuesta. Actualiza docs/status.md tras aprobación del trabajo; no empieces fase siguiente.
6. Si una decisión modifica alcance, crea o actualiza un ADR y pide aprobación. Mantén trazabilidad por ID de tarea.

## Convenciones técnicas
Python 3.12; monolito modular; puertos/adaptadores; tipos explícitos, Pydantic en límites, dataclasses o modelos de dominio donde convenga. Decimal o unidades enteras para importes/precios y cantidades; nunca floats para contabilidad. UTC internamente, America/New_York para calendario US; horario de verano y festivos probados. Streamlit solo UI; proceso del motor separado. SQLite persistencia operativa de un escritor; Parquet históricos; DuckDB análisis; Plotly; Pandas/NumPy; Pytest/Ruff. Config YAML validada y versionada, secretos externos. LEAN se evalúa, no se duplica funcionalidad sin ADR.

Evita abstracciones anticipadas: define puertos cuando haya consumidor y prueba. Separa señales, intención, autorización de riesgo, ejecución y fill. Ningún fill inferido de un ACK. Idempotencia, reconciliación, control de concurrencia y audit trail obligatorios antes de Paper. No utilizar información futura, ejecutar señales de cierre al mismo cierre sin justificación, inventar locates ni ignorar costes. Reporta cobertura, calidad y procedencia de datos.

## Roles reutilizables
Usa las definiciones de .claude/agents cuando aporte valor; los revisores no deben aprobar sus propios cambios. Skills en .claude/skills son workflows locales, no integraciones con brokers. No usar agentes para eludir permisos. Los comandos de skills no ejecutan por sí mismos ninguna orden.

## Fuentes de verdad
docs/requirements.md; docs/trading-rules.md; docs/security.md; docs/architecture.md; docs/validation.md; docs/backlog/; docs/decisions/; config/. Si difieren, detén implementación y resuelve con usuario. Los defaults son hipótesis para simulación, no asesoramiento financiero.
