from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
from concurrent.futures import ThreadPoolExecutor
import threading, json, time
import http.client
import os, sys
from socketserver import ThreadingMixIn
from LRUCache import LRUCache_Class
base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(base_dir)
from helper_functions import get_replica

LRUCache = LRUCache_Class(10)
global leader_id 
leader_lock = threading.Lock()

def notify_replicas(leader_id):
    """
    Method to notify all order replicas about the leader
    """
    replicas = [1,2,3]
    json_data = {
                    "leader": leader_id
                }
    json_data_str = json.dumps(json_data)
    print(f"This is replicas list:{replicas}")
    for id in replicas:
        try:
            print(f"Notifying id - {id}")
            replica_ip, replica_port = get_replica(str(id))
            replica_conn = http.client.HTTPConnection(replica_ip, replica_port)    
            replica_conn.request("POST", "/leader", json_data_str, headers={"Content-type": "application/json"})
            response = replica_conn.getresponse()
            response = response.read().decode()
            response = json.loads(response)
            print(f"Notification successful for {id}")
        except Exception as e:
            print(f"Notification failed for {id} with error: {e}")

def elect_leader():
    """
    Choose leader as the replica with the highest port number
    """
    id = 3
    while True:
        order_ip, order_port = get_replica(id)
        print(f"Trying replica {id} at order_port - {order_port}")
        try: 
            order_conn = http.client.HTTPConnection(order_ip, order_port)
            order_conn.request("GET", "/status")
            response = order_conn.getresponse().status
            print(response)
            if response == 200:
                print(f"Connection successful with order_replica id: {id}, hence leader elected!")
                with leader_lock:
                    global leader_id
                    leader_id = id
                # inform other order replicas about the leader
                notify_replicas(leader_id)
                break
        except Exception as e:
            print(f"Got an exception while connecting with order_replica id: {id} with error: {e}")
            id -= 1
            if id == 0:
                id = 3

def forward_request(request_type, stock=None, transaction_id = None, request_body=None):
    """
    Sends requests to the appropriate backend services (Catalog or Order Service).
    """
    catalog_ip = os.environ.get("CATALOG_IP", "localhost")
    catalog_conn = http.client.HTTPConnection(catalog_ip, 34000)

    leader_ip, leader_port = get_replica(leader_id)
    print(f"Leader replica ip - {leader_ip} and port - {leader_port}, and leader_id - {leader_id}")
    try:
        order_conn = http.client.HTTPConnection(leader_ip, leader_port)
        order_conn.request("GET", "/status")
        response = order_conn.getresponse().status
        print("connection established")
    except Exception as e:
        print(f"Could not establish connection with leader_replica with error: {e}")
        print(f"Electing new leader")
        elect_leader()
        leader_ip, leader_port = get_replica(leader_id)
        order_conn = http.client.HTTPConnection(leader_ip, leader_port)

    print("Backend connection successfully established")
    if request_type == "GET" and stock is not None:
        # Make a GET request to catalog service
        print("Make a GET request to catalog service")
        catalog_conn.request("GET", f"/{stock}")
        response = catalog_conn.getresponse()
        response_data = response.read().decode()
        catalog_conn.close()
        
    elif request_type == "GET" and transaction_id is not None:
        # Make a GET request to order service 
        print("Make a GET request to order service")
        order_conn.request("GET", f"/{transaction_id}")
        response = order_conn.getresponse()
        response_data = response.read().decode()
        order_conn.close()
        
    else:
        # Make a POST request to order service
        print("Make a POST request to order service")
        json_data_str = json.dumps(request_body)
        order_conn.request("POST", f"/orders", json_data_str, headers={"Content-type": "application/json"})
        print("placed")
        response = order_conn.getresponse()
        print(response)
        response_data = response.read().decode()
        order_conn.close()

    return json.loads(response_data)

