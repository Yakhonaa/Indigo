import csv
import os
from datetime import datetime
import time

import pandas as pd
from matplotlib import pyplot as plt

balance = 500
sltp = 1
leverage = 2
PnL = 0
target_percentage = 5
position = []
position_list = []
balance_list = []
sub_bars_by_5m = []
wins = 0
losses = 0

def _parse_ts(ts):
    if ts is None:
        return None
    return pd.Timestamp(ts)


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
    if buy_sell == 1:
        if low_bid <= sl:
            balance -= abs(entry - sl) * size
            position = []
            losses += 1
            return
        if high_bid >= tp:
            balance += abs(entry - tp) * size
            position = []
            wins += 1
            return
    if buy_sell == -1:
        if high_ask >= sl:
            balance -= abs(entry - sl) * size
            position = []
            losses += 1
            return
        if low_ask <= tp:
            balance += abs(entry - tp) * size
            position = []
            wins += 1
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
            position_list.append([position, row_idx])

    if position:
        for bar in sub_bars_by_5m[row_idx]:
            Maintain(bar)
            if not position:
                break
    balance_list.append(round(balance, 2))


def build_sub_bars_by_5m(rows_5m, rows_1m):
    out = []
    for i in range(len(rows_5m)):
        t_start = _parse_ts(rows_5m[i]["timestamp"])
        t_end = _parse_ts(rows_5m[i + 1]["timestamp"]) if i + 1 < len(rows_5m) else t_start + pd.Timedelta(minutes=15)
        chunk = [r for r in rows_1m if t_start <= _parse_ts(r["timestamp"]) < t_end]
        out.append(chunk)
    return out


def read_csv(file_path, maintain_path):
    global sub_bars_by_5m
    with open(file_path, mode="r", encoding="utf-8") as f:
        rows_5m = list(csv.DictReader(f))
    with open(maintain_path, mode="r", encoding="utf-8") as f:
        rows_1m = list(csv.DictReader(f))
    sub_bars_by_5m = build_sub_bars_by_5m(rows_5m, rows_1m)
    for row_idx, row in enumerate(rows_5m):
        logic(row, row_idx)


file_path = "silver_2026-01-01_to_2026-01-27.csv"
stem = os.path.splitext(file_path)[0]
maintain_path = "maintain_" + stem.split("_", 1)[1] + ".csv"
read_csv(file_path, maintain_path)
df = pd.read_csv(file_path)
print(f"Wins: {wins}, Losses: {losses}, Win Rate: {wins/(wins+losses)*100}%")
plt.plot(balance_list)
plt.show()

