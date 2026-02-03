import matplotlib.pyplot as plt

plt.plot([1, 2, 3], [4, 5, 6])

# Set the top of the plot to 80% of figure height (0.8)
plt.subplots_adjust(top=0.8)

# Add your title in the reserved 20% space
plt.title("Your Large Title Here", pad=20) 

plt.show()