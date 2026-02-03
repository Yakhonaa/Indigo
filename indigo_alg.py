import csv
import os
from datetime import datetime
import time
from typing import Sized

import pandas as pd
from matplotlib import pyplot as plt

balance = 500
initial_balance = balance
sltp = 1.5
leverage = 1
PnL = 0
target_percentage = 2.5
position = []
position_list = []
balance_list = []
sub_bars_by_5m = []
positions_outcomes = []
wins = 0
losses = 0

def _reset_state():
    global balance, initial_balance, sltp, leverage, PnL, target_percentage
    global position, position_list, balance_list, sub_bars_by_5m, positions_outcomes
    global wins, losses
    balance = 500
    initial_balance = balance
    sltp = 1.5
    leverage = 1
    PnL = 0
    target_percentage = 2.5
    position = []
    position_list = []
    balance_list = []
    sub_bars_by_5m = []
    positions_outcomes = []
    wins = 0
    losses = 0

def _parse_ts(ts):
    if ts is None:
        return None
    return pd.Timestamp(ts)

def close_deal(is_tp, timestamp):
    global position, balance, positions_outcomes, wins, losses
    entry, size, sl, tp, buy_sell = position
    balance_beginning = balance
    if is_tp:
        balance += abs(entry - tp) * size
        wins += 1
    else:
        balance -= abs(entry - sl) * size
        losses += 1
    positions_outcomes.append([timestamp, balance - balance_beginning])
    position = []


def Maintain(bar):
    """SL/TP only; no entry. Uses bar high/low."""
    global position, balance, losses, wins
    if not position:
        return
    entry, size, sl, tp, buy_sell = position
    high_bid = float(bar["high_bid"])
    high_ask = float(bar["high_ask"])
    low_bid = float(bar["low_bid"])
    low_ask = float(bar["low_ask"])
    timestamp = bar["timestamp"]
    if buy_sell == 1:
        if low_bid <= sl:
            close_deal(False, timestamp)
            return
        if high_bid >= tp:
            close_deal(True, timestamp)
            return
    if buy_sell == -1:
        if high_ask >= sl:
            close_deal(False, timestamp)
            return
        if low_ask <= tp:
            close_deal(True, timestamp)
            return


def logic(row, row_idx):
    global position, balance, target_percentage, PnL
    open_bid = float(row["open_bid"])
    open_ask = float(row["open_ask"])
    high_bid = float(row["high_bid"])
    high_ask = float(row["high_ask"])
    low_bid = float(row["low_bid"])
    low_ask = float(row["low_ask"])
    close_bid = float(row["close_bid"])
    close_ask = float(row["close_ask"])
    timestamp = row["timestamp"]
    MA = float(row["MA"])

    if not position:
        target = balance * (target_percentage / 100)
        if open_ask > MA:
            size = balance * leverage / open_ask
            sl = open_bid - (target / size / sltp)
            tp = open_bid + (target / size)
            position = [open_ask, size, sl, tp, 1]
        elif open_bid < MA:
            size = balance * leverage / open_bid
            sl = open_ask + (target / size / sltp)
            tp = open_ask - (target / size)
            position = [open_bid, size, sl, tp, -1]
        if position:
            position = [round(x, 2) for x in position]
            position_list.append([position, row_idx, timestamp])

    if position:
        for bar in sub_bars_by_5m[row_idx]:
            Maintain(bar)
            if not position:
                break
    balance_list.append(round(balance, 2))


def build_sub_bars_by_5m(rows_5m, rows_1m, main_minutes):
    out = []
    for i in range(len(rows_5m)):
        t_start = _parse_ts(rows_5m[i]["timestamp"])
        t_end = _parse_ts(rows_5m[i + 1]["timestamp"]) if i + 1 < len(rows_5m) else t_start + pd.Timedelta(minutes=main_minutes)
        chunk = [r for r in rows_1m if t_start <= _parse_ts(r["timestamp"]) < t_end]
        out.append(chunk)
    return out


def read_csv(file_path, maintain_path, main_minutes):
    global sub_bars_by_5m
    with open(file_path, mode="r", encoding="utf-8") as f:
        rows_5m = list(csv.DictReader(f))
    with open(maintain_path, mode="r", encoding="utf-8") as f:
        rows_1m = list(csv.DictReader(f))
    sub_bars_by_5m = build_sub_bars_by_5m(rows_5m, rows_1m, main_minutes)
    for row_idx, row in enumerate(rows_5m):
        logic(row, row_idx)


def run_backtest(file_path, maintain_path, main_minutes):
    _reset_state()
    read_csv(file_path, maintain_path, main_minutes)
    df = pd.read_csv(file_path)
    return {
        "df": df,
        "position_list": position_list,
        "positions_outcomes": positions_outcomes,
        "balance_list": balance_list,
        "wins": wins,
        "losses": losses,
        "balance": balance,
        "initial_balance": initial_balance,
    }


ma_period, ema_period, bb_period, bb_std = 10, 20, 20, 2
indicators_parameters = {"MA": f"{ma_period}", "EMA": f"{ema_period}", "BB": f"{bb_period}_{bb_std}"}
used_indicators = ["MA"]
indicators_name = "_".join([f"{x}_{indicators_parameters[x]}" for x in used_indicators])

if __name__ == "__main__":
    file_path = f"silver_2025-12-01_to_2026-01-01"
    stem = os.path.splitext(file_path)[0]
    maintain_path = "maintain_" + stem.split("_", 1)[1] + ".csv"
    file_path = f"{file_path}_{indicators_name}.csv"
    results = run_backtest(file_path, maintain_path, 15)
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

