# AlphaPulse India — Multi-Agent Indian Stock Screener & Portfolio Advisor

A full-stack financial research and portfolio analytics platform for the Indian equity market (NSE) and mutual funds (Zerodha Kite & Coin). Built with **FastAPI**, **Statsmodels / Pandas / KiteConnect**, and **React + TypeScript + Tailwind + Recharts**, featuring a **4-agent cross-checking verification pipeline** that audits every stock recommendation and portfolio rebalancing move before surfacing it.

---

## Architecture Overview

```mermaid
flowchart LR
    subgraph Data["Live Market & Portfolio Layer"]
        Kite["Zerodha Kite Connect v3\n(Live Quotes, Holdings, Coin MFs)"]
        YF["Yahoo Finance NSE\n(OHLCV & Fundamentals Fallback)"]
        AMFI["AMFI Live NAV API\n(Coin Mutual Fund Trailing Returns)"]
        RSS["Google News India RSS\n(Live Headlines & Catalysts)"]
    end

    subgraph Engine["Quantitative & Statistical Engine"]
        Fund["Fundamental Scorer\n(Sector-relative PE, ROE, Growth, D/E)"]
        Tech["Technical & Micro-Trends\n(RSI, MACD, 50/200 DMA, ATR, RS)"]
        TS["Time-Series Forecaster\n(Damped Holt-Winters ETS + ARIMA\n+ Walk-Forward Backtest MAPE)"]
        Macro["Macro & Sector Rotation\n(NIFTY 50, VIX, USD/INR, Crude)"]
    end

    subgraph Agents["Multi-Agent Verification Pipeline"]
        A1["1. Quant & Time-Series Agent"]
        A2["2. Strategist Agent\n(Claude Pro CLI / Fallback)"]
        A3["3. Adversarial Risk Challenger\n(Codex CLI / Fallback)"]
        A4["4. Verifier & Consensus Judge\n(Audits Freshness, Math, R:R & Conflicts)"]
        A1 --> A2 --> A3 --> A4
    end

    subgraph UI["3-Screen React Dashboard"]
        S1["Screen 1: Stock Screener\nTop 10 Industries & Large/Mid/Small Cap"]
        S2["Screen 2: Stock Deep Dive\nThesis, Targets, SL, Forecast Chart & Audit"]
        S3["Screen 3: Kite & Coin Portfolio\nHold/Trim/Sell & Risk-Preserving Shifts"]
    end

    Data --> Engine --> Agents --> UI
```

---

## Key Features (3 Screens)

### 1. Live Stock Screener
- **Top 10 Overall Across Major Industries** (diversified across 9 NSE sectors: Banking & Financial Services, IT, Pharma & Healthcare, Energy & Power, Auto & EV, FMCG & Consumer, Capital Goods & Infra, Metals & Materials, Telecom & Digital).
- **Top 10 by Market Cap**: Dedicated SEBI/AMFI-aligned **Large Cap**, **Mid Cap**, and **Small Cap** rankings plus per-industry filtering.
- **Live Data Freshness Enforcement**: Real-time `LIVE / FRESH / AGING / STALE` tracking with latest-candle staleness checks and one-click **Live Sync**.
- **Sector Rotation & Macro Strip**: Live NIFTY 50, BANK NIFTY, India VIX, USD/INR, Brent Crude, US 10Y Yield, and sector relative strength vs. NIFTY 50.

### 2. Deep Dive — Reasoning, Targets, Stop-Loss & Multi-Agent Cross-Check
- **5-Pillar Structured Thesis**: Financials & Fundamentals, Time-Series Forecasting, Technicals & Micro-Trends, Macro & Sector Rotation, and Current News & Catalysts.
- **Statistical Time-Series Forecasting**: Weekly resampled **Damped Holt-Winters ETS + ARIMA(1,1,1)** ensemble with **80% & 95% volatility-calibrated confidence cones** and **walk-forward out-of-sample backtest MAPE & directional accuracy**.
- **Calibrated Target Price & Stop-Loss Ranges**: 6–12M positional Target Low/Base/High, ATR + 200DMA structural Stop-Loss band, Risk:Reward ratio, and calibrated Confidence Score (0–100%).
- **4-Agent Cross-Checking Audit Trail**: Quant Agent → Primary Strategist → Adversarial Risk Challenger → Independent Verifier & Consensus Judge that checks data freshness, price-ladder geometry, Risk:Reward hurdle, forecast error, and cross-agent disagreements.

### 3. Zerodha Kite & Coin Portfolio Advisor
- **Three Data Modes**: Live Zerodha Kite Connect OAuth (`kite.holdings()` + `kite.mf_holdings()`), Zerodha Console CSV upload, or an out-of-the-box live-priced Demo portfolio (real NSE quotes + live AMFI mutual fund NAVs).
- **Hold / Accumulate / Trim / Sell Engine**: Evaluates direct Kite equities on forward conviction, 200DMA trend health, concentration caps, and STCG/LTCG tax windows; evaluates Coin mutual funds on AMFI trailing alpha vs. NIFTY, expense ratio, Debt vs. Equity treatment, and direct-stock overlap.
- **Risk-Bucket Preserving Capital Shifts**: Strict separation enforced by the Verifier Agent — **Kite Equity → Kite Equity** and **Coin MF → Coin MF** (never rotates diversified mutual fund capital into single-stock risk).

---

## Tech Stack
- **Backend**: Python 3.12, FastAPI, Pydantic v2, Statsmodels (ETS / ARIMA), Pandas, NumPy, SciPy, KiteConnect v5, yfinance, Feedparser, HTTPX, Pytest
- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS v4, Recharts, Lucide Icons
- **Optional Local AI CLI Bridges**: Supports subscription-based **Claude Code CLI** (Claude Pro) and **OpenAI Codex CLI** (ChatGPT Plus) in read-only mode with pay-as-you-go API keys explicitly stripped, plus full deterministic fallback.

---

## Quick Start (Local)

### Prerequisites
- Python 3.12+
- Node.js 20+

### 1. Setup Backend & Frontend
```bash
# Backend
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt

# Frontend
npm install --prefix frontend
```

### 2. Run Locally
```bash
chmod +x start.sh
./start.sh
```
Open **http://localhost:5173** (API Swagger docs at **http://127.0.0.1:8000/docs**).

### 3. Run Automated Tests
```bash
backend/.venv/bin/pytest backend/tests/test_api.py -v
```

### 4. Optional Integrations
- **Zerodha Kite Connect**: Copy `.env.example` to `.env` (or click **Connect Kite** in the top-right header) and enter your Kite API Key & Secret. Set your Kite Developer Console Redirect URL to `http://127.0.0.1:8000/api/kite/callback`. All credentials stay local and are excluded from git.
- **Claude Pro / ChatGPT Plus CLIs**:
  ```bash
  npm install -g @anthropic-ai/claude-code @openai/codex
  claude login && codex login
  ```

---

> **Disclaimer**: This project is an open-source research and portfolio analytics prototype built for educational and decision-support purposes only. It does not constitute SEBI-registered financial or investment advice.
