# BTC Ledger Strategy: Brake-Only Trend & Cross-Sectional Momentum

## Overview
This strategy adopts the sweep-winning design, graded 1.0671 in the sweep (and now confirmed 1.067087 on the entry itself) for the "BTC Ledger: Trade 3 Assets, Keep the Most BTC" competition. It is fully causal, relying solely on sequential candle history and its own fill/position memory. It combines exponential moving average (EMA) trend filtering, cross-sectional momentum ranking across ETH, SOL, and RAY with a +0.5% minimum return threshold, 50% position sizing, strict fee management, and an emergency drawdown brake without trend-break exits.

## Core Components

### 1. Indicators & Parameters
- **Fast EMA Span**: 8 candles.
- **Slow EMA Span**: 21 candles.
- **Trend Filter**: An asset is considered in an uptrend when `fast_EMA > slow_EMA`.
- **Cross-Sectional Momentum**: 16-candle return lookback `(close[t] - close[t-16]) / close[t-16]`. Assets are ranked from strongest to weakest.
- **Momentum Threshold**: 16-candle return must exceed +0.5% (0.005).
- **Warmup**: Requires at least 25 candles per asset before initiating any trades.
- **Cooldown**: At least 12 steps must have elapsed since the last trade on that specific asset.

### 2. Entry Rules
- Asset must be in a confirmed uptrend (`fast_EMA > slow_EMA`).
- Asset must be ranked in the top 2 among ETH, SOL, and RAY by 16-candle return.
- Asset 16-candle return > +0.5% (0.005).
- Cooldown: At least 12 steps since last trade on the asset.
- Free BTC balance must exceed 10% of the initial capital unit.
- Maximum 2 concurrent open positions.
- **Affordability Check**: The required spend `floor(E * 50 / 100)` must fit inside the current free BTC balance to prevent `insufficient_btc` rejections.
- **Sizing**: Buy 50% of total equity $E$ per entry.

### 3. Exit Rules (Brake-Only Design)
- **No Trend-Break Exits**: Trend-break and bearish streak exits are completely removed. Positions are held through market noise and choppy price action to avoid bleeding transaction fees.
- **Drawdown Brake**: The sole exit mechanism is an equity drawdown brake. When total equity drawdown from peak exceeds 5% (`drawdown > 0.05`), the bot sells 100% of every held position into BTC cash.
- **Re-arm & Latch**: The brake latches (`brake_active`) and re-arms only when drawdown falls back to ≤ 2% (`drawdown <= 0.02`). After a brake exit, no new entries occur until re-armed. There is no peak reset; it is a one-shot emergency circuit breaker for the window.

### 4. Fee Accounting & Precision
- All internal calculations use integer pBTC units ($1\text{ BTC} = 10^{12}\text{ pBTC}$) to eliminate float rounding errors.
- Round-trip fee accounting (0.3% per fill) ensures realistic modeling.

## Generalisation Rationale
Parameter optimization via extensive sweeps revealed that twitchy trend exits bleed excess fees during early-window chop. Holding positions through normal volatility while relying strictly on a 50% sizing, top-2 momentum filter, and a robust 5% drawdown brake maximizes capture of sustained rallies while rigorously protecting capital against severe drawdowns in unseen evaluation windows.
