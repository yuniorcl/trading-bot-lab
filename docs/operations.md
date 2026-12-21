# Runbook de simulación (objetivo, no comandos implementados)

## Antes de sesión
1. Confirmar entorno BACKTEST/REPLAY/PAPER y cuenta simulada cuando corresponda.
2. Revisar calendario ET, fecha, dataset/feed, estado de conexión, últimas barras y cobertura; seleccionar watchlist manual y guardar configuración.
3. Verificar límites, versión estrategia, modelo costes, posiciones/órdenes pendientes, worker único, estado E-stop. Si divergencia, no armar.
4. En paper, reconciliar con broker y probar lectura antes de habilitar envíos autorizados. No aceptar órdenes manuales externas automáticamente.

## Durante
Monitorizar heartbeat, stale data, órdenes UNKNOWN, rechazos, parciales, P&L y exposición. Mostrar razones de bloqueo. Colocar y modificar protecciones solo mediante capacidad conocida. Si se detecta incidente: parar nuevas entradas, conservar protecciones seguras, revisar órdenes abiertas y posición, no reintentar sin reconciliar, informar. Cierre manual explícito si necesario y viable en simulación.

## Cierre
Desarmar entradas, comprobar que no quedan intenciones ni órdenes huérfanas; gestionar cierre bajo reglas de sesión. En caso de halt o fallo documentar exposición residual y no declarar flat. Guardar manifest, fills, posiciones, costes, métricas e incidentes. Comparar paper vs backtest en las mismas sesiones. Generar informe con fecha ET y UTC.

## Checklist de incidente
- Registrar síntomas, hora, entorno, símbolo, correlation IDs y último snapshot.
- Bloquear nuevas exposiciones; confirmar si hay órdenes protectoras, no borrar indiscriminadamente.
- Consultar estado del simulador/broker, deduplicar y reconstruir ledger.
- Registrar causa raíz y prueba regresión antes de rearmar.
- Rearme manual solo cuando estado y límites se verifiquen.

No ejecutar comandos de trading hasta que la fase correspondiente esté implementada y aprobada. El paquete no contiene servicios ni credenciales.
