# Quantitative Investing Engine — Cheat Sheet

# 1. Market Regime Concepts

## Market Regime
Estado general del mercado:
- Bull Market
- Bear Market
- Sideways/Range-bound
- High-volatility regime
- Low-volatility regime

---

## SPY / QQQ
ETFs utilizados como referencia del mercado:
- SPY → S&P 500
- QQQ → Nasdaq 100

---

## MA50 / MA200
Moving Averages de 50 y 200 días.

### Uso:
- Detectar tendencia estructural
- Confirmar bull/bear market

### Interpretación:
- Precio > MA200 → tendencia alcista estructural
- Precio < MA200 → tendencia bajista estructural

---

## Breadth
Mide qué tan amplio es el movimiento del mercado.

### Ejemplo:
- cuántas acciones están subiendo
- cuántas están sobre MA50

### Importancia:
Un índice puede subir aunque pocas acciones lideren.

---

## VIX
Índice de volatilidad implícita del mercado.

### Interpretación:
- VIX bajo → mercado tranquilo
- VIX alto → miedo/incertidumbre

---

## Credit Spreads
Diferencia entre bonos corporativos y bonos del tesoro.

### Uso:
Detectar estrés financiero.

---

## Yield Curve
Relación entre tasas de corto y largo plazo.

### Inverted Yield Curve:
Frecuentemente asociada a recesión.

---

# 2. Valuation Metrics

## Forward P/E
Precio relativo a ganancias futuras esperadas.

Formula:
Forward P/E = Price / Expected EPS

---

## PEG Ratio
Relaciona valuation con crecimiento.

Formula:
PEG = P/E / EPS Growth

### Interpretación:
- PEG bajo → crecimiento razonable respecto al precio
- PEG alto → posible sobrevaluación

---

## EV/EBITDA
Mide valuación considerando deuda.

Formula:
EV/EBITDA = Enterprise Value / EBITDA

### Muy usado en:
- energía
- telecom
- industriales

---

## Price-to-Sales (P/S)
Precio relativo a ingresos.

Formula:
P/S = Market Cap / Revenue

---

## Free Cash Flow Yield
Cash flow generado relativo al valor de mercado.

Formula:
FCF Yield = Free Cash Flow / Market Cap

---

## Gross Margin
Porcentaje de ingresos que queda después del costo directo.

Formula:
Gross Margin = (Revenue - COGS) / Revenue

---

## Operating Margin
Rentabilidad operativa.

Formula:
Operating Margin = Operating Income / Revenue

---

# 3. Risk Metrics

## Sharpe Ratio
Retorno ajustado por volatilidad.

Formula:
Sharpe = (Return - Risk-Free Rate) / Volatility

### Interpretación:
Más alto = mejor retorno por unidad de riesgo.

---

## Sortino Ratio
Similar al Sharpe, pero penaliza solo downside volatility.

### Mejor para:
- estrategias asimétricas
- trend following

---

## Calmar Ratio
Relaciona retorno anual con máximo drawdown.

Formula:
Calmar = CAGR / Max Drawdown

---

## Max Drawdown
Máxima caída desde un pico histórico.

### Importancia:
Mide dolor potencial del portfolio.

---

## Downside Deviation
Volatilidad negativa únicamente.

---

## ATR (Average True Range)
Mide volatilidad promedio real del activo.

### Uso:
- stop losses
- position sizing

---

## VAR (Value at Risk)
Estimación de pérdida máxima probable.

---

# 4. Correlation & Portfolio Metrics

## Correlation Matrix
Matriz que mide relación entre activos.

### Interpretación:
- +1 → se mueven igual
- 0 → independientes
- -1 → se mueven opuesto

---

## Rolling Correlation
Correlación dinámica en el tiempo.

---

## Beta
Sensibilidad de una acción al mercado.

### Interpretación:
- Beta > 1 → más volátil que mercado
- Beta < 1 → menos volátil

---

## Factor Exposure
Exposición a factores comunes:
- growth
- value
- momentum
- quality
- size

---

## Sector Exposure
Concentración por industria.

---

# 5. Position Sizing Concepts

## Volatility Targeting
Ajustar tamaño según volatilidad.

### Idea:
Activos más volátiles → posiciones más pequeñas.

---

## Kelly Criterion
Método matemático para sizing óptimo.

### Problema:
Puede ser agresivo si se usa completo.

---

## Risk Budgeting
Asignar riesgo máximo por posición.

---

# 6. NLP / News Intelligence Concepts

## Financial Sentiment Analysis
Análisis de sentimiento financiero.

### Diferente al NLP general:
El lenguaje financiero tiene contexto específico.

---

## Earnings Call Sentiment
Analiza tono de ejecutivos en earnings calls.

---

## Forward Guidance
Expectativas futuras dadas por management.

### Muy importante para:
- growth stocks
- tech

---

