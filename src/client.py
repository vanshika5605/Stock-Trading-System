import http.client
import random
import json
import time
import argparse

# Constants
ORDER_THRESHOLD = 0.5
NUM_QUERIES = 7
BENCHMARK_QUERIES = 10
STOCK_ITEMS = ["GameStart", "Python", "RottenFishCo", "RottenFishCo1", "BoarCo", "MenhirCo", "Boar"]
ORDER_TYPE = ["sell", "buy"]

def fetch_stock_data(connection, stock_name):
    """Fetch stock details via a GET request."""
    try:
        connection.request("GET", f"/stocks/{stock_name}")
        response = connection.getresponse()
        return json.loads(response.read().decode())
    except Exception as error:
        print(f"GET request error: {error} - Retrying...")
        return fetch_stock_data(connection, stock_name)

def place_order(connection, stock_name):
    """Place an order via a POST request if conditions are met."""
    print("---Inside place order------")
    order_type = random.choice(ORDER_TYPE)
    order_data = json.dumps({"name": stock_name, "quantity": 2, "type": order_type})
    try:
        connection.request("POST", "/order", order_data, headers={"Content-type": "application/json"})
        print("----After Response------")
        response = connection.getresponse()
        print(response.read().decode())
    except Exception as error:
        print(f"POST request error: {error} - Retrying...")
        place_order(connection, stock_name)

def process_stock_requests(connection):
    """Default behavior: Lookup + Optional order."""
    for _ in range(NUM_QUERIES):
        stock_name = random.choice(STOCK_ITEMS)
        response = fetch_stock_data(connection, stock_name)
        print(response)
        
        #error = response.get("error", {})
        if response.get("error") == None:
            stock_response = response.get("data", {})
            if stock_response:
                stock_company = next(iter(stock_response.keys()))
                available_quantity = stock_response.get(stock_company, {}).get('quantity')
                print(available_quantity)
            else:
                print('No data found.')
            print("HELLOOOOOOOOOO")
            if available_quantity > 0: #and random.random() >= ORDER_THRESHOLD:
                print("-----Placing Order-------")
                place_order(connection, stock_name)

def benchmark_request(connection, request_type):
    """Perform 1000 LOOKUP or TRADE requests and record average latency."""
    latencies = []

    for _ in range(BENCHMARK_QUERIES):
        stock_name = random.choice(STOCK_ITEMS)
        try:
            start = time.time()
            if request_type == "LOOKUP":
                connection.request("GET", f"/stocks/{stock_name}")
            elif request_type == "TRADE":
                order_type = random.choice(ORDER_TYPE)
                order_data = json.dumps({"name": stock_name, "quantity": 2, "type": order_type})
                connection.request("POST", "/order", order_data, headers={"Content-type": "application/json"})
            else:
                raise ValueError("Invalid request type")
            
            response = connection.getresponse()
            response.read()
            latencies.append(time.time() - start)
        except Exception as error:
            print(f"{request_type} request error: {error}")

    if latencies:
        avg_latency = sum(latencies) / len(latencies)
        with open("Latency_logs.txt", "a") as log_file:
            log_file.write(f"{request_type} {avg_latency:.6f}\n")
        print(f"[{request_type}] Average latency over {len(latencies)} requests: {avg_latency:.6f} sec")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--requestType", choices=["LOOKUP", "TRADE"], help="Run load test of specific request type")
    args = parser.parse_args()

    try:
        conn = http.client.HTTPConnection('localhost', 35000)
        if args.requestType:
            benchmark_request(conn, args.requestType)
        else:
            process_stock_requests(conn)
    except Exception as error:
        print(f"Failed to establish connection with front end: {error}")
    finally:
        conn.close()
