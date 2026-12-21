# Extensiones locales Claude Code

Los siete agentes son perfiles de trabajo propuestos; no tienen credenciales ni servicios instalados. Las ocho skills se invocan manualmente por nombre (por ejemplo `/review-risk`) desde Claude Code en el repositorio. Revisa compatibilidad con tu versión instalada; si un comando no se reconoce, pide a Claude que lea el SKILL.md correspondiente. Su presencia no inicia bots ni otorga permisos. Los flujos de implementación respetan aprobación por fase.

No se incluyen settings con permisos de ejecución automática, hooks, MCP ni agentes con acceso a broker. Claude debe trabajar con mocks y datos locales salvo autorización separada.

## OpenSpec
Las skills `openspec-*` las genera `openspec init --tools claude` (CLI 1.4.1) y exponen los comandos `/opsx:*`. Regenerarlas con `openspec update` en lugar de editarlas a mano. Las skills de dominio (`create-strategy`, `run-backtest`, etc.) se usan dentro de un change cuando llega su fase.
