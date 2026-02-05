# Buy if:
# 1. if BB is tighter than usual
# 2. RSI did rise for at least 7 points in previous 1-2-3 bars
# 3 RSI is above 50
# 4 price is above MA 
# 5 Close on MA + under bias

class Strategy:
    def __init__(self):
        self.position = []  
        self.balance = 500
        self.target_percentage = 30
        self.leverage = 50
        self.sltp = 2
        self.PnL = 0
        self.position_list = [] 
        self.positions_outcomes = []
        self.initial_balance = self.balance
        self.wins = 0
        self.losses = 0
        self.index_of_last_position = -1
        self.rsi_low = 33
        self.rsi_high = 67
        self.RSI_open = 0
        self.tight_bb = 0.55
        self.last_RSIs = []


    def logic(self, row, prev_row, row_idx):
        #global position, balance, target_percentage, PnL
        open_bid = float(row["open_bid"])
        open_ask = float(row["open_ask"])
        low_ask = float(row["low_ask"])
        high_bid = float(row["high_bid"])
        high_ask = float(row["high_ask"])
        low_bid = float(row["low_bid"])
        timestamp = row["timestamp"]
        #MA = float(prev_row["MA"])
        RSI = float(prev_row["RSI"])
        BB_upper = float(prev_row["BB_upper"])
        BB_lower = float(prev_row["BB_lower"])
        BB_mid = float(prev_row["BB_mid"])
        BB_range = (BB_upper - BB_lower)
        BB_range_one_percent = BB_range / 100
        self.last_RSIs.append(RSI)
        if len(self.last_RSIs) > 2:
            self.last_RSIs.pop(0)

        if not self.position and len(self.last_RSIs) == 2:
            # BB condition is it tight?
            condition_1 = self.tight_bb > BB_range 
            # RSI condition is it rose for at least 7 points in previous 1-2-3 bars
            condition_2 = self.last_RSIs[1] - self.last_RSIs[0] >= 5
            # RSI is above 50
            condition_3 = RSI > 50
            # price is above BB_mid
            condition_4 = open_ask > ( BB_mid + 0.05 )

            allow = condition_1 + condition_2 + condition_3 + condition_4

            if allow == 4: 
                print(BB_range, self.last_RSIs, condition_2, RSI, condition_4, "Buy")
                target = self.balance * (self.target_percentage / 100)
                entry = open_ask 
                size = self.balance * self.leverage / open_ask
                sl = entry - (target / size / self.sltp)
                tp = entry + (target / size)
                self.position = [entry, size, sl, tp, 1]
            
            # BB condition is it tight?
            condition_1 = self.tight_bb > BB_range 
            # RSI condition is it rose for at least 7 points in previous 1-2-3 bars
            condition_2 = self.last_RSIs[1] - self.last_RSIs[0] <= -5
            # RSI is above 50
            condition_3 = RSI < 50
            # price is above BB_mid
            condition_4 = open_ask < (BB_mid - 0.05)

            allow = condition_1 + condition_2 + condition_3 + condition_4
            
            if allow == 4:
                print(BB_range, self.last_RSIs, RSI, condition_4, "Sell")
                target = self.balance * (self.target_percentage / 100)
                entry = open_bid 
                size = self.balance * self.leverage / open_bid
                sl = entry + (target / size / self.sltp)
                tp = entry - (target / size)
                self.position = [entry, size, sl, tp, -1]
                
            if self.position:
                self.index_of_last_position = row_idx
                self.position = [round(x, 2) for x in self.position]
                self.position_list.append([self.position, row_idx, timestamp])
    
    def close_deal(self, close_price,timestamp):
        # for recording purposes
        entry, size, sl, tp, buy_sell = self.position
        balance_beginning = self.balance
        balance_change = (close_price - entry) * buy_sell * size
        is_tp = balance_change > 0
        if is_tp:
            self.balance += balance_change
            self.wins += 1
        else:
            self.balance += balance_change
            self.losses += 1
        self.positions_outcomes.append([timestamp, self.balance - balance_beginning, close_price])
        self.position = []


    def maintain(self, bar, row):
        """SL/TP only; no entry. Uses bar high/low."""
        position = self.position
        entry, size, sl, tp, buy_sell = position
        if not self.position:
            return
        high_bid = float(bar["high_bid"])
        high_ask = float(bar["high_ask"])
        low_bid = float(bar["low_bid"])
        low_ask = float(bar["low_ask"])
        timestamp = bar["timestamp"]
        open_bid = float(bar["open_bid"])
        open_ask = float(bar["open_ask"])
        RSI = float(row["RSI"])
        BB_mid = float(row["BB_mid"]) 
        if buy_sell == 1:
            BB_mid_bias = BB_mid - 0.05
            if low_bid <= BB_mid_bias:
                close_price = BB_mid_bias
                self.close_deal(close_price, timestamp)
                return
        if buy_sell == -1:
            BB_mid_bias = BB_mid + 0.05
            if low_ask >= BB_mid_bias:
                close_price = BB_mid_bias
                self.close_deal(close_price, timestamp)
                return