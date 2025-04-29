from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import threading
import csv
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse, parse_qs
import http.client
import signal
from socketserver import ThreadingMixIn
import os, sys
import argparse
base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(base_dir)
from helper_functions import get_replica

# Class to hold shared attributes
class Memory_attributes:
    def __init__(self):
        # Initialize last order ID and a list to store new order logs
        self.last_transaction_id = 0
        self.order_logs = {}
        self.leader = 0
        self.replicas =[1,2,3]
        self.self_id = 0
        self.lock = threading.Lock()
        self.order_logs_file = None

# Instance to store shared attributes
params = Memory_attributes()

# Define the OrderService class to handle order-related operations
class OrderService(BaseHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        # Initialize a lock for thread safety
        self.lock = threading.Lock()
        super().__init__(*args, **kwargs)

    # Method to send a GET request to the catalog service for stock quantity
    def get_catalog(self, stock_name):
        # Establish connection with the catalog service
        catalog_ip = os.environ.get("CATALOG_IP") if os.environ.get("CATALOG_IP") else "localhost"
        catalog_conn = http.client.HTTPConnection(catalog_ip, 34000)
        catalog_conn.request("GET", f"/stocks/{stock_name}")
        response = catalog_conn.getresponse()
        response = response.read().decode()
        response = json.loads(response)
        return response
    
    # Method to send a POST request to try and place an order for a certain stock.
    def post_catalog(self, json_data):
        # Establish connection with the catalog service
        catalog_ip = os.environ.get("CATALOG_IP") if os.environ.get("CATALOG_IP") else "localhost"
        catalog_conn = http.client.HTTPConnection(catalog_ip, 34000)
        json_data_str = json.dumps(json_data)
        # stock_name = json_data.get("name")
        catalog_conn.request("POST", f"/orders", json_data_str, headers={"Content-type": "application/json"})
        response = catalog_conn.getresponse()
        response = response.read().decode()
        response = json.loads(response) 
        return response

    def get_order_api(self,transaction_id):
        # API to fetch the order details 
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        # Acquire the lock and check if the transaction_id is present in order_logs
        with self.lock:
            print(params.order_logs)
            if transaction_id in params.order_logs:
                # If the transaction_id is found, construct the response data
                response_data = {
                    "message": "success", 
                    transaction_id: {
                        "name": params.order_logs[transaction_id]["name"],
                        "quantity": params.order_logs[transaction_id]["quantity"],
                        "orderType": params.order_logs[transaction_id]["orderType"]
                    }
                }
            else:
                # If the product is not found, set an error message
                response_data = {"message": "error"}
            # Write the response data to the client
            print(response_data)
            self.wfile.write(json.dumps(response_data).encode('utf-8'))

    def get_status_api(self):
         # API exposed to check if the service is up and running
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        response_data = {"message": "service is up!"}
        self.wfile.write(json.dumps(response_data).encode('utf-8'))

    # Method to handle all GET APIs   
    def do_GET(self):
        parsed_path = urlparse(self.path)
        if parsed_path.path.split('/')[1]=="status":
            self.get_status_api()
        else:
            transaction_id = parsed_path.path.split('/')[-1]
            print(f"information needed for order number = {transaction_id}")
            self.get_order_api(transaction_id)

    def post_leader_api(self):
        # API exposed to get notified which order replica is the leader
        content_length = int(self.headers['Content-Length'])
        post_data = self.rfile.read(content_length)
        json_data = json.loads(post_data.decode('utf-8'))
        leader = json_data.get("leader")
        with self.lock:
            params.leader = leader
        print(f"This is the order leader {leader}")
        response = {"message": "success"}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(response).encode('utf-8'))

    def post_order_sync(self,order):
        # Method to post latest order_logs to other replicas
        with self.lock:
            replicas = params.replicas
            if params.leader in replicas:
                replicas.remove(params.leader)
        print(f"Replicas to send order_logs - {replicas}")
        for id in replicas:
            print(f"Sending order to replica-{id}")
            order_ip, order_port = get_replica(str(id))
            order_conn = http.client.HTTPConnection(order_ip,order_port)
            json_data_str = json.dumps(order)
            order_conn.request("POST", f"/sync", json_data_str, headers={"Content-type": "application/json"})
            response = order_conn.getresponse()
            response = response.read().decode()
            response = json.loads(response) 
        return response
    
    def post_sync_api(self):
        # API exposed to sync the order_logs after other order replicas placed orders
        content_length = int(self.headers['Content-Length'])
        post_data = self.rfile.read(content_length)
        json_data = json.loads(post_data.decode('utf-8'))
        with self.lock:
            params.order_logs[json_data.get("transaction_id")] = { "name": json_data.get("name"), "quantity": json_data.get("quantity"), "orderType": json_data.get("orderType")}
            if params.last_transaction_id < int(json_data.get("transaction_id")):
                params.last_transaction_id = int(json_data.get("transaction_id"))
        print(f"Printing order_logs after sync - {params.order_logs}")
        response = {"message": "sync is successful!"}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(response).encode('utf-8'))

    def post_order_api(self):
        # Read the incoming POST data
        content_length = int(self.headers['Content-Length'])
        post_data = self.rfile.read(content_length)
        json_data = json.loads(post_data.decode('utf-8'))
        stock_name = json_data.get("name")
        quantity = json_data.get("quantity")
        order_type = json_data.get("type")
       
        try: 
            catalog_post_resp = self.post_catalog(json_data)
            if catalog_post_resp["message"] == "success":
                with self.lock:
                    # Generate a new transaction ID and update the last_transaction_id
                    new_transaction_id = params.last_transaction_id + 1
                    print("Order Successful, Transaction ID incremented to", new_transaction_id)
                    response = {"message": "success", "transaction_id": new_transaction_id}
                    params.last_transaction_id = new_transaction_id
                    # Logging the new order
                    params.order_logs[str(new_transaction_id)] = { "name": stock_name, "quantity": quantity, "orderType": order_type}
                    print(f"printing order_logs after insertion - {params.order_logs}")
                    send_response = { "transaction_id": str(new_transaction_id),
                                                "name": stock_name, "quantity": quantity, "orderType": order_type}
                sync_response = self.post_order_sync(send_response)
                print("completed")
            else:
                response = {"message": "error"}

        except Exception as e:
            print(f"Error encountered : {e}")   
            response = {"message": "error"}
                      
        # Send the HTTP response
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(response).encode('utf-8'))

    # POST request handler  
    def do_POST(self):
        # Read the incoming POST data
        parsed_path = urlparse(self.path)
        if parsed_path.path.split('/')[1]=="orders":
            self.post_order_api()
        elif parsed_path.path.split('/')[1]=="sync":
            self.post_sync_api()
        else:
            self.post_leader_api()

    # Finish method to clean up resources after request handling
    def finish(self):
        print(f"Finishing Current Task -{threading.current_thread().name}")
        super().finish()

