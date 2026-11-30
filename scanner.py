import json
import yfinance as yf
import pandas as pd
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))

FNO_WATCHLIST = [
    ("RELIANCE.NS", "NIFTY ENERGY"), ("TCS.NS", "NIFTY IT"), ("HDFCBANK.NS", "NIFTY BANK"),
    ("ICICIBANK.NS", "NIFTY BANK"), ("INFY.NS", "NIFTY IT"), ("SBIN.NS", "NIFTY BANK"),
    ("BHARTIARTL.NS", "NIFTY TELECOM"), ("ITC.NS", "NIFTY FMCG"), ("KOTAKBANK.NS", "NIFTY BANK"),
    ("LT.NS", "NIFTY INFRA"), ("AXISBANK.NS", "NIFTY BANK"), ("HINDUNILVR.NS", "NIFTY FMCG"),
    ("BAJFINANCE.NS", "NIFTY FIN"), ("MARUTI.NS", "NIFTY AUTO"), ("SUNPHARMA.NS", "NIFTY PHARMA"),
    ("TATAMOTORS.NS", "NIFTY AUTO"), ("TATASTEEL.NS", "NIFTY METAL"), ("NTPC.NS", "NIFTY ENERGY"),
    ("M&M.NS", "NIFTY AUTO"), ("POWERGRID.NS", "NIFTY ENERGY"), ("TITAN.NS", "NIFTY CONSUMER"),
    ("ULTRACEMCO.NS", "NIFTY CEMENT"), ("ADANIENT.NS", "NIFTY METAL"), ("ADANIPORTS.NS", "NIFTY INFRA"),
    ("BAJAJFINSV.NS", "NIFTY FIN"), ("WIPRO.NS", "NIFTY IT"), ("HCLTECH.NS", "NIFTY IT"),
    ("TECHM.NS", "NIFTY IT"), ("ONGC.NS", "NIFTY ENERGY"), ("COALINDIA.NS", "NIFTY ENERGY"),
    ("HINDALCO.NS", "NIFTY METAL"), ("JSWSTEEL.NS", "NIFTY METAL"), ("GRASIM.NS", "NIFTY CEMENT"),
    ("INDUSINDBK.NS", "NIFTY BANK"), ("CIPLA.NS", "NIFTY PHARMA"), ("DRREDDY.NS", "NIFTY PHARMA"),
    ("DIVISLAB.NS", "NIFTY PHARMA"), ("APOLLOHOSP.NS", "NIFTY HEALTH"), ("EICHERMOT.NS", "NIFTY AUTO"),
    ("HEROMOTOCO.NS", "NIFTY AUTO"), ("BAJAJ-AUTO.NS", "NIFTY AUTO"), ("BRITANNIA.NS", "NIFTY FMCG"),
    ("NESTLEIND.NS", "NIFTY FMCG"), ("TATACONSUM.NS", "NIFTY FMCG"), ("ASIANPAINT.NS", "NIFTY CONSUMER"),
    ("BPCL.NS", "NIFTY ENERGY"), ("SHRIRAMFIN.NS", "NIFTY FIN"), ("BEL.NS", "NIFTY DEFENCE"),
    ("TRENT.NS", "NIFTY RETAIL"), ("HAL.NS", "NIFTY DEFENCE"), ("BANKBARODA.NS", "NIFTY BANK"),
    ("PNB.NS", "NIFTY BANK"), ("DLF.NS", "NIFTY REALTY"), ("VEDL.NS", "NIFTY METAL"),
    ("ZOMATO.NS", "NIFTY TECH"),
]

