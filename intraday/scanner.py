import yfinance as yf
import pandas as pd
import pandas_ta_classic as ta
import requests
import time
import random
import logging
import os
from datetime import datetime
import pytz
import concurrent.futures

# ==========================================
# ⚙️ CONFIGURATION ZONE
# ==========================================
MIN_SCORE = 3  # Adjusted: Max score is now 3 (VWAP + 2 Volume checks)
MAX_RISK_PCT = 1.0
IST = pytz.timezone('Asia/Kolkata')

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

# 🟢 HARDCODED MULTI-USER LIST
# Replace these placeholder numbers with your actual Telegram Chat IDs
TELEGRAM_CHAT_IDS = [
    "808482091"
]

active_longs = set()
active_shorts = set()


WATCHLIST = [
    "AARTIIND.NS", "ABB.NS", "ABBOTINDIA.NS", "ABCAPITAL.NS", "ABFRL.NS", "ACC.NS", "ADANIENT.NS", "ADANIPORTS.NS",
    "ALKEM.NS", "AMBUJACEM.NS", "APOLLOHOSP.NS", "APOLLOTYRE.NS", "ASHOKLEY.NS", "ASIANPAINT.NS", "ASTRAL.NS",
    "ATUL.NS", "AUBANK.NS", "AUROPHARMA.NS", "AXISBANK.NS", "BAJAJ-AUTO.NS", "BAJAJFINSV.NS", "BAJFINANCE.NS",
    "BALKRISIND.NS", "BALRAMCHIN.NS", "BANDHANBNK.NS", "BANKBARODA.NS", "BATAINDIA.NS", "BEL.NS", "BERGEPAINT.NS",
    "BHARATFORG.NS", "BHARTIARTL.NS", "BHEL.NS", "BIOCON.NS", "BOSCHLTD.NS", "BPCL.NS", "BRITANNIA.NS",
    "CANBK.NS", "CANFINHOME.NS", "CHAMBLFERT.NS", "CHOLAFIN.NS", "CIPLA.NS", "COALINDIA.NS", "COFORGE.NS",
    "COLPAL.NS", "CONCOR.NS", "COROMANDEL.NS", "CROMPTON.NS", "CUB.NS", "CUMMINSIND.NS", "DABUR.NS",
    "DALBHARAT.NS", "DEEPAKNTR.NS", "DIVISLAB.NS", "DIXON.NS", "DLF.NS", "DRREDDY.NS", "EICHERMOT.NS",
    "ESCORTS.NS", "EXIDEIND.NS", "FEDERALBNK.NS", "GAIL.NS", "GLENMARK.NS", "GMRINFRA.NS", "GNFC.NS",
    "GODREJCP.NS", "GODREJPROP.NS", "GRANULES.NS", "GRASIM.NS", "GUJGASLTD.NS", "HAL.NS", "HAVELLS.NS",
    "HCLTECH.NS", "HDFCAMC.NS", "HDFCBANK.NS", "HDFCLIFE.NS", "HEROMOTOCO.NS", "HINDALCO.NS", "HINDCOPPER.NS",
    "HINDPETRO.NS", "HINDUNILVR.NS", "ICICIBANK.NS", "ICICIGI.NS", "ICICIPRULI.NS", "IDEA.NS", "IDFCFIRSTB.NS",
    "IEX.NS", "IGL.NS", "INDHOTEL.NS", "INDIACEM.NS", "INDIAMART.NS", "INDIGO.NS", "INDUSINDBK.NS",
    "INDUSTOWER.NS", "INFY.NS", "IOC.NS", "IPCALAB.NS", "IRCTC.NS", "ITC.NS", "JINDALSTEL.NS",
    "JKCEMENT.NS", "JSWSTEEL.NS", "JUBLFOOD.NS", "KOTAKBANK.NS", "LALPATHLAB.NS", "LAURUSLABS.NS", "LICHSGFIN.NS",
    "LT.NS", "LTIM.NS", "LTTS.NS", "LUPIN.NS", "M&M.NS", "M&MFIN.NS", "MANAPPURAM.NS",
    "MARICO.NS", "MARUTI.NS", "UNITDSPR.NS", "MCX.NS", "METROPOLIS.NS", "MFSL.NS", "MGL.NS",
    "MOTHERSON.NS", "MPHASIS.NS", "MRF.NS", "MUTHOOTFIN.NS", "NATIONALUM.NS", "NAUKRI.NS", "NAVINFLUOR.NS",
    "NESTLEIND.NS", "NMDC.NS", "NTPC.NS", "OBEROIRLTY.NS", "OFSS.NS", "ONGC.NS", "PAGEIND.NS",
    "PEL.NS", "PERSISTENT.NS", "PETRONET.NS", "PFC.NS", "PIDILITIND.NS", "PIIND.NS", "PNB.NS",
    "POLYCAB.NS", "POWERGRID.NS", "PVRINOX.NS", "RAMCOCEM.NS", "RBLBANK.NS", "RECLTD.NS", "RELIANCE.NS",
    "SAIL.NS", "SBICARD.NS", "SBILIFE.NS", "SBIN.NS", "SHREECEM.NS", "SHRIRAMFIN.NS", "SIEMENS.NS",
    "SRF.NS", "SUNPHARMA.NS", "SUNTV.NS", "SYNGENE.NS", "TATACHEM.NS", "TATACOMM.NS", "TATACONSUM.NS",
    "TATAMOTORS.NS", "TATAPOWER.NS", "TATASTEEL.NS", "TCS.NS", "TECHM.NS", "TITAN.NS", "TORNTPHARM.NS",
    "TRENT.NS", "TVSMOTOR.NS", "UBL.NS", "ULTRACEMCO.NS", "UPL.NS", "VEDL.NS", "VOLTAS.NS",
    "WIPRO.NS", "ZEEL.NS", "ZYDUSLIFE.NS"
]

