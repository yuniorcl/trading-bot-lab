# Estado
Fecha: 2026-12-21. Versión de especificación: 0.2 (OpenSpec + roadmap «backtest primero», ADR-009).

| Fase | Estado | Evidencia |
|---|---|---|
| 0 | PASS — cerrada 2026-12-21 | Change archivado `openspec/changes/archive/2026-12-21-bootstrap-project/` (informe en `reports/`); specs `project-config` y `environment-guard` |
| 1 | PASS — cerrada 2026-12-21 | `market-bar-contract` archivado (PASS); `csv-import-validation` archivado (PASS); `alpaca-historical-bars` archivado (PASS, primera descarga real OK); `historical-store` archivado (PASS); `watchlist-universe` archivado (PASS) |
| 2 | IN_PROGRESS | `domain-core-models` archivado (PASS) |
| 3–8 | PENDING_APPROVAL | Índices en docs/backlog/; sin implementación |
| DAS SIM | OUT_OF_SCOPE_PENDING_REVIEW | Pendiente proveedor |
| Live | PROHIBIDO | No implementado |

Registro de sesión: al cerrar cada change, añadir fecha, change, commit, comandos y resultados (enlace al informe en `openspec/changes/<change>/reports/` o en el archivo), riesgos pendientes, decisiones del usuario y PASS/FAIL/BLOCKED. No confundir estado documental con sistema validado.

## Registro
- 2026-12-21 — Paquete GPT v0.1 importado como baseline. OpenSpec inicializado (CLI 1.4.1, esquema spec-driven). Roadmap reordenado (ADR-009). Sin código todavía.
- 2026-12-21 — Fase 0, change `bootstrap-project`, rama `feature/bootstrap-project` (sin commit todavía). Toolchain en contenedor (podman, python:3.12-slim, uv 0.14.0); nada instalado en el host. `make check`: ruff OK, mypy strict OK, pytest 25 passed, tests sin red (guard + `network_mode: none`). Resultado: PASS. Riesgos pendientes: el guard de sockets no cubre subprocesos (revisar en fase 5). Decisión del usuario: toolchain solo en contenedor.
- 2026-12-21 — `/opsx:verify` sin issues críticos (3 diferencias menores de design.md alineadas con el código). `/opsx:archive`: specs `project-config` y `environment-guard` creadas en `openspec/specs/`. Fase 0 cerrada con aprobación del usuario.
- 2026-12-21 — Fase 1, change `market-bar-contract`, rama `feature/market-bar-contract`. Dependencias aprobadas: exchange-calendars 4.13.4 + tzdata 2026.6 (solo contenedor). `make check`: ruff OK, mypy strict OK, pytest 72 passed, sin red. PASS. Limitación: cobertura del calendario 2018-01-02..2027-12-21.
- 2026-12-21 — `/opsx:verify` de `market-bar-contract`: 1 warning corregido (timeframe de texto → InvalidBarError), 75 passed. Archivado; specs `market-bar` y `market-calendar` en `openspec/specs/`.
- 2026-12-21 — ADR-010 aceptado: Alpaca Market Data como primera fuente real (solo descarga, histórico SIP en plan Basic), CSV canónico propio. Change `csv-import-validation`, rama `feature/csv-import-validation`: importador `bar-csv/1`, cuarentena, cobertura y huecos por día, CLI `make import-csv`. `make check`: ruff OK, mypy strict OK, pytest 116 passed, sin red. Reproducibilidad: mismo SHA-256 de `report.json` en dos ejecuciones. PASS.
- 2026-12-21 — `/opsx:verify` de `csv-import-validation`: 1 warning corregido (precios no decimales simples, p. ej. `2_10` → 210, ahora a cuarentena), 120 passed. Archivado; specs `bar-csv-import` y `data-coverage-report` en `openspec/specs/`.
- 2026-12-21 — Change `alpaca-historical-bars`, rama `feature/alpaca-historical-bars`: descarga paginada (`feed=sip`, `adjustment=raw`, `asof=-`), raw inmutable + manifiesto, conversión exacta a `bar-csv/1` y validación. `make check`: ruff OK, mypy strict OK, pytest 168 passed, sin red. Reproducibilidad OK (CSV y report idénticos). Primera descarga real BLOCKED: falta `.env` del usuario.
- 2026-12-21 — Primera descarga real aprobada por el usuario: CSBR 2026-12-18, SIP, 1 página `complete`; 14 velas (13/390 regulares, 377 min sin operaciones), 0 en cuarentena. Sin claves en las salidas.
- 2026-12-21 — `/opsx:verify` de `alpaca-historical-bars`: 1 warning corregido (cortes de conexión durante la lectura no se reintentaban), 174 passed. Archivado; specs `alpaca-bar-download` y `alpaca-bar-conversion` en `openspec/specs/`.
- 2026-12-21 — Change `historical-store`, rama `feature/historical-store`. Dependencia aprobada: duckdb 2.0.1 (solo contenedor). Store Parquet por feed/timeframe/símbolo/día con manifiesto, inmutable, lectura verificada con huella; agregación 5m sin vela parcial. `make check`: ruff OK, mypy strict OK, pytest 202 passed. CSBR 2026-12-18 guardado y releído idéntico; reingesta sin cambios; dos stores con bytes idénticos. PASS.
- 2026-12-21 — `/opsx:verify` de `historical-store`: 1 warning corregido (feed/symbol como rutas permitían escribir fuera del store), 207 passed. Archivado; specs `bar-store` y `bar-aggregation` en `openspec/specs/`.
- 2026-12-21 — Change `watchlist-universe`, rama `feature/watchlist-universe`: watchlist `watchlist/1` con hora de selección, rechazo de selección retrospectiva y float futuro, elegibilidad point-in-time, hash. `make check`: ruff OK, mypy strict OK, pytest 242 passed. PASS.
- 2026-12-21 — `/opsx:verify` de `watchlist-universe`: sin issues críticos ni warnings; 1 sugerencia (BOM de Excel). Archivado; spec `watchlist` en `openspec/specs/`. Los 5 changes previstos de la fase 1 están archivados; cierre de fase pendiente de aprobación del usuario.
- 2026-12-21 — Cierre de la fase 1 aprobado por el usuario. Criterios de `docs/backlog/01-phase.md` comprobados con evidencia (5 informes PASS en Git, 242 passed, sin secretos ni código live, ADR-009/010 aceptados). Fase 1: PASS. La fase 2 requiere nuevo permiso.
- 2026-12-21 — Fase 2 aprobada por el usuario. Change `domain-core-models`, rama `feature/domain-core-models`: intents, decisión de riesgo, ciclo de vida de la orden con fills, reloj virtual y cola de eventos. Revisión de desvío frente a requirements: se añade el origen del intent (NFR03); queda pendiente el ajuste por eventos corporativos (FR02), propuesto para la fase 3. Sin dependencias nuevas. `make check`: ruff OK, mypy strict OK, pytest 387 passed. PASS.
- 2026-12-21 — `/opsx:verify` de `domain-core-models`: 1 warning corregido (construir `Order` directamente saltaba las invariantes; la orden guarda su `RiskDecision` y valida al construirse) y 1 sugerencia aplicada (evidencia inmutable). 400 passed. Archivado; specs `trading-intents`, `order-lifecycle` y `virtual-clock` en `openspec/specs/`.
