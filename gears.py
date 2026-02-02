import matplotlib.pyplot as plt
import numpy as np

start_days = [x for x in range(0,50,5)]
all_profits = []
mid_prices = []
assets_list = []
size_list = []
for start_day in start_days:
    prices = [57.5,58.6,58.5,57.0,58.4,58.4,58.0,60.8,61.9,63.0,61.7,61.9,63.9,63.8,66.3,65.5,67.3,67.4,69.1,71.8,73.0,73.0,81.0,81.0,72.5,75.2,72.3,72.6,72.4,74.0,76.2,82.5,78.7,76.8,80.7,81.6,84.4,87.8,92.2,91.4,91.1,93.3,93.7,94.7,90.6,96.9,104.8,105.0,106.7,112.0, 117]
    prices = prices[start_day:]
    start_size = 5
    mid_price = prices[0]
    size = start_size
    assets = start_size*mid_price
    profits = []
    add_size = 1/200 * 1000
    days = [x for x in range(len(prices))]

    for price_idx, price in enumerate(prices):
        if price_idx % 1 == 0:
            # mid price of buying considering the amount of 
            # shares bought on different positions 
            profit = round(size * (price - mid_price))
            size += add_size
            assets += add_size * price 
            mid_price = round(assets / size, 1)
            day = price_idx
            profits.append(profit)
            add_size = 1/300 * (profit+1000)
            print(price_idx, size, add_size)
            #print(f'{day}-{price} {profit} {mid_price} {size}')
    mid_prices.append(mid_price)
    all_profits.append(profits)
    assets_list.append(assets)
    size_list.append(size)

# red dashes, blue squares and green triangles

print('days in: ', [50-x for x in start_days])
print('mid price: ', [x for x in mid_prices])
print('ounces in: ', [round(x) for x in size_list])
print('assets in:', [round(x) for x in assets_list])
print('leverage in: ', [round(assets_list[i]/x[-1]) for i,x in enumerate(all_profits)])
print('final profit: ', [x[-1] for x in all_profits])




