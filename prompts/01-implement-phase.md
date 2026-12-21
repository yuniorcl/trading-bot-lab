# Prompt reutilizable — implementación de una fase autorizada

Implementa exclusivamente la fase [N] acordada, con tareas [IDs aprobados]. Lee CLAUDE.md, backlog de fase, requisitos, ADR, security y status. Confirma qué acciones externas están autorizadas. Presenta plan de cambios mínimo y pruebas; realiza solo acciones aprobadas. Usa tests primero para reglas, mocks para APIs, datos de prueba sintéticos identificados; no implementes fase siguiente. Si aparece cambio de alcance, seguridad o proveedor, detente y pide decisión.

Entrega: resumen de cambios, archivos, comandos reales y resultados, tabla ID/criterio/PASS-FAIL-BLOCKED/evidencia, limitaciones, ADR propuestos y recomendación siguiente. Actualiza status y pide aprobación. No conectar dinero real ni activar entornos externos sin autorización específica.