# ==========================================
# 📝 LOGGING SETUP
# ==========================================
logging.basicConfig(
    filename='screener_alerts.log',
    level=logging.INFO,
    format='%(message)s'
)

# ==========================================
# 📱 TELEGRAM NOTIFICATION ENGINE
# ==========================================
def send_telegram_status(message):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_IDS:
        return

    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"

    for chat_id in TELEGRAM_CHAT_IDS:
        payload = {'chat_id': chat_id, 'text': message}
        try:
            res = requests.post(url, data=payload, timeout=5)
            if res.status_code != 200:
                logging.error(f"Telegram status API error for {chat_id}: {res.text}")
            else:
                logging.info(f"Telegram status message delivered to {chat_id}")
        except Exception as e:
            logging.error(f"Failed to send Telegram status message to {chat_id}: {e}")

# Fixed parameters: Consolidated down to match the 8 parameters being passed
def send_telegram_alert(symbol, direction, score, entry, sl, target, risk_pct, candle_time, atr_value=None, atr_pct=None):
    if not TELEGRAM_CHAT_IDS or "YOUR_" in TELEGRAM_TOKEN:
        return

    icon = "🟢" if direction == "LONG" else "🔴"

    message = (
        f"{icon} {direction} ALERT: {symbol} | Score: {score}/3\n"
        f"Entry: ₹{entry:.2f} | SL: ₹{sl:.2f} | Target: ₹{target:.2f}\n"
        f"Struct Risk: {risk_pct:.2f}%\n"
        + (f"ATR(14): ₹{atr_value:.2f} ({atr_pct:.2f}%)\n"
           if atr_value is not None and atr_pct is not None else "")
        + f"Candle Time: {candle_time}"
    )

    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"

    for chat_id in TELEGRAM_CHAT_IDS:
        payload = {'chat_id': chat_id, 'text': message}
        try:
            res = requests.post(url, data=payload, timeout=5)
            if res.status_code != 200:
                logging.error(f"Telegram API Error response for {chat_id}: {res.text}")
        except Exception as e:
            logging.error(f"Failed to send Telegram trade alert for {symbol} to {chat_id}: {e}")

