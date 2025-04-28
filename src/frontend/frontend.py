from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
from concurrent.futures import ThreadPoolExecutor
import threading, json, time
import http.client
import os
from socketserver import ThreadingMixIn
from LRUCache import LRUCache_Class

LRUCache = LRUCache_Class(10)

def forward_request(request_type, stock=None, request_body=None):
    """
    Sends requests to the appropriate backend services (Catalog or Order Service).
    """
    catalog_ip = os.environ.get("CATALOG_IP", "localhost")
    order_ip = os.environ.get("ORDER_IP", "localhost")
    
    if request_type == "GET":
        conn = http.client.HTTPConnection(catalog_ip, 34000)
        conn.request("GET", f"/stocks/{stock}")
    else:
        conn = http.client.HTTPConnection(order_ip, 34001)
        json_data_str = json.dumps(request_body)
        conn.request("POST", "/orders", json_data_str, headers={"Content-type": "application/json"})
    
    response = conn.getresponse()
    response_data = response.read().decode()
    conn.close()
    
    return json.loads(response_data)

class StockRequestHandler(BaseHTTPRequestHandler):
    """
    Handles HTTP GET and POST requests for stock queries and order placements.
    """
    def do_GET(self):
        """
        Handles GET requests to retrieve stock information.
        """
        print(f"Processing request in thread: {threading.current_thread().name}")
        parsed_path = urlparse(self.path)
        stock = parsed_path.path.split('/')[-1]

        cache_response = LRUCache.get(stock)
        print(f"this is cache - {LRUCache.cache}")
        print(f"printing cache response - {cache_response}")

        if cache_response!= -1:
            print(f"product present in cache")
            response = {
                "data": {stock: cache_response}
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

    # POST request handler
    def do_POST(self):
        print(f"Processing request in thread: {threading.current_thread().name}")
        parsed_path = urlparse(self.path)
        if parsed_path.path.split('/')[1] == "order":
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
    start_server()
