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

def get_market_session(now_dt):
    # Weekday check (0=Mon .. 4=Fri)
    if now_dt.weekday() >= 5:
        return "EVENING_NEXT_DAY"
    mins = now_dt.hour * 60 + now_dt.minute
    # 9:08 AM (548) to 9:19 AM (559) -> Pre-Open Completed
    if 548 <= mins <= 559:
        return "PRE_OPEN_READY"
    # 9:20 AM (560) to 3:30 PM (930) -> Live 5-Min ORB Session
    if 560 <= mins <= 930:
        return "LIVE_5M_ORB"
    # After 3:30 PM or Before 9:08 AM -> Next Trading Day Prep
    return "EVENING_NEXT_DAY"

def run_scanner():
    all_scanned = []
    now_dt = datetime.now(IST)
    now_ist = now_dt.isoformat()
    session = get_market_session(now_dt)

    for ticker, sector in FNO_WATCHLIST:
        try:
            daily = yf.download(ticker, period="12d", interval="1d", progress=False)
            if len(daily) < 8:
                continue
            if isinstance(daily.columns, pd.MultiIndex):
                daily.columns = daily.columns.get_level_values(0)

            daily["Range"] = daily["High"] - daily["Low"]

            if session == "EVENING_NEXT_DAY":
                # இன்று முடிந்த கேண்டிலை வைத்து நாளைக்கான NR7 / Inside Bar கணிப்பு
                target_day = daily.iloc[-1]
                prev_day = daily.iloc[-2]
                is_nr7 = bool(daily["Range"].iloc[-1] == daily["Range"].iloc[-7:].min())
                is_inside = bool(float(target_day["High"]) <= float(prev_day["High"]) and float(target_day["Low"]) >= float(prev_day["Low"]))

                prev_close = float(target_day["Close"])
                prev_high = float(target_day["High"])
                prev_low = float(target_day["Low"])
                open_price = prev_close
                orb_high = prev_high
                orb_low = prev_low
                ltp = prev_close

                avg_vol = daily["Volume"].iloc[-8:-1].mean()
                rvol = round(float(target_day["Volume"]) / avg_vol, 2) if avg_vol > 0 else 1.2
                setup_tag = "nr7" if is_nr7 else ("inside" if is_inside else "hvc")

            elif session == "PRE_OPEN_READY":
                # காலை 9:08 AM Pre-Open முடிந்தவுடன் Opening Gap சரிபார்ப்பு
                prev_day = daily.iloc[-2]
                day_before = daily.iloc[-3]
                prev_close = float(prev_day["Close"])
                prev_high = float(prev_day["High"])
                prev_low = float(prev_day["Low"])
                is_nr7 = bool(daily["Range"].iloc[-2] == daily["Range"].iloc[-8:-1].min())
                is_inside = bool(prev_high <= float(day_before["High"]) and prev_low >= float(day_before["Low"]))

                # இன்றைய Pre-Open விலை (இல்லையெனில் prev_close)
                today_row = daily.iloc[-1]
                open_price = float(today_row["Open"]) if float(today_row["Open"]) > 0 else prev_close
                orb_high = prev_high
                orb_low = prev_low
                ltp = open_price
                rvol = 2.0 if is_nr7 else 1.6
                setup_tag = "premarket"

            else:
                # LIVE_5M_ORB (காலை 9:20 AM-க்குப் பிறகு)
                prev_day = daily.iloc[-2]
                day_before = daily.iloc[-3]
                prev_close = float(prev_day["Close"])
                prev_high = float(prev_day["High"])
                prev_low = float(prev_day["Low"])
                is_nr7 = bool(daily["Range"].iloc[-2] == daily["Range"].iloc[-8:-1].min())
                is_inside = bool(prev_high <= float(day_before["High"]) and prev_low >= float(day_before["Low"]))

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
                rvol = round(float(first_5m["Volume"]) / avg_vol, 2) if avg_vol > 0 else 1.3
                setup_tag = "nr7" if is_nr7 else ("inside" if is_inside else ("hvc" if rvol >= 1.8 else "live"))

            # Conviction Accuracy Score
            gap_pct = abs((open_price - prev_close) / prev_close) * 100 if prev_close > 0 else 0
            conviction = 55
            if is_nr7:
                conviction += 20
            elif is_inside:
                conviction += 15
            if 0.20 <= gap_pct <= 1.40:
                conviction += 12
            elif gap_pct > 2.0:
                conviction -= 12
            if rvol >= 2.0:
                conviction += 10
            elif rvol >= 1.4:
                conviction += 5

            conviction = min(max(conviction, 45), 98)

            all_scanned.append({
                "symbol": ticker.replace(".NS", ""),
                "sector": sector,
                "session": session,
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

    all_scanned.sort(key=lambda x: (x["conviction"], x["rvol"]), reverse=True)
    top_picks = all_scanned[:8]

    with open("orb_picks.json", "w", encoding="utf-8") as f:
        json.dump(top_picks, f, indent=2)
    print(f"Session={session} | Top {len(top_picks)} stocks saved at {now_ist}")

if __name__ == "__main__":
    run_scanner()
