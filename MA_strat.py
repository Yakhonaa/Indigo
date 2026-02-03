class Strategy:
    def __init__(self):
        self.position = []  
        self.balance = 500
        self.target_percentage = 2.5
        self.leverage = 1
        self.sltp = 1.5
        self.PnL = 0
        self.position_list = [] 


    def logic(self, row, prev_row, row_idx):
        #global position, balance, target_percentage, PnL
        open_bid = float(row["open_bid"])
        open_ask = float(row["open_ask"])
        timestamp = row["timestamp"]
        MA = float(prev_row["MA"])

        if not self.position:
            target = self.balance * (self.target_percentage / 100)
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
                self.position = [round(x, 2) for x in self.position]
                self.position_list.append([self.position, row_idx, timestamp])

       