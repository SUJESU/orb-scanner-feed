import json
import yfinance as yf
import pandas as pd
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))

# முழு Nifty 50 + டாப் Liquid F&O Intraday Stocks (Buy & Short Sell இரண்டிற்கும் ஏற்றவை)
FNO_WATCHLIST = [
    ("RELIANCE.NS", "NIFTY ENERGY"),
    ("TCS.NS", "NIFTY IT"),
    ("HDFCBANK.NS", "NIFTY BANK"),
    ("ICICIBANK.NS", "NIFTY BANK"),
    ("INFY.NS", "NIFTY IT"),
    ("SBIN.NS", "NIFTY BANK"),
    ("BHARTIARTL.NS", "NIFTY TELECOM"),
    ("ITC.NS", "NIFTY FMCG"),
    ("KOTAKBANK.NS", "NIFTY BANK"),
    ("LT.NS", "NIFTY INFRA"),
    ("AXISBANK.NS", "NIFTY BANK"),
    ("HINDUNILVR.NS", "NIFTY FMCG"),
    ("BAJFINANCE.NS", "NIFTY FIN"),
    ("MARUTI.NS", "NIFTY AUTO"),
    ("SUNPHARMA.NS", "NIFTY PHARMA"),
    ("TATAMOTORS.NS", "NIFTY AUTO"),
    ("TATASTEEL.NS", "NIFTY METAL"),
    ("NTPC.NS", "NIFTY ENERGY"),
    ("M&M.NS", "NIFTY AUTO"),
    ("POWERGRID.NS", "NIFTY ENERGY"),
    ("TITAN.NS", "NIFTY CONSUMER"),
    ("ULTRACEMCO.NS", "NIFTY CEMENT"),
    ("ADANIENT.NS", "NIFTY METAL"),
    ("ADANIPORTS.NS", "NIFTY INFRA"),
    ("BAJAJFINSV.NS", "NIFTY FIN"),
    ("WIPRO.NS", "NIFTY IT"),
    ("HCLTECH.NS", "NIFTY IT"),
    ("TECHM.NS", "NIFTY IT"),
    ("ONGC.NS", "NIFTY ENERGY"),
    ("COALINDIA.NS", "NIFTY ENERGY"),
    ("HINDALCO.NS", "NIFTY METAL"),
    ("JSWSTEEL.NS", "NIFTY METAL"),
    ("GRASIM.NS", "NIFTY CEMENT"),
    ("INDUSINDBK.NS", "NIFTY BANK"),
    ("CIPLA.NS", "NIFTY PHARMA"),
    ("DRREDDY.NS", "NIFTY PHARMA"),
    ("DIVISLAB.NS", "NIFTY PHARMA"),
    ("APOLLOHOSP.NS", "NIFTY HEALTH"),
    ("EICHERMOT.NS", "NIFTY AUTO"),
    ("HEROMOTOCO.NS", "NIFTY AUTO"),
    ("BAJAJ-AUTO.NS", "NIFTY AUTO"),
    ("BRITANNIA.NS", "NIFTY FMCG"),
    ("NESTLEIND.NS", "NIFTY FMCG"),
    ("TATACONSUM.NS", "NIFTY FMCG"),
    ("ASIANPAINT.NS", "NIFTY CONSUMER"),
    ("BPCL.NS", "NIFTY ENERGY"),
    ("SHRIRAMFIN.NS", "NIFTY FIN"),
    ("BEL.NS", "NIFTY DEFENCE"),
    ("TRENT.NS", "NIFTY RETAIL"),
    ("HAL.NS", "NIFTY DEFENCE"),
    ("BANKBARODA.NS", "NIFTY BANK"),
    ("PNB.NS", "NIFTY BANK"),
    ("DLF.NS", "NIFTY REALTY"),
    ("VEDL.NS", "NIFTY METAL"),
    ("ZOMATO.NS", "NIFTY TECH"),
]

def run_scanner():
    all_scanned = []
    now_ist = datetime.now(IST).isoformat()

    for ticker, sector in FNO_WATCHLIST:
        try:
            # 1. முந்தைய 10 நாட்களின் Daily Data (NR7 & Prev High/Low)
            daily = yf.download(ticker, period="10d", interval="1d", progress=False)
            if len(daily) < 8:
                continue
            if isinstance(daily.columns, pd.MultiIndex):
                daily.columns = daily.columns.get_level_values(0)

            prev_day = daily.iloc[-2]
            prev_close = float(prev_day["Close"])
            prev_high = float(prev_day["High"])
            prev_low = float(prev_day["Low"])

            # NR7 Compression Check (கடந்த 7 நாட்களில் மிகக் குறைந்த ரேஞ்ச்)
            daily["Range"] = daily["High"] - daily["Low"]
            is_nr7 = bool(daily["Range"].iloc[-2] == daily["Range"].iloc[-8:-1].min())

            # Inside Bar Check (நேற்றைய கேண்டில் முந்தைய நாளுக்கு உள்ளேயே இருந்தால்)
            day_before = daily.iloc[-3]
            is_inside = bool(prev_high <= float(day_before["High"]) and prev_low >= float(day_before["Low"]))

            # 2. இன்றைய 5-நிமிட Opening Range (9:15 - 9:20 AM)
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

            # Relative Volume (RVOL) கணக்கீடு
            avg_vol = daily["Volume"].iloc[-8:-1].mean() / 75
            first_5m_vol = float(first_5m["Volume"])
            rvol = round(first_5m_vol / avg_vol, 2) if avg_vol > 0 else 1.2

            if is_nr7:
                setup_tag = "nr7"
            elif is_inside:
                setup_tag = "inside"
            elif rvol >= 1.8:
                setup_tag = "hvc"
            else:
                setup_tag = "live"

            # Momentum Score: NR7/Inside Bar + High RVOL ஸ்டாக்ஸுக்கு முன்னுரிமை
            score = rvol + (1.5 if is_nr7 else 0) + (1.0 if is_inside else 0)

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
                "updated_at": now_ist,
                "_score": score
            })
        except Exception as e:
            print(f"Skipped {ticker}: {e}")

    # 55 F&O ஸ்டாக்ஸில் சிறந்த டாப் 15 Momentum ஸ்டாக்ஸை மட்டும் வரிசைப்படுத்துதல்
    all_scanned.sort(key=lambda x: x["_score"], reverse=True)
    top_picks = all_scanned[:15]
    for item in top_picks:
        item.pop("_score", None)

    with open("orb_picks.json", "w", encoding="utf-8") as f:
        json.dump(top_picks, f, indent=2)
    print(f"Scanned {len(all_scanned)} F&O stocks -> Saved Top {len(top_picks)} at {now_ist}")

if __name__ == "__main__":
    run_scanner()
