# Seguridad y barreras

Configuraciones de arranque no son medidas implementadas. Cada barrera se convierte en código y test de aceptación antes del primer acceso Paper.

## Aislamiento
- Modos únicos de entorno: BACKTEST, REPLAY, PAPER; DAS_SIM futura aprobación separada. No existe LIVE en enumeración ejecutable ni adaptador live. Default BACKTEST, red denegada en tests.
- Paper Alpaca habilitado por configuración explícita, credenciales paper separadas, verificación de URL/host permitidos en el cliente y comprobación de cuenta esperada; ningún fallback. No aceptar URLs arbitrarias para órdenes. Verificar configuración oficial vigente en fase 6. Si no se puede acreditar que es simulación, no enviar.
- .env local ignorado, claves vacías en ejemplo, no log headers ni secretos. Cualquier exposición: revocar y rotar, eliminar de repositorio y notificar.
- Claude solo diseña/codifica/testea con mocks; no debe tener credenciales reales ni autoridad para iniciar operaciones. Sin APIs de LLM en loop de decisión.

## Parada, estado y controles
E-stop persistido: bloquear nuevas entradas, detener estrategias, cancelar entradas pendientes si capacidad disponible; reconciliar y conservar órdenes protectoras necesarias. Liquidación es comando separado y deliberado, no prometer ejecución; sin datos/capacidad alertar. Rearme exige confirmación humana, reconciliación y riesgo válido. Si el usuario detiene worker, protección remota existente puede permanecer; nunca asumir cancelación o cierre. No desactivar stop diario por reinicio.

## FMEA mínima
| Fallo | Respuesta | Prueba |
|---|---|---|
| Feed stale/desconectado | bloquear entradas, alertar, reconciliar al volver | reloj simulado |
| Submit timeout | UNKNOWN, no reenviar a ciegas | ACK tardío |
| Fill duplicado/desordenado | deduplicar y reconciliar | fixture duplicado |
| Parcial + cancel race | recalcular qty y reservas, no invertir posición | test secuencia |
| Halt/gap/slippage | órdenes no garantizadas; sin fill inventado | replay gap |
| Reinicio/worker duplicado | lock, recuperar y no rearmar | integration |
| Equity/límites desconocidos | fail closed | snapshot incompleto |
| Cambio manual externo | suspender gestión, reconciliar ownership | paper mock |
| Credencial/endpoint inválido | abortar sin fallback | config test |
| UI reiniciada | motor independiente, comando idempotente | integración |

Auditoría: run_id, correlation_id, order ID, versión estrategia/config, evento, decisión, razones, timestamps, estado antes/después. Rotación logs, retención y redacción. No registrar credenciales ni identificadores personales innecesarios.

## Dashboard (fase 4)
El servicio `ui` de `compose.yaml` cumple estas condiciones:
- publica el puerto solo en `127.0.0.1:8501` del host;
- monta el código, los informes y el store en solo lectura, salvo `reports/lab`, donde el laboratorio guarda ejecuciones al pulsar Guardar (ADR-012);
- no recibe `.env`;
- desactiva la telemetría de Streamlit (`browser.gatherUsageStats false`) y el botón de publicar en la nube.

Necesita red de contenedor para publicar el puerto, pero no hace llamadas al exterior. Los tests siguen sin red.
