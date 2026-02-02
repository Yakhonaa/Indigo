import pandas as pd
from massive import RESTClient
from datetime import datetime

# 1. Setup
API_KEY = "Z2NMST6Oqr8CmxW_yxu47RAL4FXaqpin"
client = RESTClient(API_KEY)

# 2. Input your date strings here
start_date = "2026-01-29"
end_date = "2026-01-30"
ticker = "C:XAGUSD"

def fetch_silver_data(ticker, start, end):
    print(f"Fetching 5-minute bars for {ticker} from {start} to {end}...")
    
    try:
        # 3. Requesting the aggregate data
        # Massive handles the range between 'from_' and 'to'
        aggs = client.list_aggs(
            ticker=ticker,
            multiplier=5,
            timespan="minute",
            from_=start,
            to=end,
            limit=50000 # High limit to ensure we get all bars in the range
        )

        # 4. Parse the generator object into a list
        data_list = []
        for bar in aggs:
            data_list.append({
                'timestamp': datetime.fromtimestamp(bar.timestamp / 1000.0),
                'open': round(bar.open, 2),
                'high': round(bar.high, 2),
                'low': round(bar.low, 2),
                'close': round(bar.close, 2),
                'volume': round(bar.volume, 2)
            })

        if not data_list:
            print("No data found for this range.")
            return

        # 5. Save to CSV
        df = pd.DataFrame(data_list)
        # Standardize column order: ohlcvt
        df = df[['open', 'high', 'low', 'close', 'volume', 'timestamp']]
        
        file_name = f"silver_{start}_to_{end}.csv"
        indicators_df = add_indicators(df, ["MA"])
        indicators_df.to_csv(file_name, index=False)
        #df.to_csv(file_name, index=False)
        print(f"Saved {len(indicators_df)} rows to {file_name}")

    except Exception as e:
        print(f"Error: {e}")


def add_indicators(df, indicators_to_include, ma_period=60, ema_period=20, bb_period=20, bb_std=2):
    # Create a copy to avoid modifying the original dataframe
    working_df = df.copy()
    
    # Track the maximum lookback to trim the "empty" rows at the start
    lookbacks = [0]

    # 1. Simple Moving Average (MA)
    if 'MA' in indicators_to_include:
        working_df['MA'] = working_df['close'].rolling(window=ma_period).mean().round(2)
        lookbacks.append(ma_period)

    # 2. Exponential Moving Average (EMA)
    if 'EMA' in indicators_to_include:
        working_df['EMA'] = working_df['close'].ewm(span=ema_period, adjust=False).mean()
        lookbacks.append(ema_period)

    # 3. Bollinger Bands (BB)
    if 'BB' in indicators_to_include:
        sma = working_df['close'].rolling(window=bb_period).mean()
        std = working_df['close'].rolling(window=bb_period).std()
        working_df['BB_upper'] = sma + (std * bb_std)
        working_df['BB_lower'] = sma - (std * bb_std)
        working_df['BB_mid'] = sma
        lookbacks.append(bb_period)

    # --- Trimming Logic ---
    # Find the largest period used to identify how many rows to drop
    max_warmup = max(lookbacks)
    
    # Drop the initial rows where indicators couldn't be calculated
    # We subtract 1 because the Nth bar is the first one with a valid calculation
    cleaned_df = working_df.iloc[max_warmup:].copy()
    
    return cleaned_df


fetch_silver_data(ticker, start_date, end_date)