#!/usr/bin/env python3
"""
SMC TELEGRAM BOT — Smart Money Concepts Signal Bot
Sends professional TA charts with BOS/CHoCH, Order Blocks, FVG to Telegram.

Setup:
  1. Copy .env.example to .env
  2. Fill in your Telegram Bot Token and Chat ID
  3. pip install -r requirements.txt
  4. python smc_telegram.py

Commands:
  /smc BTC 4h      - SMC chart for BTC on 4h timeframe
  /smc ETH 1h      - Any asset + timeframe (1m/5m/15m/1h/4h/1d)
  /smcall BTC      - All timeframes (1h + 4h + 1d)
  /signal           - Scan BTC/ETH/SOL/XRP for signals
  /help             - Show all commands
"""
import os, sys, json, time, urllib.request, urllib.error
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

TG_BOT_TOKEN = os.getenv("TG_BOT_TOKEN", "")
TG_CHAT_ID = os.getenv("TG_CHAT_ID", "")
TG_API = f"https://api.telegram.org/bot{TG_BOT_TOKEN}"

if not TG_BOT_TOKEN or not TG_CHAT_ID:
    print("ERROR: Set TG_BOT_TOKEN and TG_CHAT_ID in .env file")
    print("See .env.example for instructions")
    sys.exit(1)

ASSETS = ["BTC", "ETH", "SOL", "XRP"]
TIMEFRAMES = ["1m", "5m", "15m", "1h", "4h", "1d"]


# ═══════════════════════════════════════════════════
# TELEGRAM API
# ═══════════════════════════════════════════════════
def tg_send(text, chat_id=None, buttons=None):
    chat_id = chat_id or TG_CHAT_ID
    try:
        payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML",
                   "disable_web_page_preview": True}
        if buttons:
            payload["reply_markup"] = json.dumps({"inline_keyboard": buttons})
        data = json.dumps(payload).encode()
        req = urllib.request.Request(f"{TG_API}/sendMessage", data=data,
                                      headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=10)
        return True
    except Exception as e:
        print(f"  Send error: {e}")
        return False


