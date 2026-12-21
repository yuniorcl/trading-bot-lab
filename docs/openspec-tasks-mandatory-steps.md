# OpenSpec tasks: pasos obligatorios

Adaptado de trading-assistant para un laboratorio Python sin base de datos, sin API HTTP y sin frontend en las primeras fases. Aplica al crear o actualizar `tasks.md` (`/opsx:ff`, `/opsx:continue`) y al implementarlo (`/opsx:apply`).

## 1. Antes de escribir tasks.md
Leer `openspec/config.yaml`, `CLAUDE.md`, la fase correspondiente en `docs/backlog/` y `tasks/lessons.md`.

## 2. Estructura obligatoria

| Paso | Contenido | Obligatorio |
|---|---|---|
| 0 | Crear rama `feature/<change-name>` desde `main` y verificarla | Siempre, primer paso |
| 1..N | Pares TDD: test que falla → implementación mínima → refactor | Siempre |
| N+1 | Revisar y actualizar tests existentes afectados | Siempre |
| N+2 | Verificación de calidad y **informe** (ver §3) — **lo ejecuta el agente** | Siempre |
| N+3 | Verificación de reproducibilidad (misma entrada → mismo hash/resultado) | Si el change produce datasets, runs o reportes |
| N+4 | Actualizar documentación técnica y `docs/status.md` (PASS/FAIL/BLOCKED) | Siempre |

Marcar los pasos obligatorios con `(MANDATORY)` y los que ejecuta el agente con `AGENT MUST EXECUTE`.

## 3. Paso N+2 — calidad e informe

El agente ejecuta y registra, sin delegar en el usuario:

```bash
make sync    # solo si cambian dependencias (servicio `lab`, con red)
make check   # en contenedor: ruff check src tests, ruff format --check src tests, mypy src tests, pytest (servicio `test` sin red)
```

Nunca se ejecutan herramientas del proyecto en el host: todo pasa por `make` y el contenedor.

- Primero los tests del módulo cambiado y después la suite completa.
- Confirmar que la suite no usa la red (el guard de `tests/conftest.py` sigue activo y no se ha desactivado ningún test para que pase).
- Guardar el informe en `openspec/changes/<change-name>/reports/YYYY-MM-DD-quality-verification.md`.

```markdown
# Quality verification — <change-name>
- Date: YYYY-MM-DD
## Commands executed
- `<command>` → <exit code, summary>
## Results
- ruff: pass/fail · mypy: pass/fail (N errors) · pytest: X passed, Y failed, Z skipped
- Network guard active: yes/no
## Reproducibility (if applicable)
- Input hash / output hash, run twice: equal yes/no
## Outcome
- PASS / FAIL / BLOCKED — blocking issues: <none | list>
```

Una tarea solo se marca `[x]` cuando su verificación se ha ejecutado de verdad. Nunca se marca PASS por suposición.

## 4. Prohibido en tasks.md
- Tareas que conecten con brokers o datos online sin aprobación explícita de fase y acción.
- Pasos que pidan credenciales, que las impriman o que usen endpoints live.
- `git commit` / `git push`: el agente pregunta antes de cada commit o push.

## 5. Ejemplo

```markdown
## 0. Setup (MANDATORY - FIRST STEP)
- [ ] 0.1 Create branch `feature/bootstrap-project` from main and verify it

## 1. Config loading (TDD)
- [ ] 1.1 Write failing test `test_should_reject_environment_when_value_is_live`
- [ ] 1.2 Implement minimal Environment enum and validation
...
## 6. Review existing tests (MANDATORY)
## 7. Quality verification and report (MANDATORY - AGENT MUST EXECUTE)
- [ ] 7.1 Run ruff, mypy and pytest; confirm the network guard is active
- [ ] 7.2 Write `reports/YYYY-MM-DD-quality-verification.md`
## 8. Update docs/status.md (MANDATORY)
```