# BEGIN AI CODE: ChatGPT. PROMPT: Create a Python HTTP server with a fixed-size thread pool to handle requests concurrently.

# Define a subclass of HTTPServer with ThreadPoolExecutor support
class ThreadPoolHTTPServer(ThreadingMixIn, HTTPServer):
    def __init__(self, Loaded_Disk, *args, **kwargs):
        # Initialize ThreadPoolExecutor with max_workers
        self.executor = ThreadPoolExecutor(max_workers=5)
        self.RequestHandlerClass = kwargs["RequestHandlerClass"]
        self.Loaded_Disk = Loaded_Disk
        print(Loaded_Disk)
        super().__init__(*args, **kwargs)

    # Method to process incoming requests
    def process_request(self, request, client_address):
        print(f"process_request called from {client_address} ")
        client_address = client_address[0]  # Extract the client address from the tuple    
        # Submit each request to a new thread for concurrent handling
        self.executor.submit(self.__new_request_thread, request, client_address)
        
    # Method to create a new thread for each request
    def __new_request_thread(self, request, client_address):
        self.RequestHandlerClass(request, client_address, self)

# END AI CODE: ChatGPT. PROMPT: Create a Python HTTP server with a fixed-size thread pool to handle requests concurrently.

    # Method to close the server and save changes to disk
    def server_close(self):
        self.Loaded_Disk._save_changes_to_disk()
        super().server_close()

