import http.client
import random, time, json, argparse, os

# Parameters for order probability and number of queries
num_queries = 20
all_orders = {}

stocks = ["GameStart",
    "RottenFishCo",
    "MenhirCo",
    "BoarCo",
    "GameStrt",
    "BoarCompany"]

# stocks = ["GameStart",
#     "RottenFishCo",
#     "MenhirCo",
#     "BoarCo",
#     "SkyForge",
#     "QuantumLeap",
#     "SolarisInc",
#     "ApexDynamics",
#     "VectorLabs",
#     "FusionWorks",
#     "GameStrt",
#     "RottenFishCo2",
#     "MenhirCorp",
#     "BoarCompany",
#     "SkyForgeX",
#     "QLeap",
#     "Solaris",
#     "ApexDynamics1",
#     "VectrLabs",
#     "FusionWorkz"]

ORDER_TYPE = ["sell", "buy"]

def compare_order_data(conn):
    print("Verifying orders")
    # Compare local order data with data from front-end
    for transaction_number, order_data in all_orders.items():
        conn.request("GET", f"/orders/{transaction_number}")
        response = conn.getresponse()
        response = response.read().decode()
        response = json.loads(response)
        response_data = response.get("data")
        if response_data is not None:
            if response_data.get("name") == order_data.get("name") and response_data.get("quantity") == order_data.get("quantity"):
                print ( f" Order_Number - {transaction_number} Information matched.")
            else:
                print ( f" Order_Number - {transaction_number} Information not matched!")
        else : 
            print (f" Order_Number - {transaction_number} not found!")

# Function to make requests to the server
def make_request(conn, order_probability):
    lookup_latencies = []
    trade_latencies = []

    # Loop to make multiple requests
    for _ in range(num_queries):
        # Randomly choosing a stock from the list
        stock_string = random.choice(stocks)
        # print(stock_string)
        response = None
        try:
            start = time.time()
            # Making a GET request to retrieve stock information
            conn.request("GET", f"/stocks/{stock_string}")
            response = conn.getresponse()
            response = response.read().decode()
            response = json.loads(response)
            end = time.time()
            lookup_latencies.append((end - start) * 1000)
        except Exception as e:
            print(f"Error while making GET Request: {e} - Retrying to estabilish connection ")
            conn.request("GET", f"/stocks/{stock_string}")
        
            response = conn.getresponse()
            response = response.read().decode()
            response = json.loads(response)
        print()
        print(response)

        # If stock data is available
        if response.get("data") is not None:
            available_quantity = response.get("data", {}).get("quantity", 0)
            quantity_required = 2
            # If stock is available and order probability is met, place an order
            if available_quantity > quantity_required and random.random() <= order_probability:
                json_data = {"name": stock_string, "quantity": quantity_required, "type": random.choice(ORDER_TYPE)}
                json_data_str = json.dumps(json_data)
                # Making a POST request to place an order
                try: 
                    print("Placing order")
                    start = time.time()
                    conn.request("POST", "/order", json_data_str, headers={"Content-type": "application/json"})
                    response = conn.getresponse()
                    response = response.read().decode()
                    response = json.loads(response)
                    print(response)
                    end = time.time()
                    trade_latencies.append((end - start) * 1000)
                    if response.get("data") is not None:
                        all_orders[response.get("data").get("transaction_number")] = {"name" : stock_string,
                                      "quantity": quantity_required }


                except Exception as e:
                    print(f"Error while making POST Request: {e} - Retrying to estabilish connection")
                    conn.request("POST", "/order", json_data_str, headers={"Content-type": "application/json"})
                    response = conn.getresponse()
                    print(response.read().decode())

    compare_order_data(conn)
    return lookup_latencies, trade_latencies

def benchmark(conn, request_type):
    print(f"Running {request_type} benchmark for 100 requests...")
    latencies = []

    for i in range(100):
        stock = random.choice(stocks)
        try:
            start = time.time()
            if request_type == "LOOKUP":
                conn.request("GET", f"/stocks/{stock}")
                response = conn.getresponse()
                response.read()
            elif request_type == "TRADE":
                data = {
                    "name": stock,
                    "quantity": 2,
                    "type": random.choice(ORDER_TYPE)
                }
                conn.request("POST", "/order", json.dumps(data), headers={"Content-type": "application/json"})
                response = conn.getresponse()
                response.read()
            else:
                print("Invalid request type. Use LOOKUP or TRADE.")
                return
            end = time.time()
            latency_ms = (end - start) * 1000  # Convert to milliseconds
            latencies.append(latency_ms)
            print(f"{request_type} request {i+1}: {latency_ms:.2f} ms")
        except Exception as e:
            print(f"Error during {request_type} request {i+1}: {e}")

    if latencies:
        avg = sum(latencies) / len(latencies)
        print(f"\nAverage {request_type} latency over {len(latencies)} requests: {avg:.2f} ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--benchmark", choices=["LOOKUP", "TRADE"], help="Run benchmark for LOOKUP or TRADE requests")
    parser.add_argument("--client_id", type=int, required=False)
    parser.add_argument("--order_prob", type=float, required=False)  
    args = parser.parse_args()
    order_probability = 0.4
    try:
        conn = http.client.HTTPConnection('localhost', 35000)
        if args.benchmark:
            benchmark(conn, args.benchmark)
        elif args.client_id:
            lookup_latencies, trade_latencies = make_request(conn, args.order_prob)

            result = {
                "client_id": args.client_id,
                "order_prob": args.order_prob,
                "lookup_avg": sum(lookup_latencies) / len(lookup_latencies) if lookup_latencies else 0,
                "trade_avg": sum(trade_latencies) / len(trade_latencies) if trade_latencies else 0
            }

            os.makedirs("logs", exist_ok=True)

            log_file = f"logs/client_{args.client_id}.json"

            # Append result to existing or new list
            if os.path.exists(log_file):
                with open(log_file, "r") as f:
                    data = json.load(f)
            else:
                data = []

            data.append(result)

            with open(log_file, "w") as f:
                json.dump(data, f, indent=2)
        else:
            make_request(conn, order_probability)
        conn.close()
    except Exception as e:
        print(f"Could not establish connection with front_end: {e}")
