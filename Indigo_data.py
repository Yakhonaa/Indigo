import os
import pandas as pd
import requests
from datetime import datetime

# 1. Capital.com API setup (see https://open-api.capital.com/#section/Authentication/How-to-start-new-session)
# Session requires encrypted password: GET encryptionKey → encrypt API key password → POST /session → use CST + X-SECURITY-TOKEN for prices.
# Settings > API integrations > Generate new key. identifier = login (email), password = API key custom password.
API_KEY = os.environ.get("CAPITAL_API_KEY", "57CF90TwlRp8zCfj")
IDENTIFIER = os.environ.get("CAPITAL_IDENTIFIER", "karambit.max@gmail.com")
PASSWORD = os.environ.get("CAPITAL_PASSWORD", "Maxim*202010")

# Live = real account. Demo = demo account only (no real money).
BASE_URL = "https://api-capital.backend-capital.com/"        # Live (real account)
# BASE_URL = "https://demo-api-capital.backend-capital.com/" # Demo

# 2. Input your date strings and instrument here
start_date = "2026-01-29"
end_date = "2026-01-30"
# Capital.com epic for Silver (search at GET /markets?searchTerm=silver if unsure)
epic = "SILVER"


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


def fetch_historical_prices(epic, start, end, resolution="MINUTE_5", cst=None, security_token=None, max_per_request=1000):
    """
    Fetch OHLC prices from Capital.com. Paginates automatically if range exceeds max_per_request bars.
    Date format: YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS
    """
    if cst is None or security_token is None:
        cst, security_token = create_session()
    url = f"{BASE_URL.rstrip('/')}/api/v1/prices/{epic}"
    from_ = start if "T" in start else f"{start}T00:00:00"
    to_ = end if "T" in end else f"{end}T23:59:59"
    headers = {"CST": cst, "X-SECURITY-TOKEN": security_token}
    all_prices = []
    current_from = from_
    instrument_type = ""
    while True:
        params = {"resolution": resolution, "from": current_from, "to": to_, "max": max_per_request}
        resp = requests.get(url, params=params, headers=headers, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        instrument_type = data.get("instrumentType", "")
        prices = data.get("prices", [])
        if not prices:
            break
        all_prices.extend(prices)
        if len(prices) < max_per_request:
            break
        last_ts = prices[-1].get("snapshotTimeUTC") or prices[-1].get("snapshotTime", "")
        if not last_ts:
            break
        current_from = last_ts.replace("Z", "") if "Z" in last_ts else last_ts
    return all_prices, instrument_type


def fetch_silver_data(epic, start, end):
    print(f"Fetching 5-minute bars for {epic} from {start} to {end}...")
    try:
        cst, security_token = create_session()
        prices, _ = fetch_historical_prices(epic, start, end, resolution="MINUTE_5", cst=cst, security_token=security_token)

        if not prices:
            print("No data found for this range.")
            return

        # Store raw bid and ask for each OHLC column (no mid or other manipulation)
        data_list = []
        for bar in prices:
            ts = bar.get("snapshotTimeUTC") or bar.get("snapshotTime", "")
            try:
                s = ts.replace("Z", "+00:00") if isinstance(ts, str) else ts
                dt = datetime.fromisoformat(s) if s else None
                if dt is not None and dt.tzinfo is not None:
                    dt = dt.replace(tzinfo=None)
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
        df = df.sort_values("timestamp").reset_index(drop=True)

        file_name = f"silver_{start}_to_{end}.csv"
        indicators_df = add_indicators(df, ["MA"])
        indicators_df.to_csv(file_name, index=False)
        print(f"Saved {len(indicators_df)} rows to {file_name}")

    except requests.HTTPError as e:
        print(f"HTTP Error: {e}")
        if e.response is not None:
            print(e.response.text)
    except Exception as e:
        print(f"Error: {e}")


def add_indicators(df, indicators_to_include, ma_period=60, ema_period=20, bb_period=20, bb_std=2):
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

    max_warmup = max(lookbacks)
    cleaned_df = working_df.iloc[max_warmup:].copy()
    return cleaned_df


if __name__ == "__main__":
    fetch_silver_data(epic, start_date, end_date)