# Class to load and save order logs to/from disk
class OrderDiskLoader:
    def __init__(self, logs_file):
        self.logs_file = logs_file
        self._load_transaction_id_from_disk()
        self._load_order_logs_from_disk()

    # Method to load the last transaction ID from disk
    def _load_transaction_id_from_disk(self):
        try:
            with open(self.logs_file, 'r') as file:
                reader = csv.reader(file)
                for row in reader:
                    if row is not None:
                        params.last_transaction_id = row[0]
                # Convert last transaction ID to integer if it's not "TransactionID"
                params.last_transaction_id = int(params.last_transaction_id) if params.last_transaction_id!="TransactionID" else 0
        except FileNotFoundError as e:
            # Handle FileNotFoundError
            print(f"FileNotFound Exception : {e}")

    # Method to load order logs from disk
    def _load_order_logs_from_disk(self):
        try:
            with open(self.logs_file, 'r') as file:
                reader = csv.reader(file)
                for row in reader:
                    transaction_id = row[0]
                    name = row[1]
                    order_type = row[2]
                    quantity = int(row[3])

                    params.order_logs[transaction_id] = {
                        "name": name,
                        "orderType": order_type,
                        "quantity": quantity
                    }
            print(f"Order logs loaded from disk: {params.order_logs}")
        except FileNotFoundError:
            # If file not found, initialize empty catalog
            params.order_logs = {}

    # Method to save new order logs to disk
    def _save_changes_to_disk(self):
        print("Saving data to disk")
        try:
            with open(self.logs_file, 'a', newline='') as file:
                writer = csv.writer(file)
                for transaction_id, order_data in params.order_logs.items():
                    writer.writerow([
                        transaction_id,
                        order_data["name"],
                        order_data["orderType"],
                        order_data["quantity"]
                    ])
        except Exception as e:
            # Handle exceptions when saving to disk
            print(f"Unable to save data to disk with error: {e}")

# Method to run the server
def run_server(port, ORDER_LOGS):
    Loaded_Disk = OrderDiskLoader(ORDER_LOGS)
    server_address = ('', port)
    httpd = ThreadPoolHTTPServer(Loaded_Disk, server_address, RequestHandlerClass=lambda *args, **kwargs: OrderService(*args, **kwargs))
    print('Order service running on port', port)
    #register signal handler for graceful shutdown when SIGTERM or SIGINT is received
    signal.signal(signal.SIGTERM, lambda x,_: shutdown(x, httpd))
    signal.signal(signal.SIGINT, lambda x,_: shutdown(x, httpd))
    signal.signal(signal.SIGQUIT, lambda x,_: shutdown(x, httpd))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        #shutdown already handled by signal handler
        pass

def shutdown(sig, httpd):
    httpd.server_close()
    exit(0)

if __name__ == '__main__':
    # Define the port for the server to listen on
    parser = argparse.ArgumentParser(description="Order Service")

    # Add arguments with explicit names
    parser.add_argument('--port', type=int, help='Enter the port number for this order replica')
    parser.add_argument('--replica_id', type=int, help='Enter the id of this order replica')

    # Parse command-line arguments
    args = parser.parse_args()

    # Access parsed arguments
    print("PORT:", args.port)
    print("Replica_id:", args.replica_id)

    params.self_id = args.replica_id

    PORT = args.port
    if args.replica_id == 1:
        ORDER_LOGS_FILE = 'data/order_logs_1.csv'
    elif args.replica_id == 2:
        ORDER_LOGS_FILE = 'data/order_logs_2.csv'
    else:
        ORDER_LOGS_FILE = 'data/order_logs_3.csv'
    
    params.order_logs_file = ORDER_LOGS_FILE
    
    # Start the server
    run_server(PORT, ORDER_LOGS_FILE)
