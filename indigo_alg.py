# reading a csv file
# for read in csv:
import csv

from matplotlib import pyplot as plt
import pandas as pd

balance = 100
sltp = 2
leverage = 1
PnL = 0
spread = 0.12
target_percentage = 40
position = [] #entry, size, sl, tp, buy?
position_list = []
balance_list = []

def logic(row, row_idx):
    global position, balance, spread, target_percentage, PnL

    open_ = float(row["open"])
    high = float(row["high"])
    low = float(row["low"])
    close = float(row["close"])
    MA = float(row["MA"]) + spread / 2

    bid = open_ - spread/2
    ask = open_ + spread/2

    # algorithm condition: buy if bigger, sell if lower
    # target percentage, sl can be either some distance away from MA or just distance 
    was_added = 0
    if not position:
        target = balance * (target_percentage/100)

        if ask > MA:
            size = balance*leverage / open_
            sl = bid - (target / size / sltp)
            tp = bid + (target / size)
            position = [ask, size, sl, tp, 1]
            was_added = 1

        elif bid < MA:
            size = balance*leverage / open_
            sl = ask + (target / size / sltp)
            tp = ask - (target / size)
            position = [bid, size, sl, tp, -1]
            was_added = 1

        if was_added:
            position = [round(x, 2) for x in position]
            position_list.append([position, row_idx])
            print(position)
            
    # maintain the position on high/low
    if position:
        entry, size, sl, tp, buy_sell = position
        PnL = (close - entry) * buy_sell * size
        #print(round(balance, 1), round(PnL, 1), round(open_, 1), round(close, 1))  

        if position[4] == 1:
            low_bid = low - spread/2
            high_bid = high - spread / 2
            # was the stop loss executed?
            if low_bid <= sl :
                print(f'sl worked at {sl}')
                balance -= abs(entry - sl) * size
                position = []
            elif high_bid >= tp:
                print(f'tp worked at {tp}')
                balance += abs(entry - tp) * size
                position = []
            #was the take profit executed?
            
            
        elif position[4] == -1:
            low_ask = low + spread/2
            high_ask = high + spread / 2
            # was the stop loss executed?
            
            #was the take profit executed?
            if high_ask >= sl:
                print(f'sl worked at {low_ask, high_ask}')
                balance -= abs(entry - sl) * size
                position = []
            elif low_ask <= tp:
                print(f'tp worked at {low_ask, high_ask, low, high}')
                balance += abs(entry - tp) * size
                position = []
    balance_list.append(round(balance,2))

def read_csv(file_path):
    with open(file_path, mode='r', encoding='utf-8') as csv_file:
        # DictReader uses the first row (header) as keys for the dictionary
        csv_reader = csv.DictReader(csv_file)
        
        for row_idx, row in enumerate(csv_reader):
            logic(row, row_idx)
            print(row_idx, row["open"], row["high"], row["low"], row["close"])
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




