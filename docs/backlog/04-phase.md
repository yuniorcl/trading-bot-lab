# Fase 04 — Market Replay y UI de lectura

**Objetivo:** Reproducir historia vela a vela y una primera UI Streamlit de solo lectura.

**Estado:** PASS, cerrada el 2026-12-22 (aprobada por el usuario el 2026-12-22). El detalle (requisitos, diseño y tareas) vive en cada change de `openspec/changes/`.

## Changes OpenSpec previstos
| Change | Alcance | Estado |
|---|---|---|
| `market-replay` | Reloj controlable (pausa/avance/hasta instante), misma secuencia que el backtest, entradas manuales simuladas locales | ARCHIVED |
| `dashboard-readonly` | Streamlit con etiqueta SIMULACIÓN: runs, supuestos, comparación, gráfico 1m/5m con señal/orden/fill | ARCHIVED |

Los nombres son orientativos; se confirman al crear cada change con `/opsx:new`.

## Trazabilidad con el backlog original (v0.1)
- T4.1 Reloj y replay.
- T4.2 Chart con anotaciones.
- T4.3 Entrada/salida manual local y escenarios de fallo.
- T3.5 Pantalla de backtest y comparación.
- T0.4 (parcial) UI mínima con etiqueta SIMULACIÓN.

## Cierre de fase
- [x] Changes de la fase aprobados, implementados, verificados (`/opsx:verify`) y archivados: los 2.
- [x] Informes de calidad con evidencia real en cada change. En `main`: ruff OK, mypy strict OK (135 archivos), pytest 869 passed, `openspec validate --specs --strict` 27/27.
- [x] Sin secretos (comprobado antes de cada commit) ni adaptador live. La única red de la fase fue la instalación aprobada de streamlit 1.69.0 y plotly 7.2.0 en el contenedor. El servicio `ui` publica solo en 127.0.0.1, tiene los montajes en solo lectura y no recibe `.env`.
- [x] `docs/status.md` actualizado; sin ADR nuevos en la fase. El usuario aprueba el cierre el 2026-12-22.
- [x] No se inicia la fase 5 sin nuevo permiso.

**Qué entrega:**
- `make replay`: avanzar vela a vela con el bot, entrar y cerrar a mano (simulado) y guardar el informe.
- `make ui`: la aplicación web de solo lectura en http://localhost:8501, con las ejecuciones, el gráfico de 1m/5m de lo que hizo el bot y lo que hiciste tú, la equity y la comparación.

**Pendientes que se heredan (no hechos en la fase 4):**
- Guardar en el manifiesto el universo de símbolos y días de cada ejecución, para que el dashboard muestre el gráfico aunque no haya órdenes.
- La UI lee informes, no el estado vivo del motor; los comandos y snapshots en vivo llegan con el IPC de la fase 5.
- Sin autenticación en la UI: solo uso local.
- Siguen abiertos los pendientes de la fase 3: datos de días completos, eventos corporativos, `max_drawdown_budget`, desglose del locate y costes no certificados.

Si un criterio no se cumple, registrar FAIL o BLOCKED con causa, alternativa y evidencia; nunca PASS por suposición.
