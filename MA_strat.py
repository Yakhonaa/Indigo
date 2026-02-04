class Strategy:
    def __init__(self):
        self.position = []  
        self.balance = 500
        self.target_percentage = 5
        self.leverage = 1
        self.sltp = 3
        self.PnL = 0
        self.position_list = [] 
        self.positions_outcomes = []
        self.initial_balance = self.balance
        self.wins = 0
        self.losses = 0
        self.index_of_last_position = -1


    def logic(self, row, prev_row, row_idx):
        #global position, balance, target_percentage, PnL
        open_bid = float(row["open_bid"])
        open_ask = float(row["open_ask"])
        timestamp = row["timestamp"]
        MA = float(prev_row["MA"])

        if not self.position:
            target = self.balance * (self.target_percentage / 100)
            if row_idx > self.index_of_last_position + 15 or self.index_of_last_position == -1:  
                if open_ask > MA: # only logic there is
                    size = self.balance * self.leverage / open_ask
                    sl = open_bid - (target / size / self.sltp)
                    tp = open_bid + (target / size)
                    self.position = [open_ask, size, sl, tp, 1]
                elif open_bid < MA: # only logic there is
                    size = self.balance * self.leverage / open_bid
                    sl = open_ask + (target / size / self.sltp)
                    tp = open_ask - (target / size)
                    self.position = [open_bid, size, sl, tp, -1]
                if self.position:
                    self.index_of_last_position = row_idx
                    self.position = [round(x, 2) for x in self.position]
                    self.position_list.append([self.position, row_idx, timestamp])
    
    def close_deal(self, is_tp, close_price,timestamp):
        # for recording purposes
        entry, size, sl, tp, buy_sell = self.position
        balance_beginning = self.balance
        if is_tp:
            self.balance += abs(entry - close_price) * size
            self.wins += 1
        else:
            self.balance -= abs(entry - close_price) * size
            self.losses += 1
        self.positions_outcomes.append([timestamp, self.balance - balance_beginning, close_price])
        self.position = []


    def maintain(self, bar, row=None):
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
        if buy_sell == 1:
            if low_bid <= sl:
                close_price = sl
                self.close_deal(False, close_price, timestamp)
                return
            if high_bid / tp >= 1:
                close_price = tp * 1
                self.close_deal(True, close_price, timestamp)
                return
        if buy_sell == -1:
            if high_ask >= sl:
                close_price = sl
                self.close_deal(False, close_price, timestamp)
                return
            if low_ask / tp <= 1:
                close_price = tp * 1
                self.close_deal(True, close_price, timestamp)
                return

        