# ==========================================
# 🔍 MACRO REGIME DETECTOR (NIFTY 50)
# ==========================================
def check_market_regime():
    """Fetches the Nifty 50 Index tracking to pinpoint direction via VWAP."""
    try:
        nifty = yf.Ticker("^NSEI")
        df_nifty = nifty.history(period="1d", interval="5m")

        if df_nifty.empty or len(df_nifty) < 3:
            return "UNKNOWN"

        # 🟢 THE FIX: Drop the actively forming live candle
        df_nifty = df_nifty.iloc[:-1]

        # Calculate Intraday VWAP for Nifty on completed candles
        nifty_vwap_series = ta.vwap(df_nifty['High'], df_nifty['Low'], df_nifty['Close'], df_nifty['Volume'])
        if nifty_vwap_series is None or nifty_vwap_series.empty:
            return "UNKNOWN"

        nifty_latest = df_nifty.iloc[-1] # References the last completed candle
        nifty_vwap = nifty_vwap_series.iloc[-1]

        return "BULLISH" if nifty_latest['Close'] > nifty_vwap else "BEARISH"
    except Exception as e:
        logging.error(f"Regime filter error: {e}")
        return "UNKNOWN"

# ==========================================
# 🚀 REGIME-AWARE PRICE-ACTION ENGINE
# ==========================================
def analyze_stock(symbol, candle_cutoff):
    time.sleep(random.uniform(0.1, 0.5))

    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period="10d", interval="5m")

        # Increased safety check to 376 so we retain at least 375 candles after dropping the live one
        if df.empty or len(df) < 376:
            return

        if df.index.tz is None:
            df.index = df.index.tz_localize('UTC').tz_convert(IST)
        else:
            df.index = df.index.tz_convert(IST)

        # Yahoo 5-minute candle timestamps represent candle start times.
        # Use one shared cutoff for every stock in this scan.
        df = df[df.index < candle_cutoff]

        if df.empty or len(df) < 376:
            return

        now_ist = candle_cutoff

        # Technical Foundations
        df['VWAP'] = ta.vwap(df['High'], df['Low'], df['Close'], df['Volume'])
        # ATR(14) is used only as the fallback stop distance when no recent
        # opposite-colour candle provides a structural stop.
        df['ATR'] = ta.atr(df['High'], df['Low'], df['Close'], length=14)
        df['ATR_PCT'] = (df['ATR'] / df['Close']) * 100
        # Compare the latest completed candle only with prior candles.
        # Shift by one so the current candle cannot inflate its own volume baseline.
        df['Vol_SMA_Short'] = df['Volume'].shift(1).rolling(window=20).mean()
        df['Vol_SMA_5Day'] = df['Volume'].shift(1).rolling(window=375).mean()

        df['Res_5D'] = df['High'].rolling(window=375).max().shift(1)
        df['Sup_5D'] = df['Low'].rolling(window=375).min().shift(1)

        today_date = now_ist.date()
        today_df = df[df.index.date == today_date]
        morning_df = today_df[(today_df.index.hour == 9) & (today_df.index.minute < 45)]

        if now_ist.time() < datetime.strptime("09:45", "%H:%M").time() or morning_df.empty:
            return

        orb_high = morning_df['High'].max()
        orb_low = morning_df['Low'].min()

        latest = df.iloc[-1]
        price = latest['Close']
        clean_symbol = symbol.replace('.NS', '')
        exact_candle_time = df.index[-1].strftime('%Y-%m-%d %H:%M:%S')

        # 🟢 EVALUATE LONG STRUCTURAL BREAKOUTS
        score_bull = 0
        if price > latest['VWAP']: score_bull += 1
        if latest['Volume'] > (1.2 * latest['Vol_SMA_Short']): score_bull += 1
        if latest['Volume'] > (1.5 * latest['Vol_SMA_5Day']): score_bull += 1

        is_orb_long = price > orb_high
        is_5d_long = price > latest['Res_5D']

        if score_bull >= MIN_SCORE and is_orb_long and is_5d_long:
            if symbol not in active_longs:
                sl = None
                for j in range(len(df)-2, max(0, len(df)-22), -1):
                    prev_candle = df.iloc[j]
                    if prev_candle['Close'] < prev_candle['Open']:
                        sl = prev_candle['Low'] * 0.9995
                        break

                if sl is None:
                    sl = price - (1.5 * (latest['ATR'] if not pd.isna(latest['ATR']) else price * 0.01))

                risk_pct = ((price - sl) / price) * 100
                if risk_pct <= MAX_RISK_PCT:
                    target = price + ((price - sl) * 2)
                    print(f"🟢 LONG ALERT: {clean_symbol}", flush=True)

                # print(f"🟢 LONG ALERT: {clean_symbol} | Score: {score_bull}/3 | Risk: {risk_pct:.2f}%", flush=True)
                #     logging.info(f"LONG TRIGGERED: {clean_symbol} at {price:.2f}")
                    send_telegram_alert(clean_symbol, "LONG", score_bull, price, sl, target, risk_pct, exact_candle_time, latest['ATR'], latest['ATR_PCT'])
                    active_longs.add(symbol)
        else:
            if symbol in active_longs: active_longs.remove(symbol)

        # 🔴 EVALUATE SHORT STRUCTURAL BREAKDOWNS
        score_bear = 0
        if price < latest['VWAP']: score_bear += 1
        if latest['Volume'] > (1.2 * latest['Vol_SMA_Short']): score_bear += 1
        if latest['Volume'] > (1.5 * latest['Vol_SMA_5Day']): score_bear += 1

        is_orb_short = price < orb_low
        is_5d_short = price < latest['Sup_5D']

        if score_bear >= MIN_SCORE and is_orb_short and is_5d_short:
            if symbol not in active_shorts:
                sl = None
                for j in range(len(df)-2, max(0, len(df)-22), -1):
                    prev_candle = df.iloc[j]
                    if prev_candle['Close'] > prev_candle['Open']:
                        sl = prev_candle['High'] * 1.0005
                        break

                if sl is None:
                    sl = price + (1.5 * (latest['ATR'] if not pd.isna(latest['ATR']) else price * 0.01))

                risk_pct = ((sl - price) / price) * 100
                if risk_pct <= MAX_RISK_PCT:
                    target = price - ((sl - price) * 2)
                    print(f"🔴 SHORT ALERT: {clean_symbol}", flush=True)

                # print(f"🔴 SHORT ALERT: {clean_symbol} | Score: {score_bear}/3 | Risk: {risk_pct:.2f}%", flush=True)
                    # logging.info(f"SHORT TRIGGERED: {clean_symbol} at {price:.2f}")
                    send_telegram_alert(clean_symbol, "SHORT", score_bear, price, sl, target, risk_pct, exact_candle_time, latest['ATR'], latest['ATR_PCT'])
                    active_shorts.add(symbol)
        else:
            if symbol in active_shorts: active_shorts.remove(symbol)

    except Exception as e:
        logging.error(f"Error in background processing thread for {symbol}: {e}")

