# reading a csv file
# for read in csv:
import csv

from matplotlib import pyplot as plt
import pandas as pd

balance = 100
sltp = 2
leverage = 1
PnL = 0
target_percentage = 2
position = [] #entry, size, sl, tp, buy?
position_list = []
balance_list = []

def logic(row, row_idx):
    global position, balance, spread, target_percentage, PnL

    open_bid = float(row["open_bid"])
    open_ask = float(row["open_ask"])
    high_bid = float(row["high_bid"])
    high_ask = float(row["high_ask"])
    low_bid = float(row["low_bid"])
    low_ask = float(row["low_ask"])
    close_bid = float(row["close_bid"])
    close_ask = float(row["close_ask"])
    MA = float(row["MA"])

    # algorithm condition: buy if bigger, sell if lower
    # target percentage, sl can be either some distance away from MA or just distance 
    was_added = 0
    if not position:
        target = balance * (target_percentage/100)

        if open_ask > MA:
            size = balance*leverage / open_ask
            sl = open_bid - (target / size / sltp)
            tp = open_bid + (target / size)
            position = [open_ask, size, sl, tp, 1]
            was_added = 1

        elif open_bid < MA:
            size = balance*leverage / open_bid
            sl = open_ask + (target / size / sltp)
            tp = open_ask - (target / size)
            position = [open_bid, size, sl, tp, -1]
            was_added = 1

        if was_added:
            position = [round(x, 2) for x in position]
            position_list.append([position, row_idx])
            print(position)

    # maintain the position on high/low (use bar bid/ask for SL/TP checks)
    if position:
        entry, size, sl, tp, buy_sell = position
        close = close_bid if buy_sell == 1 else close_ask
        PnL = (close - entry) * buy_sell * size

        if position[4] == 1:
            if low_bid <= sl:
                print(f'sl worked at {sl}')
                balance -= abs(entry - sl) * size
                position = []
            elif high_bid >= tp:
                print(f'tp worked at {tp}')
                balance += abs(entry - tp) * size
                position = []

        elif position[4] == -1:
            if high_ask >= sl:
                print(f'sl worked at {low_ask, high_ask}')
                balance -= abs(entry - sl) * size
                position = []
            elif low_ask <= tp:
                print(f'tp worked at {low_ask, high_ask, low_bid, high_bid}')
                balance += abs(entry - tp) * size
                position = []
    balance_list.append(round(balance, 2))

def read_csv(file_path):
    with open(file_path, mode='r', encoding='utf-8') as csv_file:
        # DictReader uses the first row (header) as keys for the dictionary
        csv_reader = csv.DictReader(csv_file)
        
        for row_idx, row in enumerate(csv_reader):
            logic(row, row_idx)
            #print(row_idx, row["open_bid"], row["open_ask"], row["close_bid"], row["close_ask"])
            #balance_list.append(balance)
            #print(balance_list, position_list)
            #print(position, balance, open_, PnL)
        


file_path = "silver_2026-01-29_to_2026-01-30.csv"
read_csv(file_path)
df = pd.read_csv(file_path)
#plt.plot(df['close'], color='blue') # Price in Blue
#plt.plot(df['MA'], color='red')     # MA in Red
plt.plot(balance_list)
plt.show()




