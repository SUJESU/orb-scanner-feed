import json
import yfinance as yf
import pandas as pd
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))

WATCHLIST = [
    ("TATASTEEL.NS", "NIFTY METAL"),
    ("ICICIBANK.NS", "NIFTY BANK"),
    ("INFY.NS", "NIFTY IT"),
    ("RELIANCE.NS", "NIFTY ENERGY"),
    ("SBIN.NS", "NIFTY BANK"),
    ("TATAMOTORS.NS", "NIFTY AUTO"),
    ("AXISBANK.NS", "NIFTY BANK"),
    ("HDFCBANK.NS", "NIFTY BANK"),
    ("LT.NS", "NIFTY INFRA"),
    ("BAJFINANCE.NS", "NIFTY FIN"),
    ("SUNPHARMA.NS", "NIFTY PHARMA"),
    ("MARUTI.NS", "NIFTY AUTO"),
    ("WIPRO.NS", "NIFTY IT"),
    ("HINDALCO.NS", "NIFTY METAL"),
    ("ADANIENT.NS", "NIFTY METAL"),
]

def run_scanner():
    results = []
    now_ist = datetime.now(IST).isoformat()

    for ticker, sector in WATCHLIST:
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

            daily["Range"] = daily["High"] - daily["Low"]
            is_nr7 = bool(daily["Range"].iloc[-2] == daily["Range"].iloc[-8:-1].min())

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

            avg_vol = daily["Volume"].iloc[-8:-1].mean() / 75
            first_5m_vol = float(first_5m["Volume"])
            rvol = round(first_5m_vol / avg_vol, 2) if avg_vol > 0 else 1.5

            setup_tag = "nr7" if is_nr7 else ("hvc" if rvol >= 2.0 else "live")

            results.append({
                "symbol": ticker.replace(".NS", ""),
                "sector": sector,
                "prev_close": round(prev_close, 2),
                "prev_high": round(prev_high, 2),
                "prev_low": round(prev_low, 2),
                "open": round(open_price, 2),
                "orb_high": round(orb_high, 2),
                "orb_low": round(orb_low, 2),
                "ltp": round(ltp, 2),
                "rvol": max(rvol, 1.2),
                "setup": setup_tag,
                "updated_at": now_ist
            })
        except Exception as e:
            print(f"Skipped {ticker}: {e}")

    with open("orb_picks.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"Saved {len(results)} stocks at {now_ist}")

if __name__ == "__main__":
    run_scanner()