# ==========================================
# ⚙️ MULTI-THREADED SCANNING LOOP
# ==========================================
def main():
    startup_msg = f"TREND-FREE INTRADAY SCREENER STARTED | Tracking {len(WATCHLIST)} Assets"
    print("==================================================")
    print(startup_msg)
    print("==================================================")

    now_ist = datetime.now(IST)
    logging.info(f"--- {now_ist.strftime('%Y-%m-%d %H:%M:%S')} --- " + startup_msg)
    send_telegram_status(f"🚀 BOT ONLINE: {startup_msg}\\nTelegram notifications are connected.")

    while True:
        now_ist = datetime.now(IST)
        if now_ist.weekday() >= 5:
            print(f"[{now_ist.strftime('%H:%M:%S')}] Weekend State. Hibernating for 1 hour...")
            time.sleep(3600)
            continue

        # Schedule shortly after each 5-minute boundary.
        minute_bucket = (now_ist.minute // 5) * 5
        next_boundary = now_ist.replace(second=0, microsecond=0)
        next_boundary = next_boundary.replace(minute=minute_bucket) + pd.Timedelta(minutes=5)
        scan_time = next_boundary + pd.Timedelta(seconds=10)
        wait_seconds = (scan_time - now_ist).total_seconds()
        if wait_seconds > 0:
            time.sleep(wait_seconds)

        scan_now = datetime.now(IST)
        candle_cutoff = next_boundary

        # Keep scans within the regular NSE session.
        if scan_now.time() < datetime.strptime("09:20", "%H:%M").time():
            continue
        if scan_now.time() >= datetime.strptime("15:30", "%H:%M").time():
            print(f"[{scan_now.strftime('%H:%M:%S')}] Market Closed. Waiting for next session...")
            time.sleep(300)
            continue

        print(f"[{scan_now.strftime('%H:%M:%S')}] Scanning completed candle before {candle_cutoff.strftime('%H:%M:%S')}")

        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
            futures = [executor.submit(analyze_stock, symbol, candle_cutoff) for symbol in WATCHLIST]
            concurrent.futures.wait(futures)

if __name__ == "__main__":
    main()