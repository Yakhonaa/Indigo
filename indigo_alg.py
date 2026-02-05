import csv
import os
from datetime import datetime
import time
from typing import Sized

import pandas as pd
from matplotlib import pyplot as plt

from squeeze_rsi_strat import Strategy
strategy = Strategy()

balance = strategy.balance
initial_balance = balance
balance_list = []
sub_bars_by_5m = []
positions_outcomes = []
wins = 0
losses = 0

def _parse_ts(ts):
    if ts is None:
        return None
    return pd.Timestamp(ts)

def build_sub_bars_by_5m(rows_5m, rows_1m, main_minutes):
    out = []
    for i in range(len(rows_5m)):
        t_start = _parse_ts(rows_5m[i]["timestamp"])
        t_end = _parse_ts(rows_5m[i + 1]["timestamp"]) if i + 1 < len(rows_5m) else t_start + pd.Timedelta(minutes=main_minutes)
        chunk = [r for r in rows_1m if t_start <= _parse_ts(r["timestamp"]) < t_end]
        out.append(chunk)
    return out


def _safe_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _close_for_rsi_from_row(row):
    close_bid = _safe_float(row.get("close_bid"))
    close_ask = _safe_float(row.get("close_ask"))
    if RSI_PRICE.lower() == "ask":
        return close_ask if close_ask is not None else close_bid
    if RSI_PRICE.lower() == "bid":
        return close_bid
    if close_bid is None or close_ask is None:
        return close_bid
    return (close_bid + close_ask) / 2


def _build_dynamic_bar(bars):
    first = bars[0]
    last = bars[-1]
    high_bid = max(_safe_float(b["high_bid"]) for b in bars)
    high_ask = max(_safe_float(b["high_ask"]) for b in bars)
    low_bid = min(_safe_float(b["low_bid"]) for b in bars)
    low_ask = min(_safe_float(b["low_ask"]) for b in bars)
    volume = sum(_safe_float(b.get("volume", 0)) or 0 for b in bars)
    return {
        "open_bid": _safe_float(first["open_bid"]),
        "open_ask": _safe_float(first["open_ask"]),
        "high_bid": high_bid,
        "high_ask": high_ask,
        "low_bid": low_bid,
        "low_ask": low_ask,
        "close_bid": _safe_float(last["close_bid"]),
        "close_ask": _safe_float(last["close_ask"]),
        "volume": volume,
        "timestamp": last["timestamp"],
    }


def _calc_indicators(close_series, used_indicators):
    s = pd.Series(close_series, dtype=float)
    out = {}
    if "MA" in used_indicators and len(s) >= ma_period:
        out["MA"] = s.rolling(window=ma_period).mean().iloc[-1]
    if "EMA" in used_indicators and len(s) >= ema_period:
        out["EMA"] = s.ewm(span=ema_period, adjust=False).mean().iloc[-1]
    if "BB" in used_indicators and len(s) >= bb_period:
        sma = s.rolling(window=bb_period).mean()
        std = s.rolling(window=bb_period).std()
        out["BB_upper"] = (sma + std * bb_std).iloc[-1]
        out["BB_lower"] = (sma - std * bb_std).iloc[-1]
        out["BB_mid"] = sma.iloc[-1]
    if "RSI" in used_indicators and len(s) >= rsi_period + 1:
        rsi_series = _rsi_wilder(s, rsi_period)
        if not rsi_series.empty:
            out["RSI"] = rsi_series.iloc[-1]
    return out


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




def _indicator_lookback(used_indicators):
    lookback = 0
    if "MA" in used_indicators:
        lookback = max(lookback, ma_period)
    if "EMA" in used_indicators:
        lookback = max(lookback, ema_period)
    if "BB" in used_indicators:
        lookback = max(lookback, bb_period)
    if "RSI" in used_indicators:
        lookback = max(lookback, rsi_period + 1)
    return lookback


def _extract_indicators(row, used_indicators):
    if row is None:
        return {}
    out = {}
    keys = []
    if "MA" in used_indicators:
        keys.append("MA")
    if "EMA" in used_indicators:
        keys.append("EMA")
    if "BB" in used_indicators:
        keys.extend(["BB_upper", "BB_lower", "BB_mid"])
    if "RSI" in used_indicators:
        keys.append("RSI")
    for key in keys:
        if key in row and row[key] != "":
            out[key] = _safe_float(row[key])
    return out


def dynamic_data(rows_5m, row_idx, bars_so_far, used_indicators):
    # Avoid "future leak": for the first 5m bar, use previous main-bar indicators only.
    prev_main = rows_5m[row_idx - 1] if row_idx > 0 else None
    if len(bars_so_far) <= 1:
        dynamic_bar = dict(prev_main) if prev_main is not None else dict(rows_5m[0])
        dynamic_bar.update(_extract_indicators(prev_main, used_indicators))
        return dynamic_bar

    # Build immature bar from completed 5m bars only (exclude current bar).
    dynamic_bar = _build_dynamic_bar(bars_so_far[:-1])
    lookback = max(ma_period, ema_period, bb_period, rsi_period)
    start_idx = max(0, row_idx - lookback + 1)
    history = rows_5m[start_idx:row_idx]
    close_series = [_close_for_rsi_from_row(r) for r in history]
    close_series.append(_close_for_rsi_from_row(dynamic_bar))
    indicators = _calc_indicators([v for v in close_series if v is not None], used_indicators)
    dynamic_bar.update(indicators)
    return dynamic_bar


