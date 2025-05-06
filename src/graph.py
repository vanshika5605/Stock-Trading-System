import json, glob
import matplotlib.pyplot as plt
from collections import defaultdict

# BEGIN AI CODE: ChatGPT. PROMPT: Help me parse the client latency files to plot a graph for lookup and trade latencies as probability varies

client_files = glob.glob("logs/client_*.json")
aggregated = defaultdict(lambda: {"lookup": [], "trade": []})

# Collect all data grouped by order_prob
for filepath in client_files:
    with open(filepath) as f:
        records = json.load(f)
        for record in records:
            p = round(record["order_prob"], 1)
            aggregated[p]["lookup"].append(record["lookup_avg"])
            aggregated[p]["trade"].append(record["trade_avg"])

# Prepare for plotting
p_vals = sorted(aggregated.keys())
lookup_avgs = [sum(aggregated[p]["lookup"]) / len(aggregated[p]["lookup"]) for p in p_vals]
trade_avgs = [sum(aggregated[p]["trade"]) / len(aggregated[p]["trade"]) for p in p_vals]

# Plot
plt.plot(p_vals, lookup_avgs, marker='o', label="Lookup Latency")
plt.plot(p_vals, trade_avgs, marker='x', label="Trade Latency")
plt.xlabel("Order Probability (p)")
plt.ylabel("Average Latency (ms)")
plt.title("Latency vs Order Probability (5 Clients)")
plt.grid(True)
plt.legend()
plt.tight_layout()
plt.show()

# END AI CODE: ChatGPT. PROMPT: Help me parse the client latency files to plot a graph for lookup and trade latencies as probability varies