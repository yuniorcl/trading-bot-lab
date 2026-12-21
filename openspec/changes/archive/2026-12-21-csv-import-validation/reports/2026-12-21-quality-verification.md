# Verificación de calidad — csv-import-validation

Fecha: 2026-12-21 · Rama: `feature/csv-import-validation` · Entorno: contenedor podman (`localhost/trading-bot-lab:dev`, python 3.12, uv 0.14.0); nada instalado en el host. Sin dependencias nuevas (solo stdlib: csv, hashlib, json, decimal, argparse).

## Comandos y resultados

| Comando | Resultado |
|---|---|
| `make lint` (ruff check src tests) | All checks passed! |
| `make format-check` | 34 files already formatted (antes: 3 archivos de test reformateados con `make format`) |
| `make typecheck` (mypy strict) | Success: no issues found in 34 source files |
| `make test` (pytest, servicio `test` sin red) | 116 passed in 1.13s (75 previos + 41 nuevos, contando parametrizaciones) |
| Red en el contenedor `test` | `socket.gaierror: [Errno -3] Temporary failure in name resolution` |
| Guard de red en tests | fixture `autouse` en `tests/conftest.py` activa |

## Ciclo TDD (rojo → verde)

| Bloque | Rojo | Verde |
|---|---|---|
| 2 Validación de archivo | ImportError (módulo inexistente) | 82 passed |
| 3 Parseo y cuarentena | 11 failed | 94 passed |
| 4 Duplicados, sesiones, orden (+ volumen con dígitos Unicode `1²`) | 8 failed | 102 passed |
| 5 Cobertura | ImportError (`coverage`) | 109 passed |
| 6–7 Determinismo, archivos, CLI | ImportError (`__main__`) | 116 passed |

Nota honesta: `test_should_shift_availability_when_delay_is_given` pasó en el primer intento del bloque 3 porque el cálculo de `available_at` ya entró, mínimo, en el bloque 2.

## Reproducibilidad (tarea 9.2)

Archivo sintético (`data/samples/synthetic-test-2026-03-06.csv`, ignorado por Git): 388 velas TEST 1m del 2026-03-06 con hueco 10:00–10:02 ET, un duplicado exacto y una fila rota.

```
make import-csv FILE=data/samples/synthetic-test-2026-03-06.csv OUT=reports/import-run-1   # exit 2
make import-csv FILE=data/samples/synthetic-test-2026-03-06.csv OUT=reports/import-run-2
shasum -a 256 reports/import-run-{1,2}/report.json
5810a351b02266eecab81ed807b72df38516ab0619d6bcb48f7cdbf9bab82a19  reports/import-run-1/report.json
5810a351b02266eecab81ed807b72df38516ab0619d6bcb48f7cdbf9bab82a19  reports/import-run-2/report.json
```

Contenido verificado: rows_read 390, bars_imported 388, rows_quarantined 2 (línea 390 `duplicate`, línea 391 `expected 9 columns, got 3`), regular 388/390, un gap `[15:00, 15:02)` UTC, feeds `["SYNTHETIC"]`.

## Trazabilidad escenario → test

Los 27 escenarios de `bar-csv-import` y `data-coverage-report` tienen al menos un test en `tests/unit/market_data/test_csv_import.py`, `test_coverage.py` y `test_report_io.py`. Ningún test usa mocks: todos leen archivos reales en `tmp_path` y el calendario XNYS real (instancia de sesión compartida en `tests/unit/market_data/conftest.py`).

## Desviaciones respecto al design

- El timeframe del archivo se toma solo de las filas con 9 columnas; un timeframe no soportado en todas ellas rechaza el archivo (antes de esto, cada fila lo quarantinaba). Coherente con "un solo timeframe por archivo".
- `--availability-delay-seconds` se parsea como Decimal y se convierte a microsegundos enteros (sin float); valores negativos o no finitos se rechazan.

## Verify (`/opsx:verify`)

- WARNING corregido: `Decimal()` aceptaba precios que no son decimales simples (`2_10` se leía como 210, `2.2E+0`, `+2.10`, ` 2.25`), contra el requisito "Prices are plain decimal strings". Rojo: 4 failed / 116 passed. Verde tras validar con `[0-9]+(\.[0-9]+)?`: `make check` OK, 120 passed. Design D3 alineado.
- SUGGESTION (no aplicada): el CLI deja escapar `FileNotFoundError` / `FileExistsError` como traza (exit 1). Mejorar el mensaje cuando haya un consumidor real del CLI.
- SUGGESTION (no aplicada): las líneas vacías se ignoran sin contarse; `raw` de una fila con campos multilínea entrecomillados muestra solo su última línea física. Ninguna de las dos aparece en el formato canónico.

## Resultado
PASS. Sin datos reales todavía: el primer CSV real llegará con `alpaca-historical-bars`.