## Analyst Revisions
Cambios en estimaciones de analistas.

### Upward revisions:
Suelen ser bullish.

---

## Event Severity Scoring
Mide impacto potencial de una noticia.

### Ejemplos:
- SEC investigation → alta severidad
- nuevo partnership → media severidad

---

## Narrative Persistence
Duración de una narrativa temática.

### Ejemplos:
- AI boom
- energy supercycle

---

## Divergence Detection
Detectar diferencias entre:
- noticias
- precio
- volumen

---

# 7. Technical Analysis Concepts

## RSI (Relative Strength Index)
Mide fuerza/momentum reciente.

### Interpretación clásica:
- RSI > 70 → overbought
- RSI < 30 → oversold

---

## MACD
Indicador de momentum y cambio de tendencia.

---

## ADX
Mide fuerza de tendencia.

### Importante:
No mide dirección, solo intensidad.

---

## Relative Strength
Performance relativa vs benchmark.

---

## Breakout
Ruptura de resistencia importante.

---

## Consolidation
Periodo lateral antes de posible movimiento fuerte.

---

## Volume Confirmation
Confirmación mediante volumen elevado.

---

# 8. Fundamental Quality Metrics

## ROIC (Return on Invested Capital)
Eficiencia generando retorno sobre capital invertido.

---

## ROE (Return on Equity)
Rentabilidad sobre capital de accionistas.

---

## Current Ratio
Capacidad de cubrir obligaciones de corto plazo.

Formula:
Current Ratio = Current Assets / Current Liabilities

---

## Interest Coverage Ratio
Capacidad de pagar intereses.

Formula:
Interest Coverage = EBIT / Interest Expense

---

# 9. Event Risk Concepts

## Earnings Risk
Riesgo asociado a reportes trimestrales.

---

## CPI
Inflation report de Estados Unidos.

---

## FOMC
Comité de política monetaria de la Fed.

---

## Binary Event
Evento donde el activo puede moverse violentamente.

---

# 10. Entry Concepts

## Pullback Entry
Entrar después de retroceso controlado.

---

## Breakout Entry
Entrar al romper resistencia importante.

---

## Support / Resistance
Zonas clave de oferta y demanda.

---

## Volatility Contraction Pattern
Contracción de volatilidad antes de expansión fuerte.

---

# 11. Exit Concepts

## Stop Loss
Nivel máximo de pérdida aceptable.

---

## Trailing Stop
Stop dinámico que sigue tendencia.

---

## Time-Based Exit
Salir después de cierto tiempo.

---

## Trend Break Exit
Salir cuando estructura técnica se rompe.

---

# 12. Portfolio Intelligence Concepts

## Portfolio Beta
Sensibilidad total del portfolio al mercado.

---

## Stress Testing
Simulación de escenarios extremos.

---

## Scenario Analysis
Evaluar portfolio bajo distintos contextos.

### Ejemplos:
- recession
- oil crash
- tech selloff

---

# 13. Backtesting Concepts

## Walk-Forward Testing
Backtest secuencial simulando tiempo real.

---

## Out-of-Sample Testing
Validar en datos no usados para entrenamiento.

---

## Monte Carlo Simulation
Simulación aleatoria de resultados posibles.

---

## CAGR
Tasa anual compuesta de crecimiento.

Formula:
CAGR = (Ending Value / Starting Value)^(1/n) - 1

---

## Profit Factor
Ganancias totales / pérdidas totales.

---

## Win Rate
Porcentaje de trades ganadores.

---

# 14. Adaptive Learning Concepts

## Factor Decay
Cuando una señal pierde efectividad.

---

## Signal Stability
Consistencia de una señal a través del tiempo.

---

## Regime-Dependent Weighting
Cambiar pesos según condiciones de mercado.

---

# 15. Explainability Concepts

## Feature Importance
Qué variables impactan más el modelo.

---

## Score Decomposition
Descomponer score final por factores.

---

## Rationale Generation
Explicación textual automática de decisiones.

---

# 16. Liquidity & Institutional Flow

## Dark Pool Activity
Trading institucional fuera de exchanges públicos.

---

## Options Flow
Actividad relevante en opciones.

---

## Insider Buying/Selling
Compras/ventas realizadas por ejecutivos.

---

## Institutional Accumulation
Entrada sostenida de capital institucional.

---

# 17. Macro-Thematic Concepts

## AI Infrastructure
Empresas beneficiadas por expansión de IA.

---

## Reshoring
Regreso de manufactura al país de origen.

---

## Defense Spending
Incremento de gasto militar.

---

## Energy Supercycle
Ciclo prolongado alcista de energía.

---

# 18. Confidence Scoring

## Confidence Score
Nivel de convicción del modelo.

---

## Signal Agreement
Qué tan alineadas están las señales.

---

## Cross-Factor Alignment
Alineación entre:
- technicals
- fundamentals
- NLP
- macro
