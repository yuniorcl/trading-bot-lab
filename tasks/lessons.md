# Lecciones aprendidas

Formato: fecha — patrón que falló — regla que lo previene.

- 2026-12-21 — Propuse instalar uv y Python 3.12 en el Mac con Homebrew. — Nunca instalar herramientas ni dependencias en el host: todo el toolchain va en contenedor (podman/Docker vía `make`), siguiendo el patrón de Trading Assistant. Antes de proponer una instalación, comprobar cómo lo resuelve trading-assistant.

## 2026-12-21 — Evidencia ignorada por Git sin darme cuenta
- Patrón: el `.gitignore` tenía `reports/` sin anclar, que también ignoraba `openspec/changes/**/reports/`. Los informes de calidad de tres changes archivados nunca llegaron a Git, y di por hecho que estaban commiteados.
- Regla: antes de declarar un informe o una evidencia como entregados, comprobar `git ls-files <ruta>` (o `git check-ignore -v`). Los patrones de directorios de salida en `.gitignore` se anclan a la raíz (`/reports/`).
- Relacionado: revisar siempre `git status` completo antes de un commit; un archivo versionado como `.env.example` nunca debe llevar valores.
