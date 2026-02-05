from math import e


class Strategy:
    def __init__(self):
        self.position = []  
        self.balance = 500
        self.target_percentage = 0.6
        self.leverage = 1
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
        BB_range_one_percent = (BB_upper - BB_lower) / 100
        if not self.position:
            target = self.balance * (self.target_percentage / 100)
            check_buy_bb = (BB_lower + BB_range_one_percent*6)
            check_sell_bb = (BB_upper - BB_range_one_percent*6)
            
            if check_buy_bb > low_ask and RSI < self.rsi_low: 
                if low_ask < check_buy_bb < high_ask:
                    entry = check_buy_bb
                else: entry = open_ask # only logic there is
                size = self.balance * self.leverage / open_ask
                sl = entry - (target / size / self.sltp)
                tp = entry + (target / size)
                self.position = [entry, size, sl, tp, 1]
            elif check_sell_bb < high_bid and RSI > self.rsi_high:
                if low_bid < check_sell_bb < high_bid:
                    entry = check_sell_bb
                else: entry = open_bid # only logic there is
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
        if buy_sell == 1:
            if low_bid <= sl:
                close_price = sl
                self.close_deal(close_price, timestamp)
                return
            if high_bid / tp >= 1:
                close_price = tp
                self.close_deal(close_price, timestamp)
                return
        if buy_sell == -1:
            if high_ask >= sl:
                close_price = sl 
                self.close_deal(close_price, timestamp)
                return
            if low_ask / tp <= 1:
                close_price = tp 
                self.close_deal(close_price, timestamp)
                return
