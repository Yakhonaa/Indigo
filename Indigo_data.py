import os
import time
import pandas as pd
import requests
from datetime import datetime, timedelta

# 1. Capital.com API setup (see https://open-api.capital.com/#section/Authentication/How-to-start-new-session)
# Session requires encrypted password: GET encryptionKey → encrypt API key password → POST /session → use CST + X-SECURITY-TOKEN for prices.
# Settings > API integrations > Generate new key. identifier = login (email), password = API key custom password.
API_KEY = os.environ.get("CAPITAL_API_KEY", "57CF90TwlRp8zCfj")
IDENTIFIER = os.environ.get("CAPITAL_IDENTIFIER", "karambit.max@gmail.com")
PASSWORD = os.environ.get("CAPITAL_PASSWORD", "Maxim*202010")

# Live = real account. Demo = demo account only (no real money).
BASE_URL = "https://api-capital.backend-capital.com/"        # Live (real account)
# BASE_URL = "https://demo-api-capital.backend-capital.com/" # Demo

# 2. Settings
# Optional shift applied to saved timestamps (hours)
# Set to your local offset if your platform shows local time.
TIMEZONE_OFFSET_HOURS = 2
# RSI price source: "mid", "bid", or "ask"
RSI_PRICE = "mid"


def _get_encryption_key():
    """GET /session/encryptionKey — only needs X-CAP-API-KEY. Returns (encryptionKey, timeStamp)."""
    url = f"{BASE_URL.rstrip('/')}/api/v1/session/encryptionKey"
    headers = {"X-CAP-API-KEY": API_KEY}
    resp = requests.get(url, headers=headers, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    return data["encryptionKey"], data["timeStamp"]


def _encrypt_password(encryption_key_b64, timestamp, password):
    """
    Encrypt API key password per Capital.com docs:
    input = base64(password + "|" + timestamp), then RSA encrypt with their public key, then base64.
    https://open-api.capital.com/#section/Authentication/How-to-start-new-session
    """
    import base64
    try:
        from cryptography.hazmat.primitives.serialization import load_der_public_key
        from cryptography.hazmat.primitives.asymmetric import padding
    except ImportError:
        raise ImportError("pip install cryptography (required for session)") from None

    raw = f"{password}|{timestamp}"
    payload_b64 = base64.b64encode(raw.encode("utf-8")).decode("ascii")
    key_der = base64.b64decode(encryption_key_b64)
    public_key = load_der_public_key(key_der)
    encrypted = public_key.encrypt(payload_b64.encode("utf-8"), padding.PKCS1v15())
    return base64.b64encode(encrypted).decode("ascii")


def create_session():
    """
    Create session per official docs: encryption key → encrypt API key password → POST /session.
    Returns (CST, X-SECURITY-TOKEN) for use in prices and other endpoints.
    """
    enc_key, ts = _get_encryption_key()
    enc_password = _encrypt_password(enc_key, ts, PASSWORD)
    url = f"{BASE_URL.rstrip('/')}/api/v1/session"
    headers = {"X-CAP-API-KEY": API_KEY, "Content-Type": "application/json"}
    payload = {
        "identifier": IDENTIFIER,
        "password": enc_password,
        "encryptedPassword": True,
    }
    resp = requests.post(url, json=payload, headers=headers, timeout=30)
    resp.raise_for_status()
    cst = resp.headers.get("CST")
    security_token = resp.headers.get("X-SECURITY-TOKEN")
    if not cst or not security_token:
        raise ValueError("Session response missing CST or X-SECURITY-TOKEN headers")
    return cst, security_token


# Minutes per bar for pagination (next page starts after last bar)
_RESOLUTION_MINUTES = {"MINUTE": 1, "MINUTE_5": 5, "MINUTE_15": 15, "HOUR": 60}


def fetch_historical_prices(epic, start, end, resolution="MINUTE_5", cst=None, security_token=None, max_per_request=999):
    """
    Fetch OHLC prices from Capital.com. Paginates automatically when range exceeds max_per_request (1000) bars.
    Date format matches API: YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS (no Z suffix).
    """
    if cst is None or security_token is None:
        cst, security_token = create_session()
    url = f"{BASE_URL.rstrip('/')}/api/v1/prices/{epic}"
    from_str = start if "T" in start else f"{start}T00:00:00"
    to_str = end if "T" in end else f"{end}T23:59:59"
    try:
        start_dt = datetime.fromisoformat(from_str.replace("Z", ""))
        end_dt = datetime.fromisoformat(to_str.replace("Z", ""))
    except (ValueError, TypeError):
        start_dt = datetime.fromisoformat(from_str[:10] + "T00:00:00")
        end_dt = datetime.fromisoformat(to_str[:10] + "T23:59:59")
    headers = {"X-SECURITY-TOKEN": security_token, "CST": cst}
    all_prices = []
    instrument_type = ""
    period_minutes = _RESOLUTION_MINUTES.get(resolution, 5)
    window_minutes = max_per_request * period_minutes
    page = 0
    while True:
        # Each page: from = original_start + (page * bars * period), to = original_start + ((page+1) * bars * period)
        page_from_dt = start_dt + timedelta(minutes=page * window_minutes)
        if page_from_dt >= end_dt:
            break
        page_to_dt = min(end_dt, start_dt + timedelta(minutes=(page + 1) * window_minutes))
        current_from = page_from_dt.strftime("%Y-%m-%dT%H:%M:%S")
        request_to = page_to_dt.strftime("%Y-%m-%dT%H:%M:%S")
        page += 1
        params = {"resolution": resolution, "max": max_per_request, "from": current_from, "to": request_to}
        resp = requests.get(url, params=params, headers=headers, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        instrument_type = data.get("instrumentType", "")
        prices = data.get("prices", [])
        if not prices:
            break
        all_prices.extend(prices)
        if page > 1:
            print(f"  page {page}: {len(prices)} bars, total {len(all_prices)}")
        # Keep requesting pages until next window would start at or after end_dt (don't stop just because API returned < max)
    return all_prices, instrument_type


def _bars_to_df(prices):
    """Build OHLC bid/ask DataFrame from API prices list (no indicators)."""
    data_list = []
    for bar in prices:
        ts = bar.get("snapshotTimeUTC") or bar.get("snapshotTime", "")
        try:
            s = ts.replace("Z", "+00:00") if isinstance(ts, str) else ts
            dt = datetime.fromisoformat(s) if s else None
            if dt is not None and dt.tzinfo is not None:
                dt = dt.replace(tzinfo=None)
            if dt is not None and TIMEZONE_OFFSET_HOURS:
                dt = dt + timedelta(hours=TIMEZONE_OFFSET_HOURS)
        except (ValueError, TypeError):
            dt = ts
        data_list.append({
            "open_bid": round(bar["openPrice"]["bid"], 2),
            "open_ask": round(bar["openPrice"]["ask"], 2),
            "high_bid": round(bar["highPrice"]["bid"], 2),
            "high_ask": round(bar["highPrice"]["ask"], 2),
            "low_bid": round(bar["lowPrice"]["bid"], 2),
            "low_ask": round(bar["lowPrice"]["ask"], 2),
            "close_bid": round(bar["closePrice"]["bid"], 2),
            "close_ask": round(bar["closePrice"]["ask"], 2),
            "volume": round(bar.get("lastTradedVolume", 0), 2),
            "timestamp": dt,
        })
    df = pd.DataFrame(data_list)
    df = df[["open_bid", "open_ask", "high_bid", "high_ask", "low_bid", "low_ask", "close_bid", "close_ask", "volume", "timestamp"]]
    return df.sort_values("timestamp").reset_index(drop=True)


def fetch_maintain_data(epic, start, end, cst=None, security_token=None, file_start=None, file_end=None):
    """Download 5-minute bars for SL/TP carousel. Uses start/end for API; file name uses file_start/file_end if given."""
    if cst is None or security_token is None:
        cst, security_token = create_session()
    prices, _ = fetch_historical_prices(epic, start, end, resolution="MINUTE_5", cst=cst, security_token=security_token)
    df = _bars_to_df(prices)
    name_start = file_start if file_start is not None else (start[:10] if "T" in start else start)
    name_end = file_end if file_end is not None else (end[:10] if "T" in end else end)
    file_name = f"maintain_{epic}_{name_start}_to_{name_end}.csv"
    df.to_csv(file_name, index=False)
    print(f"Saved {len(df)} rows to {file_name}")
    return file_name


def fetch_silver_data(epic, start, end, main_resolution, main_minutes):
    """Fetch main bars (logic) and 5-minute bars (maintenance). Maintain starts at first main bar so times align."""
    cst, security_token = create_session()
    prices, _ = fetch_historical_prices(epic, start, end, resolution=main_resolution, cst=cst, security_token=security_token)
    df = _bars_to_df(prices)

    ma_period, ema_period, bb_period, bb_std, rsi_period = 10, 20, 20, 2, 14
    indicators_parameters = {
        "MA": f"{ma_period}",
        "EMA": f"{ema_period}",
        "BB": f"{bb_period}_{bb_std}",
        "RSI": f"{rsi_period}",
    }
    used_indicators = ["RSI", "BB", "MA"]
    indicators_name = "_".join([f"{x}_{indicators_parameters[x]}" for x in used_indicators])

    indicators_df = add_indicators(
        df, used_indicators, ma_period, ema_period, bb_period, bb_std, rsi_period
    )


    file_name = f"{epic}_{main_minutes}_{start}_to_{end}_{indicators_name}.csv"
    indicators_df.to_csv(file_name, index=False)
    print(f"Saved {len(indicators_df)} rows to {file_name}")
    first_ts = indicators_df.iloc[0]["timestamp"]
    maintain_from = first_ts.strftime("%Y-%m-%dT%H:%M:%S") if hasattr(first_ts, "strftime") else str(first_ts).replace(" ", "T")[:19]
    end_iso = end if "T" in end else f"{end}T23:59:59"
    fetch_maintain_data(epic, maintain_from, end_iso, cst=cst, security_token=security_token, file_start=start, file_end=end)


def add_indicators(df, indicators_to_include, ma_period, ema_period, bb_period, bb_std, rsi_period):
    working_df = df.copy()
    lookbacks = [0]

    # All indicators use bid price (close_bid) only
    if "MA" in indicators_to_include:
        working_df["MA"] = working_df["close_bid"].rolling(window=ma_period).mean().round(2)
        lookbacks.append(ma_period)
    if "EMA" in indicators_to_include:
        working_df["EMA"] = working_df["close_bid"].ewm(span=ema_period, adjust=False).mean()
        lookbacks.append(ema_period)
    if "BB" in indicators_to_include:
        sma = working_df["close_bid"].rolling(window=bb_period).mean()
        std = working_df["close_bid"].rolling(window=bb_period).std()
        working_df["BB_upper"] = sma + (std * bb_std)
        working_df["BB_lower"] = sma - (std * bb_std)
        working_df["BB_mid"] = sma
        lookbacks.append(bb_period)
    if "RSI" in indicators_to_include:
        if RSI_PRICE.lower() == "ask":
            rsi_series = working_df["close_ask"]
        elif RSI_PRICE.lower() == "bid":
            rsi_series = working_df["close_bid"]
        else:
            rsi_series = (working_df["close_bid"] + working_df["close_ask"]) / 2
        working_df["RSI"] = _rsi_wilder(rsi_series, rsi_period)
        lookbacks.append(rsi_period + 1)

    max_warmup = max(lookbacks)
    cleaned_df = working_df.iloc[max_warmup:].copy()
    return cleaned_df


def _rsi_wilder(series, period):
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.rolling(window=period, min_periods=period).mean()
    avg_loss = loss.rolling(window=period, min_periods=period).mean()
    rsi = pd.Series(index=series.index, dtype=float)
    ag = None
    al = None
    for i in range(len(series)):
        if i < period:
            continue
        if i == period:
            ag = avg_gain.iloc[i]
            al = avg_loss.iloc[i]
        else:
            ag = (ag * (period - 1) + gain.iloc[i]) / period
            al = (al * (period - 1) + loss.iloc[i]) / period
        if al is None or pd.isna(al):
            continue
        if al == 0:
            rsi.iloc[i] = 100
        else:
            rs = ag / al
            rsi.iloc[i] = 100 - (100 / (1 + rs))
    return rsi




if __name__ == "__main__":
    start_date = "2025-11-01"
    end_date = "2026-02-01"
    epic = "USDJPY"
    # Main timeframe for strategy bars (set to "HOUR" + 60 for 1H data)
    MAIN_RESOLUTION = "HOUR"
    MAIN_MINUTES = 60
    # Example: set MAIN_RESOLUTION = "HOUR" and MAIN_MINUTES = 60 for 1H bars
    fetch_silver_data(epic, start_date, end_date, MAIN_RESOLUTION, MAIN_MINUTES)
