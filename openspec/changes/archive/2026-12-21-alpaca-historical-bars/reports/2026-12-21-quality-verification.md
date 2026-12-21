# Verificación de calidad — alpaca-historical-bars

Fecha: 2026-12-21 · Rama: `feature/alpaca-historical-bars` · Entorno: contenedor podman (python 3.12, uv 0.14.0); nada instalado en el host. Sin dependencias nuevas (HTTP con `urllib.request`).

## Fuente consultada
Referencia oficial `GET /v2/stocks/bars` (`docs.alpaca.markets/us/reference/stockbars`, OpenAPI actualizada el 2026-12-14) y «About Market Data API» (planes). Hechos usados en el diseño: parámetros y valores por defecto (`feed=sip`, `adjustment=raw`, `asof`=hoy), `limit` ≤ 10 000 total, esquema de vela (`t,o,h,l,c,v,n,vw`), códigos 400/401/403/429/500 y cabeceras `X-RateLimit-*`.

## Comandos y resultados

| Comando | Resultado |
|---|---|
| `make lint` | All checks passed! (4 avisos S105/S106 en tests eran falsos positivos: centinelas ficticios y tokens de paginación; `noqa` puntual con motivo, sin desactivar la regla) |
| `make format-check` | 45 files already formatted |
| `make typecheck` (mypy strict) | Success: no issues found in 45 source files (1 error de tipos en el fixture `status(**headers)` corregido) |
| `make test` (sin red) | 168 passed in 1.22s (120 previos + 48 nuevos) |
| `make fetch-bars` sin `.env` | `.env missing: copy .env.example and fill the Alpaca data keys`, exit 1, ningún directorio creado |

## Ciclo TDD

| Bloque | Rojo | Verde |
|---|---|---|
| 2 Credenciales y peticiones | ImportError (`client`) | 130 passed |
| 2b `start`/`end` con fracción de segundo (truncado silencioso detectado al revisar) | caso añadido | verde junto al bloque 3 |
| 3 Paginación, errores, raw | ImportError (`download`) | 148 passed |
| 4 Conversión | ImportError (`convert`) | 162 passed |
| 5 CLI | ImportError (`__main__`) | 168 passed |

## Reproducibilidad (7.2)
Descarga grabada con respuestas ficticias (2 páginas, ABCD 2026-03-06, 387 velas regulares, hueco 10:30–10:33 ET), generada en el contenedor sin red en `data/raw/alpaca/fixture-abcd-2026-03-06` (fuera de Git).

```
make convert-bars RAW=data/raw/alpaca/fixture-abcd-2026-03-06 OUT=data/canonical/fixture-run-1   # 387 bars, 0 quarantined
make convert-bars RAW=data/raw/alpaca/fixture-abcd-2026-03-06 OUT=data/canonical/fixture-run-2
3c4571b2...acca09  fixture-run-1/fixture-abcd-2026-03-06.csv   (idéntico en run-2)
44006641...20c8   fixture-run-1/report.json                    (idéntico en run-2)
```
Informe: feeds `["SIP"]`, regular 387/390, gap `[15:30, 15:33)` UTC. Ningún valor centinela de credenciales en raw ni en salidas.

## Secretos
- Credenciales solo desde el entorno del servicio `fetch` (`env_file: .env`); `lab` y `test` no las reciben.
- `AlpacaCredentials` oculta valores en `repr`; los mensajes de error se redactan aunque el servidor los repita (test con cuerpo 401 que contiene los centinelas).
- Claude no ha leído ni creado `.env`.

## Primera descarga real (7.3)
Aprobada por el usuario el 2026-12-21 (CSBR, 2026-12-18). `.env` creado por el usuario; solo se comprobó que las dos variables existen y no están vacías, sin mostrar valores.

```
make fetch-bars SYMBOLS=CSBR START=2026-12-18T09:00:00Z END=2026-12-19T00:59:00Z OUT=data/raw/alpaca/csbr-2026-12-18
complete: 1 page(s) -> data/raw/alpaca/csbr-2026-12-18
make convert-bars RAW=data/raw/alpaca/csbr-2026-12-18 OUT=data/canonical/csbr-2026-12-18
csbr-2026-12-18.csv: 14 bars, 0 quarantined, 1 symbol-days
```
- Manifiesto: `complete`, parámetros `feed=sip`, `adjustment=raw`, `asof=-`, `timeframe=1Min`. El plan Basic aceptó SIP para esa fecha (sin 403).
- Cobertura 2026-12-18: premarket 0, regular 13/390, after-hours 1; 11 gaps, 377 minutos regulares sin vela (mayor: 101 min desde 16:53 UTC). Primera vela 14:30 UTC (O 6.49, C 5.89, V 835).
- Lectura: CSBR operó muy poco ese día; los minutos sin operaciones no tienen vela en Alpaca. Es un dato real de liquidez, no un fallo; el informe no lo rellena ni lo llama halt.
- SIP incluye precios con 4 decimales (p. ej. 5.6527, impresiones sub-penny); se conservan exactos.
- Búsqueda de los valores reales de las claves en raw y salidas: ninguna coincidencia.

## Verify (`/opsx:verify`)

- Completitud: 22/22 tareas; 9 requisitos y 18 escenarios con test.
- WARNING corregido: `UrllibTransport` solo convertía `URLError`/`TimeoutError` en `TransportError`; un corte durante la lectura (`http.client.RemoteDisconnected`, `IncompleteRead`, `ConnectionResetError`) escapaba sin reintento ni manifiesto, contra «5xx and network errors SHALL retry». Rojo: 3 failed / 171 passed (tests con `urlopen` sustituido, sin red). Verde capturando `OSError` y `http.client.HTTPException`: `make check` OK, 174 passed.
- SUGGESTION (no aplicada): el converter confía en las rutas `file` del manifiesto propio; si algún día se importan manifiestos ajenos, validar que no salgan del directorio raw.

## Resultado
PASS. Primera descarga real completada (CSBR 2026-12-18).
