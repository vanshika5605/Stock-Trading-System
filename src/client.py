import http.client
import random, time, json, argparse

# Parameters for order probability and number of queries
order_probability = 0.4
num_queries = 1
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
def make_request(conn):
    # List of stocks

    # Loop to make multiple requests
    for _ in range(num_queries):
        # Randomly choosing a stock from the list
        index_var = random.randint(0, len(stocks) - 1)
        stock_string = stocks[index_var]
        # print(stock_string)
        response = None
        try:
            # Making a GET request to retrieve stock information
            conn.request("GET", f"/stocks/{stock_string}")
            response = conn.getresponse()
            response = response.read().decode()
            response = json.loads(response)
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
                    conn.request("POST", "/order", json_data_str, headers={"Content-type": "application/json"})
                    response = conn.getresponse()
                    response = response.read().decode()
                    response = json.loads(response)
                    print(response)
                    if response.get("data") is not None:
                        all_orders[response.get("data").get("transaction_number")] = {"name" : stock_string,
                                      "quantity": quantity_required }


                except Exception as e:
                    print(f"Error while making POST Request: {e} - Retrying to estabilish connection")
                    conn.request("POST", "/order", json_data_str, headers={"Content-type": "application/json"})
                    response = conn.getresponse()
                    print(response.read().decode())

    compare_order_data(conn)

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
    args = parser.parse_args()

    try:
        conn = http.client.HTTPConnection('ec2-54-90-138-193.compute-1.amazonaws.com', 35000)
        if args.benchmark:
            benchmark(conn, args.benchmark)
        else:
            make_request(conn)
        conn.close()
    except Exception as e:
        print(f"Could not establish connection with front_end: {e}")
