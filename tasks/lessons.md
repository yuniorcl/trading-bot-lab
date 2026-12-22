# Lecciones aprendidas

Formato: fecha — patrón que falló — regla que lo previene.

- 2026-12-21 — Propuse instalar uv y Python 3.12 en el Mac con Homebrew. — Nunca instalar herramientas ni dependencias en el host: todo el toolchain va en contenedor (podman/Docker vía `make`), siguiendo el patrón de Trading Assistant. Antes de proponer una instalación, comprobar cómo lo resuelve trading-assistant.

## 2026-12-21 — Evidencia ignorada por Git sin darme cuenta
- Patrón: el `.gitignore` tenía `reports/` sin anclar, que también ignoraba `openspec/changes/**/reports/`. Los informes de calidad de tres changes archivados nunca llegaron a Git, y di por hecho que estaban commiteados.
- Regla: antes de declarar un informe o una evidencia como entregados, comprobar `git ls-files <ruta>` (o `git check-ignore -v`). Los patrones de directorios de salida en `.gitignore` se anclan a la raíz (`/reports/`).
- Relacionado: revisar siempre `git status` completo antes de un commit; un archivo versionado como `.env.example` nunca debe llevar valores.

## 2026-12-21 — Propuse un broker concreto (ZIMTRA vía DAS) como destino
- Patrón: ante un comentario del usuario sobre ZIMTRA, redacté un ADR que fijaba ese broker y su API de pago, en lugar de releer el objetivo de `docs/requirements.md` (independencia del broker) y el paquete GPT.
- Regla: antes de proponer integraciones o proveedores, contrastar con `docs/requirements.md` y los ADR. En esta etapa no se proponen servicios de pago. El broker se elige solo tras validar estrategias, con un ADR comparativo.


## 2026-12-22 — Roadmap que escondía lo que el usuario quería ver
- Patrón: ordené las fases para construir motor, costes, informes y una UI de solo lectura, y dejé los controles para la fase 5. Tras cuatro fases el usuario no podía elegir una acción y un día y ver decidir a su estrategia, que era el objetivo de la imagen de arquitectura. Además, la única prueba real fue un día con 13 de 390 velas.
- Regla: en cada cierre de fase, comprobar con el usuario qué puede **ver y usar** ya, frente a su objetivo. Priorizar el camino más corto hasta que el usuario vea el sistema funcionando con datos reales. No posponer una capacidad tras infraestructura que no la necesita (las simulaciones puras no necesitan el worker). Antes de la primera prueba real, comprobar que los datos están completos.
