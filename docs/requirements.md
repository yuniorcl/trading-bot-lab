# Requisitos y alcance

## Objetivo y personas
Un único operador quiere comprobar hipótesis intradía (small caps USA, principalmente < USD 8, 1m/5m, premarket y regular), mantener independencia del broker y testar entradas manuales con salidas automáticas. No buscamos gestionar cuentas de terceros, lanzar un SaaS ni construir un sistema de alta frecuencia.

## Requisitos funcionales
Visión de alto nivel. El comportamiento detallado y verificable se define en `openspec/specs/` (ADR-009). Fases según `docs/roadmap.md`.

| ID | Requisito | Fase |
|---|---|---|
| FR01 | Importar CSV reproducible y mostrar cobertura, gaps, errores, feed y universo | 1 |
| FR02 | Descargar datos autorizados de Alpaca y versionar dataset, eventos corporativos y ajustes | 1 |
| FR03 | Configurar modos manual/híbrido/sistemático por símbolo o posición, con propietario único | 2,7 |
| FR04 | Motor de decisión puro, eventos ordenados, reloj controlable, posiciones y órdenes | 2 |
| FR05 | Validar tamaño, exposición, pérdida diaria, bloqueos y emitir razones auditables | 2 |
| FR06 | Backtest con resultados brutos/netos, hipótesis de fills, costes y artefactos reproducibles | 3 |
| FR07 | Replay paso a paso, avance/pausa, sin anticipación, entradas manuales simuladas | 4 |
| FR08 | Paper Alpaca con envío autorizado solo paper, reconciliación, estado y parada | 6 |
| FR09 | Entradas manuales con stop/parciales automáticos y devolución segura de control | 7 |
| FR10 | Versionar estrategias, comparar ejecuciones, walk-forward y test reservado | 8 |
| FR11 | Dashboard ligero para estado, datos, configuración, trades y métricas | 4–8 |
| FR12 | Exportar reportes JSON/CSV/Markdown sin secretos; integración futura con Trading Assistant por contrato | 3,8 |

## Historias clave
- Como trader, quiero elegir un ticker y una sesión e importar sus velas sin contratar servicios adicionales.
- Quiero ver por qué una señal fue autorizada o rechazada y reproducir esa misma decisión.
- Quiero hacer una entrada manual simulada y transferir su gestión al bot sin que una segunda estrategia interfiera.
- Quiero que el bot no inicie exposición si se pierde el feed o se alcanza el presupuesto de riesgo.
- Quiero comparar versiones usando los mismos datos, modelos de coste y parámetros.
- Quiero detener entradas y revisar posiciones cuando algo falla, sin confundir detener el proceso con cerrar posiciones.

## UI progresiva
Dashboard, Data Center, Strategy Center, Backtesting, Market Replay, Trading Terminal y Risk & Analytics son secciones objetivo, no siete módulos a implementar en fase 0. Llegan en la fase 4 (solo lectura) y crecen en las fases 6–7. Primero una vista legible con estado de simulación, versiones y acceso a reportes; controles solo si existe capacidad del motor. No mostrar P&L ficticio como real. Marcar feed, fecha, entorno, datos pendientes y estado de reconciliación.

## No funcionales
- NFR01: cero credenciales ni endpoints live; entorno explícito, sin fallback.
- NFR02: una ejecución histórica reproducible con dataset/config/versión/semilla idénticos.
- NFR03: trazabilidad de señal→riesgo→intención→orden→fill→posición.
- NFR04: degradación segura, recuperación y reconciliación antes de reconectar.
- NFR05: simple de ejecutar localmente, sin cloud ni infraestructura obligatoria.
- NFR06: tests de invariantes y fallos; no usar red en tests por defecto.
- NFR07: exportación sin datos sensibles y control de retención.

## Exclusiones
DAS real, cuenta live Alpaca, locates reales, scanner masivo, IA de ejecución, entrenamiento ML, optimización de latencia subsegundo, integración con Trading Assistant. DAS SIM y LEAN son proyectos de evaluación posteriores; no presume accesos ni tarifas.
