from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import threading
import csv
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse, parse_qs
import http.client
import signal
from socketserver import ThreadingMixIn
import os

# Class to hold shared attributes
class Memory_attributes:
    def __init__(self):
        # Initialize last order ID and a list to store new order logs
        self.last_transaction_id = 0
        self.new_order_logs = []

# Instance to store shared attributes
params = Memory_attributes()

# Define the OrderService class to handle order-related operations
class OrderService(BaseHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        # Initialize a lock for thread safety
        self.lock = threading.Lock()
        super().__init__(*args, **kwargs)
        # self.CATALOG_IP = os.environ.get("CATALOG_IP") if os.environ.get("CATALOG_IP") else "localhost"
        # self.CATALOG_PORT = 34567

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

    # POST request handler
    def do_POST(self):
        # Read the incoming POST data
        content_length = int(self.headers['Content-Length'])
        post_data = self.rfile.read(content_length)
        json_data = json.loads(post_data.decode('utf-8'))
        stock_name = json_data.get("name")
        quantity = json_data.get("quantity")
        type = json_data.get("type")
       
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
                    params.new_order_logs.append((new_transaction_id, stock_name, type, quantity))
            else:
                response = {"message": "error"}

        except Exception as e:
            print(f"Error encountered : {e}")   
                      
        # Send the HTTP response
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(response).encode('utf-8'))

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

    # Method to save new order logs to disk
    def _save_changes_to_disk(self):
        print("Saving data to disk")
        try:
            with open(self.logs_file, 'a', newline='') as file:
                writer = csv.writer(file)
                for log in params.new_order_logs:
                    writer.writerow([log[0], log[1], log[2], log[3]])
                #reset new_order_logs after saving to disk    
                params.new_order_logs = []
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
    PORT = 34001
    # Define the path to the order logs file
    ORDER_LOGS_FILE = 'data/order.csv'
    # Start the server
    run_server(PORT, ORDER_LOGS_FILE)
