# Verificación de calidad — historical-store

Fecha: 2026-12-21 · Rama: `feature/historical-store` · Contenedor podman (python 3.12, uv 0.14.0); nada instalado en el host.

## Dependencia
`uv add duckdb` en el servicio `lab` (red, aprobado con el change): duckdb 2.0.1 en `pyproject.toml` y `uv.lock`. Sin pyarrow.

## Spike (tarea 1.2), contenedor sin red
- Escribir dos veces las mismas filas a Parquet con `threads=1`: `bytes identical: True` (sha 9741de87b00a…).
- `DECIMAL(20,8)` y `TIMESTAMPTZ` vuelven como `Decimal` y `datetime` UTC; valores iguales (`0.00001000`, `5.65270000` con padding de escala).
- Hallazgo: DuckDB **redondea en silencio** `1.123456789` a `1.12345679`. Por eso la escala se valida en Python antes de escribir (`_require_representable`), no se delega en DuckDB.
- Hallazgo en implementación: DuckDB devuelve su propio `tzinfo` UTC; se normaliza a `datetime.UTC` porque `MarketBar` lo exige (test rojo → verde).

## Comandos y resultados

| Comando | Resultado |
|---|---|
| `make lint` | All checks passed! (S608 resuelto usando la API relacional de DuckDB en vez de SQL con rutas interpoladas; RUF043 con patrón raw) |
| `make format-check` | 51 files already formatted |
| `make typecheck` | Success: no issues found in 51 source files |
| `make test` (sin red) | 202 passed (174 previos + 28 nuevos) |

## Ciclo TDD

| Bloque | Rojo | Verde |
|---|---|---|
| 2 Agregación | ImportError | 185 passed |
| 3 Ingesta y particiones | ImportError; luego 1 failed (tzinfo de DuckDB) | 191 passed |
| 4–5 Inmutabilidad y carga | pasaron al primer intento (la escritura en dos fases y `load_bars` ya existían por el bloque 3) | 198 passed |
| 6 CLI | ImportError | 202 passed |

Como los bloques 4–5 nacieron en verde, se verificó que no son ruido con dos mutaciones manuales:
1. Tratar una partición distinta como «unchanged» → `test_should_refuse_whole_ingest_when_existing_partition_differs` FAILED (DID NOT RAISE).
2. Saltar la verificación de hash → `test_should_refuse_loading_when_partition_was_modified` FAILED.
Código restaurado: 198 passed.

## Datos reales y reproducibilidad (6.2, 8.2)

```
make store-bars CSV=data/canonical/csbr-2026-12-18/csbr-2026-12-18.csv STORE=data/store        # 1 new
make store-bars CSV=... STORE=data/store                                                       # 0 new, 1 unchanged
make store-bars CSV=... STORE=data/store-check                                                 # 1 new
bars.parquet   013bb08c22774235 (data/store)  = 013bb08c22774235 (data/store-check)
manifest.json  e1881cdb96fdc2d3 (data/store)  = e1881cdb96fdc2d3 (data/store-check)
```
Lectura `load_bars(CSBR, 1m, SIP, 2026-12-18..2026-12-21)`: 14 velas, iguales a las importadas; día sin partición: 2026-12-21; huella 6759e65a59541aa7…. Agregación 5m (`data_end` 2026-12-19T01:00Z): 13 velas, p. ej. 14:30–14:35 O 6.49 H 6.49 L 5.89 C 5.89 V 835, disponible 14:35.

## Trazabilidad
Los 14 escenarios de `bar-store` y `bar-aggregation` tienen test en `test_store.py`, `test_aggregation.py` y `test_store_cli.py`. Sin mocks; DuckDB y Parquet reales en `tmp_path`.

## Verify (`/opsx:verify`)

- Completitud: todas las tareas; 5 + 1 requisitos y 14 escenarios con test.
- WARNING corregido: `feed` (solo «no vacío» en `MarketBar`) y `symbol` se usan como nombres de carpeta; un CSV con `feed=../../x` escribía fuera del store, y `load_bars` aceptaba rutas manipuladas. `PartitionKey` valida ahora `feed` (`[A-Z0-9][A-Z0-9_-]*`) y `symbol` (patrón de `MarketBar`). Rojo: 5 failed / 202 passed. Verde: `make check` OK, 207 passed.
- SUGGESTION (no aplicada): si el proceso muere a mitad de mover particiones nuevas, puede quedar parte movida y un `.staging-*`; con un único escritor y sin conflicto, reingestar completa el resto como `unchanged`/`new`.

## Resultado
PASS.
