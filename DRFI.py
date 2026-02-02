import matplotlib.pyplot as plt

start_price = 112
target_price = 128
low_price = 102
balance = 1000
points = 5
target_profit = 2000
start_ounces = 200

tp_distance = target_price - start_price
ounces_per_point = start_ounces / points
point_distance = (start_price - low_price) / points

points_list = [low_price+point_distance*x for x in range(points)]
ounces_list = [ounces_per_point for _ in range(points)]
sl_probs = [x/100 for x in range(0, 100, int(100/points))]
tp_probs = [round(1-(x/100),2) for x in range(0, 100, int(100/points))]
point_profits = [ounces_list[x]*tp_distance for x in range(points)]
weighted_point_profits = [round((tp_probs[x])*ounces_list[x]*tp_distance) for x in range(points)]
weighted_total_profit = [sum(weighted_point_profits[:x+1]) for x in range(points)]


print(points_list, tp_probs, point_profits, weighted_point_profits, weighted_total_profit)

plt.plot(tp_probs, weighted_total_profit)
plt.show()