def run_scanner():
    all_scanned = []
    now_dt = datetime.now(IST)
    now_ist = now_dt.isoformat()

    # Pre-market session check (9:08 AM to 9:15 AM IST)
    is_premarket = (now_dt.hour == 9 and 8 <= now_dt.minute < 15)

    for ticker, sector in FNO_WATCHLIST:
        try:
            daily = yf.download(ticker, period="10d", interval="1d", progress=False)
            if len(daily) < 8:
                continue
            if isinstance(daily.columns, pd.MultiIndex):
                daily.columns = daily.columns.get_level_values(0)

            prev_day = daily.iloc[-2]
            prev_close = float(prev_day["Close"])
            prev_high = float(prev_day["High"])
            prev_low = float(prev_day["Low"])

            # NR7 & Inside Bar Compression
            daily["Range"] = daily["High"] - daily["Low"]
            is_nr7 = bool(daily["Range"].iloc[-2] == daily["Range"].iloc[-8:-1].min())
            day_before = daily.iloc[-3]
            is_inside = bool(prev_high <= float(day_before["High"]) and prev_low >= float(day_before["Low"]))

            # Live / Intraday 5m Data
            intra = yf.download(ticker, period="1d", interval="5m", progress=False)
            if intra.empty:
                continue
            if isinstance(intra.columns, pd.MultiIndex):
                intra.columns = intra.columns.get_level_values(0)

            first_5m = intra.iloc[0]
            latest_candle = intra.iloc[-1]

            open_price = float(first_5m["Open"])
            orb_high = float(first_5m["High"])
            orb_low = float(first_5m["Low"])
            ltp = float(latest_candle["Close"])

            # Pre-Market Gap % & Candle Tightness
            gap_pct = abs((open_price - prev_close) / prev_close) * 100
            candle_pct = ((orb_high - orb_low) / orb_low) * 100 if orb_low > 0 else 0

            avg_vol = daily["Volume"].iloc[-8:-1].mean() / 75
            first_5m_vol = float(first_5m["Volume"])
            rvol = round(first_5m_vol / avg_vol, 2) if avg_vol > 0 else 1.2

            # High-Accuracy Conviction Score (Max 100)
            conviction = 50
            if is_nr7:
                conviction += 18
                setup_tag = "nr7"
            elif is_inside:
                conviction += 14
                setup_tag = "inside"
            elif rvol >= 1.8:
                conviction += 12
                setup_tag = "hvc"
            else:
                setup_tag = "premarket" if is_premarket else "live"

            # Sweet-spot Pre-Market Gap (0.25% to 1.35%) gets bonus points
            if 0.25 <= gap_pct <= 1.35:
                conviction += 14
            elif gap_pct > 2.0:
                conviction -= 15  # Over-extended gap penalty

            # Tight 5-min candle (0.35% to 1.15%) gets bonus points
            if 0.35 <= candle_pct <= 1.15:
                conviction += 10

            # High Institutional RVOL bonus
            if rvol >= 2.2:
                conviction += 10
            elif rvol >= 1.5:
                conviction += 5

            conviction = min(max(conviction, 40), 98)

            all_scanned.append({
                "symbol": ticker.replace(".NS", ""),
                "sector": sector,
                "prev_close": round(prev_close, 2),
                "prev_high": round(prev_high, 2),
                "prev_low": round(prev_low, 2),
                "open": round(open_price, 2),
                "orb_high": round(orb_high, 2),
                "orb_low": round(orb_low, 2),
                "ltp": round(ltp, 2),
                "rvol": max(rvol, 1.0),
                "setup": setup_tag,
                "conviction": conviction,
                "updated_at": now_ist
            })
        except Exception as e:
            print(f"Skipped {ticker}: {e}")

    # Sort by Highest Conviction Accuracy first
    all_scanned.sort(key=lambda x: (x["conviction"], x["rvol"]), reverse=True)
    top_picks = all_scanned[:8]

    with open("orb_picks.json", "w", encoding="utf-8") as f:
        json.dump(top_picks, f, indent=2)
    print(f"Saved Top {len(top_picks)} High-Conviction F&O Stocks at {now_ist}")

if __name__ == "__main__":
    run_scanner()
