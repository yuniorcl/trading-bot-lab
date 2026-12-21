# Trading Bot Lab
**Paquete de arranque v0.1 · 21/12/2026 · Solo investigación y simulación**

Laboratorio local e independiente para investigar, probar y validar estrategias intradía en small caps estadounidenses. No es un broker, ni un motor implementado, ni un producto listo para operar. No requiere Trading Assistant.

## Arranque con Claude Code

1. Descomprime el ZIP en una carpeta nueva y abre una terminal en `trading-bot-lab/`.
2. Inicializa Git con `git init` si no existe un repositorio. Revisa los archivos antes de hacer commit.
3. Ejecuta `claude` (requiere tener Claude Code instalado); selecciona modo Plan. No habilites la omisión de permisos.
4. Envía: «Lee CLAUDE.md y prompts/00-kickoff.md. Sigue ese prompt y no modifiques archivos hasta mi aprobación».
5. Revisa y aprueba únicamente la fase 0. Tras cada fase, revisa pruebas, cambios y criterios de aceptación antes de aprobar la siguiente.

No hay dependencias instaladas ni comandos de ejecución del bot en esta versión. Los YAML son contratos de configuración propuestos, no controles activos. No introduzcas credenciales todavía.

## Lectura recomendada

| Archivo | Contenido |
|---|---|
| CLAUDE.md | Instrucciones permanentes y límites |
| docs/requirements.md | Alcance, historias y requisitos |
| docs/architecture.md | Diseño y contratos |
| docs/trading-rules.md | Hipótesis de riesgo, modos y reglas |
| docs/data-and-execution.md | Calidad de datos y realismo |
| docs/validation.md | Protocolo de investigación y validación |
| docs/security.md | Seguridad, bloqueo de real y recuperación |
| docs/roadmap.md | Fases y dependencias |
| docs/backlog/ | Trabajo y aceptación por fase |
| docs/decisions/ | ADR iniciales |
| docs/operations.md | Operación simulada y pruebas de fallos |
| docs/references.md | Documentación de proveedores y asuntos pendientes |
| config/ | Parámetros iniciales, no validados |
| .claude/ | Agentes y skills del proyecto |
| prompts/ | Arranque, ejecución de fase y revisión |

## Camino mínimo útil

CSV histórico → reglas reproducibles → backtest → replay (primero con velas) → paper Alpaca → simulación DAS (futura, autorización necesaria). TradingView se usa como laboratorio visual externo. La UI Streamlit se añade sin asumir el control del proceso del motor.

## Estado

- [x] Especificación y paquete de planificación.
- [ ] Fase 0 aprobada e implementada.
- [ ] Motor y estrategias implementados.
- [ ] Conexión Paper autorizada y probada.
- [ ] Validación estadística.
- [ ] Simulación DAS verificada.
- [ ] Producción: fuera de alcance de este proyecto inicial.

Las hipótesis de rentabilidad y costes no están probadas. El riesgo al stop no es un límite garantizado de pérdida.
