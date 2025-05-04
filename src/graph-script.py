import subprocess
import matplotlib.pyplot as plt
import re

probabilities = [0.2, 0.4, 0.6, 0.8]
trade_latencies = []
lookup_latencies = []

client_file = "client.py"

def update_client_probability(prob):
    with open(client_file, "r") as f:
        content = f.read()

    # Replace the order_probability value
    new_content = re.sub(r"order_probability\\s*=\\s*[\\d.]+", f"order_probability = {prob}", content)

    with open(client_file, "w") as f:
        f.write(new_content)

def run_client_and_capture_latency(mode):
    result = subprocess.run(
        ["python3", client_file, "--benchmark", mode],
        text=True, capture_output=True
    )

    print(result.stdout)  # Optional: for debugging

    # Find all latency values from output
    matches = re.findall(rf"{mode} request \d+: ([\d.]+) ms", result.stdout)
    latencies = [float(m) for m in matches]

    if latencies:
        return sum(latencies) / len(latencies)
    else:
        print(f"No latencies found for {mode}")
        return None

# Run benchmarks for each probability
for prob in probabilities:
    print(f"\nRunning for order_probability = {prob}")
    update_client_probability(prob)

    print("→ TRADE requests")
    trade_latency = run_client_and_capture_latency("TRADE")
    trade_latencies.append(trade_latency)

    print("→ LOOKUP requests")
    lookup_latency = run_client_and_capture_latency("LOOKUP")
    lookup_latencies.append(lookup_latency)

# Plotting
plt.plot(probabilities, trade_latencies, marker='o', label='TRADE')
plt.plot(probabilities, lookup_latencies, marker='s', label='LOOKUP')
plt.xlabel("Order Probability")
plt.ylabel("Average Latency (ms)")
plt.title("Order Probability vs Latency (Cache ON)")
plt.legend()
plt.grid(True)
plt.tight_layout()
plt.savefig("latency_plot.png")
plt.show()
