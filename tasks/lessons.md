# Lecciones aprendidas

Formato: fecha — patrón que falló — regla que lo previene.

- 2026-12-21 — Propuse instalar uv y Python 3.12 en el Mac con Homebrew. — Nunca instalar herramientas ni dependencias en el host: todo el toolchain va en contenedor (podman/Docker vía `make`), siguiendo el patrón de Trading Assistant. Antes de proponer una instalación, comprobar cómo lo resuelve trading-assistant.
