#!/usr/bin/env python3
"""
SMC CHART GENERATOR — Professional Smart Money Concepts chart images.
Draws: Candlesticks, BOS/CHoCH, Order Blocks, FVG, Premium/Discount, Signals.
"""
import io, json, urllib.request, time as _time
from datetime import datetime, timezone
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, Rectangle
import matplotlib.dates as mdates
import numpy as np

from smc_engine import SMCEngine

BINANCE_API = "https://api.binance.com/api/v3"
SYMBOLS = {"BTC": "BTCUSDT", "ETH": "ETHUSDT", "SOL": "SOLUSDT", "XRP": "XRPUSDT",
           "DOGE": "DOGEUSDT", "BNB": "BNBUSDT"}

# Colors (matching TradingView LuxAlgo theme)
GREEN = '#089981'
RED = '#F23645'
BLUE = '#2157f3'
GRAY = '#878b94'
BG_COLOR = '#0a0a14'
GRID_COLOR = '#1a1a2e'
BULL_OB = '#3179f533'
BEAR_OB = '#f77c8033'
BULL_FVG = '#00ff6822'
BEAR_FVG = '#ff000822'
PREMIUM_COLOR = '#F2364520'
DISCOUNT_COLOR = '#08998120'
EQ_COLOR = '#878b9415'


def fetch_klines(symbol, interval, limit=200):
    """Fetch OHLCV from Binance."""
    sym = SYMBOLS.get(symbol.upper(), symbol.upper() + "USDT")
    url = f"{BINANCE_API}/klines?symbol={sym}&interval={interval}&limit={limit}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=10) as r:
        data = json.loads(r.read())
    return data