def tg_send_photo(photo_bytes, caption="", chat_id=None):
    chat_id = chat_id or TG_CHAT_ID
    try:
        boundary = '----smcbot' + str(int(time.time()))
        body = []
        body.append(f'--{boundary}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{chat_id}\r\n'.encode())
        if caption:
            body.append(f'--{boundary}\r\nContent-Disposition: form-data; name="caption"\r\n\r\n{caption}\r\n'.encode())
            body.append(f'--{boundary}\r\nContent-Disposition: form-data; name="parse_mode"\r\n\r\nHTML\r\n'.encode())
        body.append(f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; filename="smc.png"\r\nContent-Type: image/png\r\n\r\n'.encode())
        body.append(photo_bytes)
        body.append(f'\r\n--{boundary}--\r\n'.encode())
        data = b''.join(body)
        req = urllib.request.Request(f"{TG_API}/sendPhoto", data=data,
                                      headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        urllib.request.urlopen(req, timeout=15)
        return True
    except Exception as e:
        print(f"  Photo error: {e}")
        return False


def tg_answer_callback(callback_id):
    try:
        data = json.dumps({"callback_query_id": callback_id}).encode()
        req = urllib.request.Request(f"{TG_API}/answerCallbackQuery", data=data,
                                      headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=5)
    except: pass


def tg_get_updates(offset=0, timeout=25):
    try:
        url = f"{TG_API}/getUpdates?offset={offset}&timeout={timeout}&allowed_updates=%5B%22message%22%2C%22callback_query%22%5D"
        with urllib.request.urlopen(url, timeout=timeout + 5) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 409:
            print("  409 Conflict — another instance running. Exiting.")
            try:
                urllib.request.urlopen(f"{TG_API}/deleteWebhook?drop_pending_updates=true", timeout=5)
            except: pass
            time.sleep(5)
        return {"ok": False}
    except:
        return {"ok": False}


# ═══════════════════════════════════════════════════
# COMMANDS
# ═══════════════════════════════════════════════════
def cmd_smc(symbol, interval, chat_id=None):
    tg_send(f"Generating SMC chart for {symbol} {interval}...", chat_id=chat_id)
    try:
        from smc_chart import generate_smc_chart, format_signal_text
        png, summary = generate_smc_chart(symbol, interval)
        if png:
            tg_send_photo(png, caption=format_signal_text(summary), chat_id=chat_id)
        else:
            tg_send(f"Error: {summary}", chat_id=chat_id)
    except Exception as e:
        tg_send(f"Error: {e}", chat_id=chat_id)


def cmd_smc_all(symbol, chat_id=None):
    tg_send(f"Generating {symbol} charts (1h + 4h + 1d)...", chat_id=chat_id)
    try:
        from smc_chart import generate_smc_chart, format_signal_text
        for interval in ["1h", "4h", "1d"]:
            png, summary = generate_smc_chart(symbol, interval)
            if png:
                tg_send_photo(png, caption=format_signal_text(summary), chat_id=chat_id)
            time.sleep(1)
    except Exception as e:
        tg_send(f"Error: {e}", chat_id=chat_id)


def cmd_signal(chat_id=None):
    tg_send("Scanning all assets (4h)...", chat_id=chat_id)
    try:
        from smc_chart import generate_smc_chart, format_signal_text
        results = []
        for symbol in ASSETS:
            _, summary = generate_smc_chart(symbol, "4h")
            if summary and isinstance(summary, dict):
                results.append(summary)
            time.sleep(0.5)

        lines = ["<b>SMC SIGNAL SCAN (4h)</b>\n"]
        for r in results:
            trend = r.get("trend", "?")
            icon = "+" if trend == "BULLISH" else "-" if trend == "BEARISH" else "="
            lines.append(f"<b>{r['symbol']}</b> ${r['price']:,.2f} ({r['change_pct']:+.1f}%) {icon}{trend}")
            for sig in r.get("signals", [])[-2:]:
                lines.append(f"  {sig['type']} S{sig['score']} @${sig['price']:,.2f}")
                lines.append(f"  {sig['reason'][:50]}")
            lines.append("")
        tg_send("\n".join(lines), chat_id=chat_id)
    except Exception as e:
        tg_send(f"Error: {e}", chat_id=chat_id)


def cmd_help(chat_id=None):
    tg_send(
        "<b>SMC BOT - Smart Money Concepts</b>\n\n"
        "<b>Charts:</b>\n"
        "/smc BTC 4h - SMC chart (default)\n"
        "/smc ETH 1h - Any asset + timeframe\n"
        "/smcall BTC - All TFs (1h+4h+1d)\n"
        "/signal - Scan all assets\n\n"
        "<b>Assets:</b> BTC ETH SOL XRP\n"
        "<b>Timeframes:</b> 1m 5m 15m 1h 4h 1d\n\n"
        "<b>Indicators:</b>\n"
        "BOS/CHoCH | Order Blocks | FVG\n"
        "Premium/Discount | Strong/Weak H/L\n\n"
        "/menu - Button menu",
        chat_id=chat_id)


def build_menu():
    return [
        [{"text": "BTC 1h", "callback_data": "smc:BTC:1h"},
         {"text": "BTC 4h", "callback_data": "smc:BTC:4h"},
         {"text": "BTC 1d", "callback_data": "smc:BTC:1d"}],
        [{"text": "ETH 1h", "callback_data": "smc:ETH:1h"},
         {"text": "ETH 4h", "callback_data": "smc:ETH:4h"},
         {"text": "ETH 1d", "callback_data": "smc:ETH:1d"}],
        [{"text": "SOL 1h", "callback_data": "smc:SOL:1h"},
         {"text": "SOL 4h", "callback_data": "smc:SOL:4h"},
         {"text": "SOL 1d", "callback_data": "smc:SOL:1d"}],
        [{"text": "XRP 1h", "callback_data": "smc:XRP:1h"},
         {"text": "XRP 4h", "callback_data": "smc:XRP:4h"},
         {"text": "XRP 1d", "callback_data": "smc:XRP:1d"}],
        [{"text": "BTC ALL", "callback_data": "all:BTC"},
         {"text": "ETH ALL", "callback_data": "all:ETH"},
         {"text": "SOL ALL", "callback_data": "all:SOL"},
         {"text": "XRP ALL", "callback_data": "all:XRP"}],
        [{"text": "Scan Signals", "callback_data": "scan"}],
    ]


# ═══════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════
def main():
    print("=" * 50)
    print("  SMC BOT - Smart Money Concepts")
    print("  Telegram Signal Bot")
    print("=" * 50)

    # Clear pending
    try:
        urllib.request.urlopen(f"{TG_API}/deleteWebhook?drop_pending_updates=true", timeout=5)
    except: pass
    time.sleep(1)

    tg_send("<b>SMC BOT Online</b>\n\nUse /menu or /help", buttons=build_menu())
    print("\n  Listening... (Ctrl+C to stop)\n")

    offset = 0
    while True:
        updates = tg_get_updates(offset, timeout=25)
        if not updates.get("ok"):
            time.sleep(2)
            continue

        for update in updates.get("result", []):
            offset = update["update_id"] + 1

            # Text message
            msg = update.get("message", {})
            text = msg.get("text", "").strip()
            chat_id = msg.get("chat", {}).get("id", "")
            user = msg.get("from", {}).get("username", "?")

            if text:
                print(f"  [{datetime.now().strftime('%H:%M:%S')}] @{user}: {text}")
                parts = text.split()
                cmd = parts[0].lower()

                if cmd == "/start" or cmd == "/menu":
                    tg_send("<b>SMC BOT</b>\n\nPilih asset + timeframe:",
                            chat_id=chat_id, buttons=build_menu())
                elif cmd == "/help":
                    cmd_help(chat_id)
                elif cmd == "/smc":
                    symbol = parts[1].upper() if len(parts) > 1 else "BTC"
                    interval = parts[2] if len(parts) > 2 else "4h"
                    if symbol not in ASSETS:
                        tg_send(f"Asset not supported: {symbol}\nUse: {', '.join(ASSETS)}", chat_id=chat_id)
                    elif interval not in TIMEFRAMES:
                        tg_send(f"Timeframe not supported: {interval}\nUse: {', '.join(TIMEFRAMES)}", chat_id=chat_id)
                    else:
                        cmd_smc(symbol, interval, chat_id)
                elif cmd in ("/smcall", "/smc_all"):
                    symbol = parts[1].upper() if len(parts) > 1 else "BTC"
                    cmd_smc_all(symbol, chat_id)
                elif cmd in ("/signal", "/signals", "/scan"):
                    cmd_signal(chat_id)
                elif cmd.startswith("/"):
                    tg_send("Unknown command. Use /help", chat_id=chat_id)

            # Callback (button click)
            cb = update.get("callback_query", {})
            if cb:
                cb_data = cb.get("data", "")
                cb_id = cb.get("id", "")
                cb_chat = cb.get("message", {}).get("chat", {}).get("id", "")
                cb_user = cb.get("from", {}).get("username", "?")

                tg_answer_callback(cb_id)
                print(f"  [{datetime.now().strftime('%H:%M:%S')}] @{cb_user} clicked: {cb_data}")

                if cb_data.startswith("smc:"):
                    _, symbol, interval = cb_data.split(":")
                    cmd_smc(symbol, interval, cb_chat)
                elif cb_data.startswith("all:"):
                    symbol = cb_data.split(":")[1]
                    cmd_smc_all(symbol, cb_chat)
                elif cb_data == "scan":
                    cmd_signal(cb_chat)


if __name__ == "__main__":
    main()
