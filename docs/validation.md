# Protocolo de investigación y validación

## Diseño de experimento
Registrar run_id, hipótesis falsable, estrategia/version, universo definido antes de ver resultado, fuente y hash dataset, timeframe/sesión, rango fechas, commit, config hash, semilla, modelo fill/cost, política gaps y supuestos. Separar cronológicamente 60% desarrollo, 20% validación y 20% test reservado **como punto de partida**. No reoptimizar con test; evitar trades que atraviesen fronteras y purgar ventanas si corresponde. Walk-forward con ventanas train/test no solapadas en observaciones de evaluación; registrar todos los experimentos para detectar multiple testing. No dividir aleatoriamente barras correlacionadas.

## Métricas
- Gross P&L = suma P&L realizado pre-coste; Net P&L = gross menos comisiones, locates y otros costes contabilizados (spread/slippage ya incorporados en fills no se restan otra vez). Reportar equity mark-to-market, exposición, órdenes pendientes y trades abiertos separados.
- Win rate: trades cerrados netos positivos / cerrados; informar break-even y denominador.
- Profit factor: suma ganancias netas positivas / valor absoluto suma pérdidas netas; si denominator cero, reportar indefinido y n.
- Expectancy: media P&L neto por trade cerrado, también R por riesgo inicial definido.
- Max drawdown: mayor caída peak-to-trough de equity después de costes, USD y %. MAE/MFE: excursiones adversa/favorable observables; señalar incertidumbre intrabar.
- Average winner/loser, time of day ET, long/short, cantidad de trades, fill ratio, turnover, rechazos, spread/slippage/locates, sesgo de concentración y días sin trading.

Reportes CSV de fills/trades, JSON de manifiesto/métricas, Markdown resumen y equity curve. Mostrar incertidumbre (bootstrap por sesión si muestra suficiente), distribución por día/ticker, estrés y comparación contra baseline sencillas. No elegir por P&L máximo aislado.

## Puertas de paso orientativas, no garantía
1. Motor determinista e invariantes probadas sin red.
2. Backtest exploratorio: objetivo 300+ operaciones históricas cerradas con distribución razonable entre símbolos/días. Menos = insuficiente, más no elimina sesgos.
3. Fuera de muestra: expectancy neta positiva y PF >1,5 como umbrales de investigación discutibles, muestra suficiente y drawdown compatible con un presupuesto aprobado. Deben soportar escenarios conservadores y subperiodos. No aprobar si depende de un ticker o costes omitidos.
4. Replay: comprobar cronología, cambios de estructura, casos sin entrada y fills ambiguos.
5. Paper: objetivo >=30 sesiones, trades suficientes y pruebas de desconexión/rechazo/parcial, no solo beneficio. Comparar señales/fills contra modelo y documentar desviaciones.
6. DAS SIM: futuro; repetir con sus capacidades reales y limitaciones.
7. Producción: fuera de alcance; requiere nueva decisión, requisitos, análisis regulatorio/contractual y autorización explícita. Ni cumplir métricas ni una aprobación de fase habilita live en este repositorio.

## Estado de cada estrategia
DRAFT → BACKTESTED → OUT_OF_SAMPLE_REVIEWED → PAPER_CANDIDATE → PAPER_REVIEWED. REJECTED o NEEDS_DATA posible en cualquier fase. No promoción automática. Registro de aprobador, fecha, evidencias y limitaciones. Modificar estrategia o datos invalida aprobaciones pertinentes; crear versión nueva.