def _reset_strategy_state(strategy):
    if hasattr(strategy, "initial_balance"):
        strategy.balance = strategy.initial_balance
    else:
        strategy.initial_balance = strategy.balance
    strategy.position = []
    strategy.position_list = []
    strategy.positions_outcomes = []
    strategy.wins = 0
    strategy.losses = 0
    if hasattr(strategy, "index_of_last_position"):
        strategy.index_of_last_position = -1
    if hasattr(strategy, "PnL"):
        strategy.PnL = 0


def operate_csv(file_path, maintain_path, main_minutes, strategy, used_indicators):
    global sub_bars_by_5m
    global balance_list
    with open(file_path, mode="r", encoding="utf-8") as f:
        rows_5m = list(csv.DictReader(f))
    with open(maintain_path, mode="r", encoding="utf-8") as f:
        rows_1m = list(csv.DictReader(f))
    sub_bars_by_5m = build_sub_bars_by_5m(rows_5m, rows_1m, main_minutes)
    min_row_idx = max(1, _indicator_lookback(used_indicators))
    balance_list = []
    for row_idx, row in enumerate(rows_5m):
        if row_idx < min_row_idx:
            balance_list.append(round(strategy.balance, 2))
            continue
        if row_idx > 0:
            prev_row = rows_5m[row_idx - 1]
            strategy.logic(row, prev_row, row_idx)
            if strategy.position:
                bars_so_far = []
                for bar in sub_bars_by_5m[row_idx]:
                    bars_so_far.append(bar)
                    dynamic_row = dynamic_data(rows_5m, row_idx, bars_so_far, used_indicators)
                    strategy.maintain(bar, dynamic_row)
                    if not strategy.position:
                        break
        balance_list.append(round(strategy.balance, 2))


def run_backtest(file_path, maintain_path, main_minutes, strategy, used_indicators=None):
    if used_indicators is None:
        used_indicators = ["MA", "EMA", "BB", "RSI"]
    _reset_strategy_state(strategy)
    operate_csv(file_path, maintain_path, main_minutes, strategy, used_indicators)
    df = pd.read_csv(file_path)
    return {
        "df": df,
        "position_list": strategy.position_list,
        "positions_outcomes": strategy.positions_outcomes,
        "balance_list": balance_list,
        "wins": strategy.wins,
        "losses": strategy.losses,
        "balance": strategy.balance,
        "initial_balance": strategy.initial_balance,
    }
ma_period, ema_period, bb_period, bb_std, rsi_period = 10, 20, 20, 2, 14
RSI_PRICE = "mid"  # Match Indigo_data RSI_PRICE ("mid", "bid", "ask")
MAIN_MINUTES = 60  # Match Indigo_data MAIN_MINUTES (use 60 for 1H bars)
indicators_parameters = {"MA": f"{ma_period}", "EMA": f"{ema_period}", "BB": f"{bb_period}_{bb_std}", "RSI": f"{rsi_period}"}
used_indicators = ["RSI", "BB", "MA"]
indicators_name = "_".join([f"{x}_{indicators_parameters[x]}" for x in used_indicators])

if __name__ == "__main__":
    epic = "USDJPY"
    file_path = f"{epic}_2026-01-01_to_2026-02-01"
    stem = os.path.splitext(file_path)[0]
    maintain_path = f"maintain_{epic}_" + stem.split("_", 1)[1] + ".csv"
    file_path = file_path.split("_", 1)[0] + f"_{MAIN_MINUTES}_" + file_path.split("_", 1)[1]
    file_path = f"{file_path}_{indicators_name}.csv"
    results = run_backtest(file_path, maintain_path, MAIN_MINUTES, strategy, used_indicators)

    wins = results["wins"]
    losses = results["losses"]
    balance_list = results["balance_list"]
    balance = results["balance"]
    initial_balance = results["initial_balance"]

    print(f"Wins: {wins}, Losses: {losses}, Win Rate: {wins/(wins+losses)*100}%")
    print(f"Total PnL: {round(balance - initial_balance, 2)}")
    print(f"Total PnL Percentage: {round(balance / initial_balance * 100, 2)}%")
    print("max balance: ", max(balance_list))
    print("relative max balance: ", round(max(balance_list) / initial_balance * 100 - 100, 2), "%")
    print("lowest balance: ", min(balance_list))
    print("relative lowest balance: ", round(100 - min(balance_list) / initial_balance * 100, 2), "%")
    plt.plot(balance_list)
    plt.show()