def generate_smc_chart(symbol="BTC", interval="4h", limit=200):
    """Generate full SMC chart image. Returns PNG bytes."""

    # Fetch data
    data = fetch_klines(symbol, interval, limit)
    if len(data) < 60:
        return None, "Not enough data"

    opens = np.array([float(k[1]) for k in data])
    highs = np.array([float(k[2]) for k in data])
    lows = np.array([float(k[3]) for k in data])
    closes = np.array([float(k[4]) for k in data])
    volumes = np.array([float(k[5]) for k in data])
    times_ms = [int(k[0]) for k in data]
    times_dt = [datetime.fromtimestamp(t / 1000, tz=timezone.utc) for t in times_ms]

    n = len(closes)
    x = np.arange(n)

    # Run SMC analysis — adapt swing length to timeframe
    swing_map = {"1m": 10, "3m": 12, "5m": 15, "15m": 18, "30m": 20,
                 "1h": 20, "2h": 25, "4h": 30, "6h": 35, "8h": 40,
                 "12h": 45, "1d": 50, "3d": 50, "1w": 50}
    swing_len = swing_map.get(interval, 20)
    internal_len = max(3, swing_len // 5)
    engine = SMCEngine(swing_length=swing_len, internal_length=internal_len)
    result = engine.analyze(opens.tolist(), highs.tolist(), lows.tolist(), closes.tolist())

    if "error" in result:
        return None, result["error"]

    # Only show last portion for clarity
    show = min(n, 150)
    start = n - show

    # ═══════════════════════════════════════════════════
    # CREATE FIGURE
    # ═══════════════════════════════════════════════════
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(16, 10),
                                    gridspec_kw={'height_ratios': [4, 1]},
                                    facecolor=BG_COLOR)
    fig.subplots_adjust(hspace=0.05)

    for ax in [ax1, ax2]:
        ax.set_facecolor(BG_COLOR)
        ax.grid(True, color=GRID_COLOR, alpha=0.3, linewidth=0.5)
        ax.tick_params(colors='#666', labelsize=8)
        for spine in ax.spines.values():
            spine.set_color(GRID_COLOR)

    # ═══════════════════════════════════════════════════
    # PANEL 1: CANDLESTICKS + SMC
    # ═══════════════════════════════════════════════════

    # Draw candlesticks
    for i in range(start, n):
        xi = i - start
        color = GREEN if closes[i] >= opens[i] else RED
        body_bottom = min(opens[i], closes[i])
        body_height = abs(closes[i] - opens[i])

        # Wick
        ax1.plot([xi, xi], [lows[i], highs[i]], color=color, linewidth=0.7, alpha=0.8)
        # Body
        if body_height > 0:
            ax1.add_patch(Rectangle((xi - 0.35, body_bottom), 0.7, body_height,
                                     facecolor=color, edgecolor=color, alpha=0.9))
        else:
            ax1.plot([xi - 0.35, xi + 0.35], [closes[i], closes[i]], color=color, linewidth=1)

    # ── Premium/Discount Zones ──
    pd = result["premium_discount"]
    if pd.get("swing_high") and pd.get("swing_low"):
        sh = pd["swing_high"]
        sl = pd["swing_low"]
        eq = pd["equilibrium"]
        rng = sh - sl

        # Premium zone (top) — subtle
        ax1.axhspan(sh - 0.236 * rng, sh, color=PREMIUM_COLOR, alpha=0.08)
        # Discount zone (bottom) — subtle
        ax1.axhspan(sl, sl + 0.236 * rng, color=DISCOUNT_COLOR, alpha=0.08)
        # Equilibrium line
        ax1.axhline(eq, color=GRAY, linewidth=0.8, linestyle='--', alpha=0.4)

        # Labels
        ax1.text(show - 1, sh - 0.118 * rng, 'Premium', color=RED, fontsize=7,
                 alpha=0.6, ha='right', va='center')
        ax1.text(show - 1, eq, 'Equilibrium', color=GRAY, fontsize=7,
                 alpha=0.6, ha='right', va='center')
        ax1.text(show - 1, sl + 0.118 * rng, 'Discount', color=GREEN, fontsize=7,
                 alpha=0.6, ha='right', va='center')

    # ── Order Blocks (limit to 5 nearest to current price) ──
    all_obs = [ob for ob in result["swing_order_blocks"] + result["internal_order_blocks"]
               if not ob.mitigated and ob.start_idx >= start]
    # Sort by distance to current price, take 5 closest
    last_price = closes[-1]
    all_obs.sort(key=lambda ob: abs((ob.high + ob.low) / 2 - last_price))
    for ob in all_obs[:5]:
        ob_start = max(ob.start_idx - start, 0)
        ob_end = show
        if ob_start >= show:
            continue

        is_swing = ob.level == "swing"
        color = BULL_OB if ob.bias == "bullish" else BEAR_OB
        border = GREEN + '80' if ob.bias == "bullish" else RED + '80'
        lw = 1.0 if is_swing else 0.5
        ax1.add_patch(Rectangle((ob_start, ob.low), ob_end - ob_start, ob.high - ob.low,
                                 facecolor=color, edgecolor=border, linewidth=lw, alpha=0.35))
        # OB label
        ob_label = ("Swing " if is_swing else "") + ("Bull OB" if ob.bias == "bullish" else "Bear OB")
        ax1.text(ob_start + 1, ob.high, ob_label, color=GREEN if ob.bias == "bullish" else RED,
                 fontsize=5, alpha=0.6, va='bottom')

    # ── Fair Value Gaps (limit to 5 nearest unfilled) ──
    active_fvgs = [f for f in result["fvgs"] if not f.filled and f.index >= start]
    active_fvgs.sort(key=lambda f: abs(f.mid - last_price))
    for fvg in active_fvgs[:5]:
        fvg_x = fvg.index - start
        if fvg_x < 0 or fvg_x >= show:
            continue

        color = BULL_FVG if fvg.bias == "bullish" else BEAR_FVG
        border_c = GREEN + '40' if fvg.bias == "bullish" else RED + '40'
        width = min(show - fvg_x, 30)
        ax1.add_patch(Rectangle((fvg_x, fvg.bottom), width, fvg.top - fvg.bottom,
                                 facecolor=color, edgecolor=border_c, linewidth=0.5, alpha=0.3))
        # FVG label
        fvg_label = "Bull FVG" if fvg.bias == "bullish" else "Bear FVG"
        label_c = GREEN if fvg.bias == "bullish" else RED
        ax1.text(fvg_x + 1, fvg.mid, fvg_label, color=label_c, fontsize=5, alpha=0.5, va='center')

    # ── Swing Structure Lines (BOS/CHoCH) with connecting lines ──
    price_range = highs[start:n].max() - lows[start:n].min()

    for struct in result["swing_structures"] + result["internal_structures"]:
        sx = struct.index - start
        if sx < 0 or sx >= show:
            continue

        is_swing = struct.level == "swing"
        color = GREEN if struct.bias == "bullish" else RED
        style = '-' if is_swing else '--'
        alpha = 1.0 if is_swing else 0.5
        lw = 1.5 if is_swing else 0.8

        # Find where this structure level started (swing point)
        line_start = max(sx - 50, 0)
        # Search backwards for the swing point at this price
        for si in range(sx, max(sx - 60, 0), -1):
            if si >= 0 and si < show:
                if (struct.bias == "bullish" and highs[start + si] >= struct.price * 0.999) or \
                   (struct.bias == "bearish" and lows[start + si] <= struct.price * 1.001):
                    line_start = si
                    break

        # Horizontal structure line
        ax1.plot([line_start, sx], [struct.price, struct.price],
                 color=color, linewidth=lw, linestyle=style, alpha=alpha)

        # Break marker (vertical tick at break point)
        tick_h = price_range * 0.008
        ax1.plot([sx, sx], [struct.price - tick_h, struct.price + tick_h],
                 color=color, linewidth=1.5, alpha=alpha)

        # Label with background box
        fontsize = 9 if is_swing else 7
        y_offset = price_range * 0.015
        label_y = struct.price + y_offset if struct.bias == "bearish" else struct.price - y_offset
        va = 'bottom' if struct.bias == "bearish" else 'top'

        label_text = struct.type
        if is_swing:
            ax1.text(sx, label_y, label_text, color='white', fontsize=fontsize,
                     ha='center', va=va, fontweight='bold',
                     bbox=dict(boxstyle='round,pad=0.2', facecolor=color, edgecolor='none', alpha=0.8))
        else:
            ax1.text(sx, label_y, label_text, color=color, fontsize=fontsize,
                     ha='center', va=va, fontweight='bold', alpha=alpha)

    # ── Swing Points (HH, HL, LH, LL) ──
    for sh in result["swing_highs"]:
        sx = sh.index - start
        if sx < 0 or sx >= show or not sh.label:
            continue
        y_off = (highs[start:n].max() - lows[start:n].min()) * 0.015
        ax1.annotate(sh.label, (sx, sh.price + y_off), color=RED, fontsize=7,
                     ha='center', va='bottom', fontweight='bold')

    for sl in result["swing_lows"]:
        sx = sl.index - start
        if sx < 0 or sx >= show or not sl.label:
            continue
        y_off = (highs[start:n].max() - lows[start:n].min()) * 0.015
        ax1.annotate(sl.label, (sx, sl.price - y_off), color=GREEN, fontsize=7,
                     ha='center', va='top', fontweight='bold')

    # ── BUY/SELL Signals ──
    for sig in result["signals"]:
        sx = sig.index - start
        if sx < 0 or sx >= show:
            continue

        if sig.type == "BUY":
            marker = '^'
            color = GREEN
            y = lows[sig.index] - (highs[start:n].max() - lows[start:n].min()) * 0.02
        else:
            marker = 'v'
            color = RED
            y = highs[sig.index] + (highs[start:n].max() - lows[start:n].min()) * 0.02

        size = 150 if sig.strength == "strong" else 80
        ax1.scatter(sx, y, marker=marker, color=color, s=size, zorder=10, edgecolors='white', linewidth=0.5)
        ax1.annotate(f'{sig.type}\nS{sig.score}', (sx, y), color=color,
                     fontsize=6, ha='center',
                     va='top' if sig.type == "BUY" else 'bottom',
                     fontweight='bold')

    # ── Strong/Weak High/Low Labels ──
    sw = result.get("strong_weak", {})
    for key, label, color_sw, va_sw in [
        ("strong_high", "Strong High", RED, "bottom"),
        ("weak_high", "Weak High", GRAY, "bottom"),
        ("strong_low", "Strong Low", GREEN, "top"),
        ("weak_low", "Weak Low", GRAY, "top"),
    ]:
        point = sw.get(key)
        if point:
            px = point.index - start
            if 0 <= px < show:
                # Dashed line extending to right edge
                ax1.plot([px, show - 1], [point.price, point.price],
                         color=color_sw, linewidth=1.0, linestyle='--', alpha=0.6)
                # Label at right side
                ax1.text(show - 1, point.price, f'  {label}', color=color_sw,
                         fontsize=7, va=va_sw, ha='left', alpha=0.8,
                         fontweight='bold', fontstyle='italic')

    # ── EQH/EQL ──
    for eq in result["eqh_eql"]:
        x1 = eq.index1 - start
        x2 = eq.index2 - start
        if x1 < 0 and x2 < 0:
            continue
        x1 = max(x1, 0)
        x2 = min(x2, show - 1)
        color = RED if eq.type == "EQH" else GREEN
        ax1.plot([x1, x2], [eq.price, eq.price], color=color, linewidth=1.2,
                 linestyle=':', alpha=0.7)
        ax1.text((x1 + x2) / 2, eq.price, eq.type, color=color, fontsize=6,
                 ha='center', va='bottom' if eq.type == "EQH" else 'top', fontweight='bold')

    # ── Price label ──
    last_price = closes[-1]
    price_color = GREEN if closes[-1] >= closes[-2] else RED
    ax1.text(show + 1, last_price, f'${last_price:,.2f}', color=price_color,
             fontsize=9, fontweight='bold', va='center',
             bbox=dict(boxstyle='round,pad=0.3', facecolor=price_color + '20', edgecolor=price_color))

    # X-axis: show time labels
    tick_indices = np.linspace(0, show - 1, min(10, show)).astype(int)
    ax1.set_xticks(tick_indices)
    ax1.set_xticklabels([times_dt[start + i].strftime('%m/%d %H:%M') for i in tick_indices],
                         rotation=45, fontsize=7)
    ax1.set_xlim(-2, show + 5)

    # Title
    change_pct = (closes[-1] - closes[0]) / closes[0] * 100
    trend_text = result["swing_trend"][-1]
    trend_label = "BULLISH" if trend_text == 1 else "BEARISH" if trend_text == -1 else "NEUTRAL"
    trend_color = GREEN if trend_text == 1 else RED if trend_text == -1 else GRAY

    # Signals summary for title
    recent_signals = [s for s in result["signals"] if s.index >= start]
    last_signal = recent_signals[-1] if recent_signals else None
    sig_text = f" | Last: {last_signal.type} S{last_signal.score}" if last_signal else ""

    title = f'{symbol}/USDT {interval} | ${last_price:,.2f} ({change_pct:+.1f}%) | {trend_label}{sig_text}'
    ax1.set_title(title, color='white', fontsize=12, fontweight='bold', pad=10, loc='left')

    # Trend indicator dot
    ax1.text(0.98, 0.97, f'{trend_label}', transform=ax1.transAxes,
             color=trend_color, fontsize=10, fontweight='bold',
             ha='right', va='top',
             bbox=dict(boxstyle='round,pad=0.4', facecolor=trend_color + '20', edgecolor=trend_color))

    # ═══════════════════════════════════════════════════
    # PANEL 2: VOLUME
    # ═══════════════════════════════════════════════════
    vol_colors = [GREEN if closes[start + i] >= opens[start + i] else RED for i in range(show)]
    ax2.bar(range(show), volumes[start:n], color=vol_colors, alpha=0.5, width=0.7)
    ax2.set_ylabel('Volume', color='#666', fontsize=8)
    ax2.set_xlim(-2, show + 5)
    ax2.set_xticks(tick_indices)
    ax2.set_xticklabels([times_dt[start + i].strftime('%m/%d %H:%M') for i in tick_indices],
                         rotation=45, fontsize=7)

    # ═══════════════════════════════════════════════════
    # LEGEND
    # ═══════════════════════════════════════════════════
    legend_elements = [
        mpatches.Patch(facecolor=GREEN + '30', edgecolor=GREEN, label='Bullish OB'),
        mpatches.Patch(facecolor=RED + '30', edgecolor=RED, label='Bearish OB'),
        mpatches.Patch(facecolor=BULL_FVG, label='Bullish FVG'),
        mpatches.Patch(facecolor=BEAR_FVG, label='Bearish FVG'),
        plt.Line2D([0], [0], color=GREEN, linewidth=1, label='BOS/CHoCH Bull'),
        plt.Line2D([0], [0], color=RED, linewidth=1, label='BOS/CHoCH Bear'),
    ]
    ax1.legend(handles=legend_elements, loc='upper left', fontsize=7,
               frameon=True, facecolor=BG_COLOR, edgecolor=GRID_COLOR,
               labelcolor='#888')

    # ═══════════════════════════════════════════════════
    # SIGNAL SUMMARY BOX
    # ═══════════════════════════════════════════════════
    stats = result["swing_structures"]
    bos_count = sum(1 for s in stats if s.type == "BOS" and s.index >= start)
    choch_count = sum(1 for s in stats if s.type == "CHoCH" and s.index >= start)
    ob_count = len([ob for ob in result["swing_order_blocks"] + result["internal_order_blocks"] if not ob.mitigated])
    fvg_count = len([f for f in result["fvgs"] if not f.filled and f.index >= start])

    info_text = f'BOS:{bos_count} CHoCH:{choch_count} OB:{ob_count} FVG:{fvg_count}'
    ax1.text(0.02, 0.02, info_text, transform=ax1.transAxes,
             color='#666', fontsize=7, fontfamily='monospace',
             bbox=dict(boxstyle='round,pad=0.3', facecolor=BG_COLOR, edgecolor=GRID_COLOR, alpha=0.8))

    # Save
    plt.tight_layout()
    buf = io.BytesIO()
    plt.savefig(buf, format='png', facecolor=BG_COLOR, dpi=120, bbox_inches='tight')
    buf.seek(0)
    plt.close()

    # Build signal summary text
    summary = {
        "symbol": symbol,
        "interval": interval,
        "price": last_price,
        "change_pct": round(change_pct, 2),
        "trend": trend_label,
        "bos": bos_count,
        "choch": choch_count,
        "active_ob": ob_count,
        "active_fvg": fvg_count,
        "signals": [],
    }
    for sig in recent_signals[-3:]:
        summary["signals"].append({
            "type": sig.type, "price": sig.price, "score": sig.score,
            "strength": sig.strength, "reason": sig.reason,
        })

    return buf.read(), summary


