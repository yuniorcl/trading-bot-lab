# Fase 01 — Data Center

**Objetivo:** Importación determinista de CSV antes de cualquier API.

**Estado:** PASS — cerrada 2026-12-21 con aprobación del usuario. El detalle (requisitos, diseño y tareas) vive en cada change de `openspec/changes/`.

## Changes OpenSpec previstos
| Change | Alcance | Estado |
|---|---|---|
| `market-bar-contract` | Contrato Bar (UTC, available_at, OHLCV Decimal), calendario ET con DST, fixtures sintéticos etiquetados | ARCHIVED |
| `csv-import-validation` | Importador y validador del CSV canónico del lab, cuarentena, reporte de cobertura y gaps | ARCHIVED |
| `alpaca-historical-bars` | Descarga de velas 1m de Alpaca Market Data (raw inmutable + CSV canónico), feed declarado; tests con respuestas simuladas (ADR-010) | ARCHIVED |
| `historical-store` | Parquet raw/normalizado, manifest con hash, agregación 5m sin vela parcial, DuckDB de solo lectura | ARCHIVED |
| `watchlist-universe` | Watchlist point-in-time con timestamp de selección | ARCHIVED |

Los nombres son orientativos; se confirman al crear cada change con `/opsx:new`.

## Trazabilidad con el backlog original (v0.1)
- T1.1 Contrato Bar y fixtures (UTC/ET, DST, sin lookahead).
- T1.2 Importador y validador CSV.
- T1.3 Parquet, DuckDB, manifest y agregación 5m.
- T1.4 Históricos Alpaca — aprobado por el usuario el 2026-12-21 (ADR-010), change `alpaca-historical-bars`.
- T1.5 Watchlist y universo point-in-time; no inventar float.

## Cierre de fase
- [x] Changes de la fase aprobados, implementados, verificados (`/opsx:verify`) y archivados.
- [x] Informes de calidad con evidencia real en cada change; ruff, mypy y pytest en verde.
- [x] Sin secretos, red no autorizada, adaptador live ni cambios fuera de alcance.
- [x] `docs/status.md` y ADR actualizados; el usuario aprueba el cierre o pide correcciones.
- [x] No iniciar la fase siguiente sin nuevo permiso.

Evidencia del cierre (2026-12-21): 5 changes archivados, cada uno con informe en Git y resultado PASS; `make check` en main: ruff OK, mypy strict OK, 242 passed sin red; `git grep` sin valores de claves, `.env` no versionado, ningún código de órdenes ni de cuenta (el único host en `src/` es `https://data.alpaca.markets`, de solo datos); ADR-009 y ADR-010 aceptados. Fase 2 no iniciada.

Pendientes conocidos para fases siguientes: el guard de sockets no cubre subprocesos (fase 5); BOM de Excel en los CSV (sugerencia de verify, change propio); cobertura del calendario hasta 2027-12-21.

Si un criterio no se cumple, registrar FAIL o BLOCKED con causa, alternativa y evidencia; nunca PASS por suposición.
