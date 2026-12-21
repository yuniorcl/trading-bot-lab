# Verificación de calidad — watchlist-universe

Fecha: 2026-12-21 · Rama: `feature/watchlist-universe` · Contenedor podman (python 3.12, uv 0.14.0). Sin dependencias nuevas.

## Comandos y resultados

| Comando | Resultado |
|---|---|
| `make lint` | All checks passed! (E501 y RUF043 en tests corregidos) |
| `make format-check` | 55 files already formatted |
| `make typecheck` (mypy strict) | Success: no issues found in 55 source files |
| `make test` (sin red) | 242 passed (207 previos + 35 nuevos, contando parametrizaciones) |

## Ciclo TDD

| Bloque | Rojo | Verde |
|---|---|---|
| 1 Carga y validación | ImportError (`watchlist`) | 230 passed |
| 2 Elegibilidad | 9 failed | 239 passed |
| 3 CLI | ImportError (`watchlist_cli`) | 242 passed |

## Comprobación con ejemplos sintéticos (3.2)
Archivos etiquetados `SYNTHETIC` en `data/watchlists/` (fuera de Git); no se inventó cuándo seleccionó el usuario un símbolo real.

```
make check-watchlist FILE=data/watchlists/example-synthetic.csv
example-synthetic.csv: 2 entries, 1 trading days, 2 symbols, 1 with known float; sha256 bac7d00e…
make check-watchlist FILE=data/watchlists/example-hindsight.csv      # exit 1
  line 2: hindsight: selected at 2026-12-21T15:00:00+00:00, after the 2026-12-18 session ended (2026-12-19T01:00:00+00:00)
  line 3: float_as_of 2026-12-20 is in the future for trading day 2026-12-18 (lookahead)
```

## Trazabilidad
Los 11 escenarios del spec `watchlist` tienen test en `test_watchlist.py` y `test_watchlist_cli.py`, sin mocks y con el calendario XNYS real.

## Verify (`/opsx:verify`)

- Completitud: 9/9 tareas; 5 requisitos y 11 escenarios con test. Sin divergencias con spec ni design.
- SUGGESTION (no aplicada): un CSV guardado desde Excel como «CSV UTF-8» lleva BOM y se rechaza con «header must be exactly» aunque la cabecera parezca idéntica (comprobado con `make check-watchlist`). Es fail closed, pero el mensaje confunde. Propuesta: aceptar BOM (`utf-8-sig`) o nombrarlo en el error, en watchlist y en `bar-csv/1` a la vez, en un change propio.

## Resultado
PASS.
