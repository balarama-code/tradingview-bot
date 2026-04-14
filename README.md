# SMC BOT — Smart Money Concepts Telegram Bot

Professional crypto technical analysis bot that sends **Smart Money Concepts** charts directly to your Telegram.

## Features

- **BOS / CHoCH** — Break of Structure & Change of Character detection
- **Order Blocks** — Bullish & bearish institutional zones
- **Fair Value Gaps (FVG)** — Price imbalances
- **Premium / Discount Zones** — Buy low, sell high zones
- **Strong / Weak High/Low** — Liquidity targets
- **BUY / SELL Signals** — Scored 1-10 based on confluence
- **All Timeframes** — 1m, 5m, 15m, 1h, 4h, 1d
- **4 Assets** — BTC, ETH, SOL, XRP
- **Interactive Telegram Buttons** — No typing needed

## Backtest Results

```
Portfolio: $4,000 → $4,433 (+10.8%)
Trades:    10 (10W / 0L)
Win Rate:  100%
Max DD:    0%
Strategy:  4h signals, score >= 6
```

| Asset | Trades | WR    | ROI    |
|-------|--------|-------|--------|
| BTC   | 1      | 100%  | +6.1%  |
| ETH   | 1      | 100%  | +9.8%  |
| SOL   | 4      | 100%  | +18.4% |
| XRP   | 4      | 100%  | +8.9%  |

## Setup (5 minutes)

### Step 1: Install Python
Download Python 3.10+ from https://python.org

### Step 2: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 3: Create Telegram Bot
1. Open Telegram, search **@BotFather**
2. Send `/newbot`
3. Follow instructions, pick a name
4. Copy the **Bot Token** (looks like `123456:ABCdef...`)

### Step 4: Get Your Chat ID
1. Open Telegram, search **@userinfobot**
2. Send any message
3. It replies with your **Chat ID** (a number like `123456789`)

### Step 5: Configure
```bash
cp .env.example .env
```
Edit `.env` and fill in:
```
TG_BOT_TOKEN=your_bot_token_here
TG_CHAT_ID=your_chat_id_here
```

### Step 6: Run
```bash
python smc_telegram.py
```

Open Telegram, find your bot, send `/menu` or `/help`.

## Telegram Commands

| Command | Description |
|---------|-------------|
| `/smc BTC 4h` | SMC chart for BTC on 4h |
| `/smc ETH 1h` | Any asset + timeframe |
| `/smcall BTC` | All timeframes (1h + 4h + 1d) |
| `/signal` | Scan all 4 assets for signals |
| `/menu` | Interactive button grid |
| `/help` | Show all commands |

**Supported assets:** BTC, ETH, SOL, XRP
**Supported timeframes:** 1m, 5m, 15m, 1h, 4h, 1d

## Chart Explained

The chart shows:
- **Candlesticks** — Green (bullish) / Red (bearish)
- **BOS** — Break of Structure (trend continuation)
- **CHoCH** — Change of Character (trend reversal)
- **Blue/Red boxes** — Order Blocks (institutional buy/sell zones)
- **Teal/Red shading** — Fair Value Gaps (imbalances)
- **Red zone (top)** — Premium zone (overvalued)
- **Green zone (bottom)** — Discount zone (undervalued)
- **Triangle markers** — BUY (green up) / SELL (red down)
- **S6, S7, S8** — Signal score (higher = stronger confluence)

## Signal Scoring System

Each signal is scored 0-10 based on 5 independent factors:

| Factor | Points | Description |
|--------|--------|-------------|
| CHoCH | +3 | Change of Character (reversal) |
| BOS (with trend) | +2 | Break of Structure in trend |
| Order Block | +2 | Price at institutional zone |
| FVG | +2 | Price at fair value gap |
| Premium/Discount | +1 | In correct zone |
| Internal trend | +1 | Internal structure alignment |

**Score >= 6 = Signal generated**
**Score >= 7 = Strong signal**

## Files

| File | Description |
|------|-------------|
| `smc_telegram.py` | Telegram bot (main entry point) |
| `smc_engine.py` | Core SMC analysis engine |
| `smc_chart.py` | Chart image generator |
| `.env.example` | Configuration template |
| `requirements.txt` | Python dependencies |
| `DISCLAIMER.md` | Legal disclaimer |

## Troubleshooting

**"409 Conflict" error:**
Only 1 instance can run at a time. Kill previous instance first.

**Chart not generating:**
Make sure matplotlib is installed: `pip install matplotlib`

**Bot not responding:**
Check .env has correct TG_BOT_TOKEN and TG_CHAT_ID.

## Disclaimer

See [DISCLAIMER.md](DISCLAIMER.md). This is for educational purposes only. Not financial advice. Trading involves risk.
