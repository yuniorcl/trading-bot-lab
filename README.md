# Trading Bot Lab
**v0.2 · 21/12/2026 · Solo investigación y simulación**

Laboratorio local e independiente para investigar, probar y validar estrategias intradía en small caps estadounidenses. No es un broker, ni un motor implementado, ni un producto listo para operar. No requiere Trading Assistant.

## Arranque

Requisitos en el host: solo podman (o Docker), Claude Code y el CLI de OpenSpec. Python 3.12, uv y las dependencias viven en el contenedor, igual que en Trading Assistant.

```bash
make build      # imagen python:3.12-slim + uv (disponible desde la fase 0)
make sync       # instala dependencias en el volumen del contenedor
make check      # ruff + mypy + pytest (tests en un contenedor sin red)
make CONTAINER=docker check   # si usas Docker en lugar de podman
make import-csv FILE=data/... OUT=reports/...   # valida un CSV canónico de velas (sin red)
make fetch-bars SYMBOLS=... START=...Z END=...Z OUT=data/raw/alpaca/...   # descarga Alpaca (red + .env)
make convert-bars RAW=data/raw/alpaca/... OUT=data/canonical/...         # raw -> CSV canónico + informe
make store-bars CSV=data/canonical/.../....csv                           # CSV canónico -> store Parquet (sin red)
make check-watchlist FILE=data/watchlists/....csv                        # valida una watchlist point-in-time (sin red)
```

El formato del CSV canónico está en `docs/data-and-execution.md`.

## Flujo de trabajo (OpenSpec)

Cada fase del roadmap se ejecuta como uno o varios changes de OpenSpec (ADR-009):

1. `/opsx:new <change>` o `/opsx:ff <change>` → proposal, specs, design y tasks. Revisión y aprobación del usuario.
2. `/opsx:apply` → implementación con TDD siguiendo `docs/openspec-tasks-mandatory-steps.md`.
3. `/opsx:verify` → comprobar que el código cumple los artefactos; informe en el change.
4. `/opsx:archive` → las specs pasan a `openspec/specs/` y se actualiza `docs/status.md`.

No se avanza de fase sin aprobación explícita. No se introducen credenciales antes de la fase 6.

## Lectura recomendada

| Archivo | Contenido |
|---|---|
| CLAUDE.md | Instrucciones permanentes y límites |
| openspec/ | Specs implementadas y changes en curso (fuente de verdad del comportamiento) |
| docs/requirements.md | Alcance, historias y requisitos |
| docs/architecture.md | Diseño y contratos |
| docs/trading-rules.md | Hipótesis de riesgo, modos y reglas |
| docs/data-and-execution.md | Calidad de datos y realismo |
| docs/validation.md | Protocolo de investigación y validación |
| docs/security.md | Seguridad, bloqueo de real y recuperación |
| docs/roadmap.md | Fases y dependencias |
| docs/backlog/ | Índice de changes previstos y cierre por fase |
| docs/openspec-tasks-mandatory-steps.md | Pasos obligatorios de cada tasks.md |
| docs/decisions/ | ADR iniciales |
| docs/operations.md | Operación simulada y pruebas de fallos |
| docs/references.md | Documentación de proveedores y asuntos pendientes |
| config/ | Parámetros iniciales, no validados |
| .claude/ | Agentes y skills del proyecto |
| prompts/ | Prompts de revisión y ejecución de fase |
| tasks/lessons.md | Lecciones aprendidas tras correcciones |

## Camino mínimo útil

CSV histórico → reglas reproducibles → backtest → replay (primero con velas) → hardening → paper Alpaca → simulación DAS (futura, autorización necesaria). TradingView se usa como laboratorio visual externo. La UI Streamlit se añade sin asumir el control del proceso del motor.

## Estado

- [x] Especificación y paquete de planificación.
- [ ] Fase 0 aprobada e implementada.
- [ ] Motor y estrategias implementados.
- [ ] Conexión Paper autorizada y probada.
- [ ] Validación estadística.
- [ ] Simulación DAS verificada.
- [ ] Producción: fuera de alcance de este proyecto inicial.

Las hipótesis de rentabilidad y costes no están probadas. El riesgo al stop no es un límite garantizado de pérdida.
