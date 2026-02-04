import csv
import os
from datetime import datetime
import time
from typing import Sized

import pandas as pd
from matplotlib import pyplot as plt

from RSI_strat import Strategy
strategy = Strategy()

balance = strategy.balance
initial_balance = balance
balance_list = [initial_balance]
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


def operate_csv(file_path, maintain_path, main_minutes, strategy):
    global sub_bars_by_5m
    with open(file_path, mode="r", encoding="utf-8") as f:
        rows_5m = list(csv.DictReader(f))
    with open(maintain_path, mode="r", encoding="utf-8") as f:
        rows_1m = list(csv.DictReader(f))
    sub_bars_by_5m = build_sub_bars_by_5m(rows_5m, rows_1m, main_minutes)
    for row_idx, row in enumerate(rows_5m):
        if row_idx > 0:
            prev_row = rows_5m[row_idx - 1]
            strategy.logic(row, prev_row, row_idx)
            if strategy.position:
                for bar in sub_bars_by_5m[row_idx]:
                    strategy.maintain(bar, row)
                    if not strategy.position:
                        break
            balance_list.append(round(strategy.balance, 2))


def run_backtest(file_path, maintain_path, main_minutes, strategy):
    operate_csv(file_path, maintain_path, main_minutes, strategy)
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
ma_period, ema_period, bb_period, bb_std, rsi_period = 14, 20, 20, 2, 14
MAIN_MINUTES = 60  # Match Indigo_data MAIN_MINUTES (use 60 for 1H bars)
indicators_parameters = {"MA": f"{ma_period}", "EMA": f"{ema_period}", "BB": f"{bb_period}_{bb_std}", "RSI": f"{rsi_period}"}
used_indicators = ["RSI", "MA"]
indicators_name = "_".join([f"{x}_{indicators_parameters[x]}" for x in used_indicators])

if __name__ == "__main__":
    file_path = f"silver_2025-12-01_to_2026-01-01"
    stem = os.path.splitext(file_path)[0]
    maintain_path = "maintain_" + stem.split("_", 1)[1] + ".csv"
    file_path = file_path.split("_", 1)[0] + f"_{MAIN_MINUTES}_" + file_path.split("_", 1)[1]
    file_path = f"{file_path}_{indicators_name}.csv"
    results = run_backtest(file_path, maintain_path, MAIN_MINUTES, strategy)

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