def generate_all_timeframes(symbol="BTC"):
    """Generate charts for all timeframes. Returns list of (png_bytes, summary)."""
    results = []
    for interval in ["1h", "4h", "1d"]:
        try:
            png, summary = generate_smc_chart(symbol, interval, 200)
            if png:
                results.append((png, summary))
            _time.sleep(0.3)
        except Exception as e:
            print(f"Error {symbol} {interval}: {e}")
    return results


# ═══════════════════════════════════════════════════
# TELEGRAM HELPERS
# ═══════════════════════════════════════════════════
def format_signal_text(summary):
    """Format summary as Telegram HTML message."""
    if not summary:
        return "No data"

    trend_icon = "🟢" if summary["trend"] == "BULLISH" else "🔴" if summary["trend"] == "BEARISH" else "⚪"
    lines = [
        f"<b>{summary['symbol']}/USDT {summary['interval']}</b>",
        f"{trend_icon} <b>${summary['price']:,.2f}</b> ({summary['change_pct']:+.1f}%)",
        f"Trend: <b>{summary['trend']}</b>",
        f"",
        f"BOS: {summary['bos']} | CHoCH: {summary['choch']}",
        f"Active OB: {summary['active_ob']} | FVG: {summary['active_fvg']}",
    ]

    if summary["signals"]:
        lines.append("")
        lines.append("<b>Signals:</b>")
        for sig in summary["signals"]:
            icon = "🟢" if sig["type"] == "BUY" else "🔴"
            strength = "STRONG " if sig["strength"] == "strong" else ""
            lines.append(f"  {icon} <b>{strength}{sig['type']}</b> @${sig['price']:,.2f} [S{sig['score']}]")
            lines.append(f"     {sig['reason'][:55]}")

    return "\n".join(lines)


# ═══════════════════════════════════════════════════
# TEST
# ═══════════════════════════════════════════════════
if __name__ == "__main__":
    import sys
    symbol = sys.argv[1] if len(sys.argv) > 1 else "BTC"
    interval = sys.argv[2] if len(sys.argv) > 2 else "4h"

    print(f"Generating SMC chart for {symbol} {interval}...")
    png, summary = generate_smc_chart(symbol, interval)

    if png:
        out_path = f"C:/polybot/smc_{symbol}_{interval}.png"
        with open(out_path, "wb") as f:
            f.write(png)
        print(f"Saved: {out_path} ({len(png)} bytes)")
        print()
        print(format_signal_text(summary))
    else:
        print(f"Error: {summary}")