class StockRequestHandler(BaseHTTPRequestHandler):
    """
    Handles HTTP GET and POST requests for stock queries and order placements.
    """
    def do_GET(self):
        print(f"Processing request in thread: {threading.current_thread().name}")
        parsed_path = urlparse(self.path)
        
        if parsed_path.path.split('/')[1] == "stocks":
            stock = parsed_path.path.split('/')[-1]
            self.get_stocks_api(stock)
        elif parsed_path.path.split('/')[1] == "orders":
            transaction_id = parsed_path.path.split('/')[-1]
            self.get_orders_api(transaction_id)
        else:
            self.get_leader_api()
        
    def get_stocks_api(self, stock):
        """
        Handles GET requests to retrieve stock information.
        """
        cache_response = LRUCache.get(stock)
        print(f"this is cache - {LRUCache.cache}")
        print(f"printing cache response - {cache_response}")

        if cache_response!= -1:
            print(f"product present in cache")
            response = {
                "data": cache_response
            }
        else:   
            response = forward_request(request_type="GET", stock=stock)
            print(response)
            if response.get("message") == "success":
                for stock, data in response.items():
                    if stock != 'message':
                        name = data.get('name')
                        quantity = data.get('quantity')
                        price = data.get('price')
                LRUCache.put(stock,response[stock])
                print(f"this is cache after insertion - {LRUCache.cache}")
                response = {
                        "data": {
                            "name": name,
                            "price": price,
                            "quantity": quantity
                        }
                    }
            else:
                response = {
                            "error": {
                                "code": 404,
                                "message": "Stock not found"
                                }
                            }

        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps(response).encode('utf-8'))

    def get_orders_api(self, transaction_id):
        """
        This GET API fetches order details from backend services
        """
        # Call backend service to get order information
        response = forward_request(request_type="GET", transaction_id=transaction_id)
        # Prepare response based on backend response
        if response.get("message") == "error":
            response = {
                "error": {
                    "code": 404,
                    "message": "transaction_id not found"
                }
            }
        else:
            response = {
                "data": {"transaction_id" : transaction_id,
                            "name": response[transaction_id]["name"],
                            "quantity":response[transaction_id]["quantity"],
                            "orderType": response[transaction_id]["orderType"] }
            }
        # Setting response headers
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        # Send JSON response
        self.wfile.write(json.dumps(response).encode('utf-8'))

    def get_leader_api(self):
        """
        This GET API fetches leader details
        """
        with leader_lock:
            response = {
                "data": {
                    "leader": leader_id
                }
            }
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        # Send JSON response
        self.wfile.write(json.dumps(response).encode('utf-8'))

    # POST request handler
    def do_POST(self):
        print(f"Processing request in thread: {threading.current_thread().name}")
        parsed_path = urlparse(self.path)
        if parsed_path.path.split('/')[1] == "order":
            print("entered")
            self.post_order_api()
        else:
            self.post_cache_api()

    def post_order_api(self):
        """
        Handles POST requests to place stock orders.
        """
        content_length = int(self.headers['Content-Length'])
        request_data = self.rfile.read(content_length)
        json_data = json.loads(request_data.decode('utf-8'))
        print(json_data)
        
        response = forward_request(request_type="POST", request_body=json_data)

        if response.get("message") == "success": 
            response = {
                        "data": {
                            "transaction_number": response.get("transaction_id")
                        }
                    }
            self.send_response(200)
        else:
            response = {
                        "error": {
                            "code": 404,
                            "message": "Stock not found"
                        }
                    }
            self.send_response(200)  # Keeping 200 OK for order failures
        
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps(response).encode('utf-8'))

    def post_cache_api(self):
        """
        This POST API is used by catalog backend service to clear the cache for a given product
        """
        content_length = int(self.headers['Content-Length'])
        post_data = self.rfile.read(content_length)
        json_data = json.loads(post_data.decode('utf-8'))
        print(json_data)
        stock = json_data["name"]
        # Remove the given stock from cache
        LRUCache.remove(stock)
        response = { "message" : "successly removed stock from cache"}
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        # Send JSON response
        self.wfile.write(json.dumps(response).encode('utf-8'))

    def finish(self):
        """
        Overrides the finish method to log thread completion.
        """
        print(f"Finishing request processing in thread: {threading.current_thread().name}")
        super().finish()

# BEGIN AI CODE: ChatGPT. PROMPT: Create a Python HTTP server with a fixed-size thread pool to handle requests concurrently.

class ThreadPoolHTTPServer(ThreadingMixIn, HTTPServer):
    """
    Custom HTTP server with a thread pool for handling multiple requests concurrently.
    """
    def __init__(self, *args, **kwargs):
        self.executor = ThreadPoolExecutor(max_workers=5)  # Adjust max_workers as needed
        super().__init__(*args, **kwargs)

    # Method to process incoming requests
    def process_request(self, request, client_address):
        print(f"process_request called from {client_address} ")
        client_address = client_address[0]  # Extract the client address from the tuple
        self.executor.submit(self.__new_request_thread, request, client_address)

    # Method to create a new thread for each request
    def __new_request_thread(self, request, client_address):
        self.RequestHandlerClass(request, client_address, self)

# END AI CODE: ChatGPT. PROMPT: Create a Python HTTP server with a fixed-size thread pool to handle requests concurrently.

def start_server(server_class=ThreadPoolHTTPServer, handler_class=StockRequestHandler, port=35000):
    """
    Initializes and starts the HTTP server.
    """
    server_address = ('', port)
    httpd = server_class(server_address, handler_class)
    print(f'Starting server on port {port}...')
    
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("Shutting down server...")
        httpd.server_close()


if __name__ == "__main__":
    leader_id = 3 # Initially set leader as replica 3 (highest port number)
    elect_leader()
    start_server()
