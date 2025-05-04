from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse
from LRUCache import LRUCache_Class
import argparse
import threading, json, time, http.client, os, sys
base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(base_dir)
from helper_functions import get_replica
from threadpool_http_server import ThreadPoolHTTPServer

global leader_id 
USE_CACHE = True    # default
LRUCache = LRUCache_Class(10)
leader_lock = threading.Lock()

def notify_replicas(leader_id):
    """
    Method to notify all order replicas about the leader
    """
    replicas = [1, 2, 3]
    data = json.dumps({"leader": leader_id})
    for rid in replicas:
        try:
            ip, port = get_replica(str(rid))
            conn = http.client.HTTPConnection(ip, port)
            conn.request("POST", "/leader", data, headers={"Content-type": "application/json"})
            resp = conn.getresponse().read().decode()
            print(f"Notified replica of the leader election {rid}: {resp}")
        except Exception as e:
            print(f"Failed to notify replica {rid}: {e}")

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
                print(f"New leader with replica id {id} elected!")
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
    # print(f"Leader replica ip - {leader_ip} and port - {leader_port}, and leader_id - {leader_id}")
    try:
        order_conn = http.client.HTTPConnection(leader_ip, leader_port)
        order_conn.request("GET", "/status")
        if order_conn.getresponse().status != 200:
            raise Exception("Leader not responding")
    except:
        elect_leader()
        leader_ip, leader_port = get_replica(leader_id)
        order_conn = http.client.HTTPConnection(leader_ip, leader_port)

    if request_type == "GET" and stock is not None:
        # Make a GET request to catalog service
        print("Making a GET request to catalog service")
        catalog_conn.request("GET", f"/{stock}")
        return json.loads(catalog_conn.getresponse().read().decode())
    elif request_type == "GET" and transaction_id is not None:
        # Make a GET request to order service 
        print("Make a GET request to order service")
        order_conn.request("GET", f"/{transaction_id}")
        return json.loads(order_conn.getresponse().read().decode())
    else:
        # Make a POST request to order service
        print("Make a POST request to order service")
        body = json.dumps(request_body)
        order_conn.request("POST", "/orders", body, headers={"Content-type": "application/json"})
        return json.loads(order_conn.getresponse().read().decode())

class StockRequestHandler(BaseHTTPRequestHandler):
    """
    Handles HTTP GET and POST requests for stock queries and order placements.
    """
    def do_GET(self):
        path = urlparse(self.path).path.split("/")
        if path[1] == "stocks":
            self.get_stocks_api(path[-1])
        elif path[1] == "orders":
            self.get_orders_api(path[-1])
        else:
            self.get_leader_api()
        
    def get_stocks_api(self, stock):
        """
        Handles GET requests to retrieve stock information.
        """
        print(f"Current cache state - {LRUCache.cache}")
        
        if USE_CACHE:
            cached = LRUCache.get(stock)
        else:
            cached = -1                # force cache miss

        if cached == -1:
            print(f"Stock {stock} not found in cache")
            backend_response = forward_request("GET", stock=stock)
            if backend_response.get("message") == "success":
                stock_data = backend_response[stock]
                if USE_CACHE:
                    LRUCache.put(stock, stock_data)
                print(f"Cache state after insertion - {LRUCache.cache}")
                response = {"data": stock_data}
            else:
                print("Stock not found")
                response = {"error": {"code": 404, "message": "Stock not found"}}
        else:
            print(f"Stock {stock} found in cache")
            response = {"data": cached}
        self.respond_json(response)

    def get_orders_api(self, transaction_id):
        """
        This GET API fetches order details from backend services
        """
        # Call backend service to get order information
        data = forward_request("GET", transaction_id=transaction_id)
        if data.get("message") == "error":
            response = {"error": {"code": 404, "message": "transaction_id not found"}}
        else:
            response = {"data": {"transaction_id": transaction_id, **data[transaction_id]}}
        self.respond_json(response)

    def get_leader_api(self):
        """
        This GET API fetches leader details
        """
        with leader_lock:
            self.respond_json({"data": {"leader": leader_id}})

    # POST request handler
    def do_POST(self):
        # print(f"Processing request in thread: {threading.current_thread().name}")
        path = urlparse(self.path).path.split("/")
        if path[1] == "order":
            self.post_order_api()
        else:
            self.post_cache_api()

    def post_order_api(self):
        """
        Handles POST requests to place stock orders.
        """
        length = int(self.headers.get('Content-Length'))
        data = json.loads(self.rfile.read(length).decode())
        result = forward_request("POST", request_body=data)
        print(result)
        if result.get("message") == "success":
            self.respond_json({"data": {"transaction_number": result["transaction_id"]}})
        else:
            self.respond_json({"error": {"code": 404, "message": "Error while placing order"}})

    def post_cache_api(self):
        """
        This POST API is used by catalog backend service to clear the cache for a given product
        """
        length = int(self.headers.get('Content-Length'))
        data = json.loads(self.rfile.read(length).decode())
        print(f"Removing stock {data['name']} from cache")
        if USE_CACHE:
            LRUCache.remove(data["name"])
        self.respond_json({"message": "successfully removed stock from cache"})
        print("Cache after removal: ", LRUCache.cache)

    def respond_json(self, data):
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def finish(self):
        """
        Overrides the finish method to log thread completion.
        """
        # print(f"Finishing request processing in thread: {threading.current_thread().name}")
        super().finish()

def start_server(server_class=ThreadPoolHTTPServer, handler_class=StockRequestHandler, port=35000):
    """
    Initializes and starts the HTTP server.
    """
    server_address = ('', port)
    httpd = server_class(server_address, handler_class, max_workers=5)
    print(f'Starting server on port {port}...')
    
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("Shutting down server...")
        httpd.server_close()

# BEGIN AI CODE: ChatGPT. PROMPT: Help me implement a toggle on and off when starting a service, to use caching or not use caching.

def parse_cli():
    """
    Parse --cache on|off (also supports env var USE_CACHE=0/1).
    """
    parser = argparse.ArgumentParser(description="Front-end service")
    parser.add_argument(
        "--cache",
        choices=["on", "off"],
        default=None,
        help="Enable or disable in-memory cache (default: on)",
    )
    args = parser.parse_args()

    env_flag = os.getenv("USE_CACHE")          # e.g. 0 / 1
    if args.cache:                             # CLI takes priority
        return args.cache == "on"
    if env_flag is not None:
        return env_flag != "0"
    return True    

# END AI CODE: ChatGPT. PROMPT: Help me implement a toggle on and off when starting a service, to use caching or not use caching.

if __name__ == "__main__":
    USE_CACHE = parse_cli()     # <-- sets the global flag
    leader_id = 3 # Initially set leader as replica 3 (highest port number)
    elect_leader()
    start_server()
