from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import threading
import csv
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse, parse_qs
from socketserver import ThreadingMixIn
import signal
import os
import time
import http.client

# BEGIN AI CODE: ChatGPT. PROMPT: Implement a read write lock in python.

# Read-Write Lock implementation for thread safety
class RWLock:
    def __init__(self):
        self.lock = threading.Lock()
        self.read_ready = threading.Condition(self.lock)
        self.readers = 0

    def acquire_read_lock(self):
        with self.lock:
            self.readers += 1

    def release_read_lock(self):
        with self.lock:
            self.readers -= 1
            if self.readers == 0:
                self.read_ready.notify_all()

    def acquire_write_lock(self):
        self.lock.acquire()  # Correctly acquire the write lock
        while self.readers > 0:
            self.read_ready.wait()

    def release_write_lock(self):
        self.lock.release()

# END AI CODE: ChatGPT. PROMPT: Implement a read write lock in python.

# Class to store shared catalog data in memory
class CatalogData:
    def __init__(self):
        self.data = {}  # Dictionary to hold catalog data

# Shared instance of catalog data
catalog_data = CatalogData()

def clear_cache(stock):
    front_end_conn = http.client.HTTPConnection('localhost', 35000)
    json_data = {
                    "name": stock,
                }
    json_data_str = json.dumps(json_data)
    front_end_conn.request("POST", "/cache", json_data_str, headers={"Content-type": "application/json"})
    response = front_end_conn.getresponse()
    response = response.read().decode()
    response = json.loads(response)
    print(response)

# HTTP request handler for the catalog service
class CatalogService(BaseHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        # Initialize a rw lock for thread safety
        self.rw_lock = RWLock()
        # Print the current catalog data
        print(f"Printing catalog_data:{catalog_data.data}")
        super().__init__(*args, **kwargs)

    """Handles GET requests to retrieve stock details."""
    def do_GET(self):
        print(f"Processing GET request in thread: {threading.current_thread().name}")
        parsed_path = urlparse(self.path)
        print(parsed_path)
        stock_name = parsed_path.path.split('/')[-1]

        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()

        self.rw_lock.acquire_read_lock()
        try:
            if stock_name in catalog_data.data:
                response_data = {
                    "message": "success",
                    stock_name: {
                        "name": stock_name,
                        "quantity": catalog_data.data[stock_name]["quantity"],
                        "price": catalog_data.data[stock_name]["price"],
                        "tradingVolume": catalog_data.data[stock_name]["tradingVolume"]
                    }
                }
            else:
                response_data = {"message": "stock not found"}
        finally:
            self.rw_lock.release_read_lock()

        self.wfile.write(json.dumps(response_data).encode('utf-8'))

    """Handles POST requests to update stock quantity."""
    def do_POST(self):
        content_length = int(self.headers['Content-Length'])
        post_data = self.rfile.read(content_length)
        json_data = json.loads(post_data.decode('utf-8'))

        print(json_data)

        stock_name = json_data.get("name")
        quantity = json_data.get("quantity")
        order_type = json_data.get("type")  # "buy" or "sell"

        self.rw_lock.acquire_write_lock()
        try:
            if stock_name in catalog_data.data:
                print(stock_name)
                if order_type == "buy":
                    if catalog_data.data[stock_name]["quantity"] >= quantity:
                        catalog_data.data[stock_name]["quantity"] -= quantity
                        catalog_data.data[stock_name]["tradingVolume"] += quantity
                        message = "success"
                        print("successful")
                        clear_cache(stock_name)
                    else:
                        message = "insufficient stock"
                elif order_type == "sell":
                    catalog_data.data[stock_name]["quantity"] += quantity
                    catalog_data.data[stock_name]["tradingVolume"] += quantity
                    message = "success"
                else:
                    message = "invalid order type"
            else:
                message = "stock not found"
        finally:
            self.rw_lock.release_write_lock()

        print("final")
        print(message)
        self.send_response(200)
        self.end_headers()
        response = {"message": message}
        self.wfile.write(json.dumps(response).encode('utf-8'))

    """Clean up resources after request handling."""
    def finish(self):
        print(f"Completing request in thread: {threading.current_thread().name}")
        super().finish()

# BEGIN AI CODE: ChatGPT. PROMPT: Create a Python HTTP server with a fixed-size thread pool to handle requests concurrently.

# Thread-pool-based HTTP server with ThreadPoolExecutor support
class ThreadPoolHTTPServer(ThreadingMixIn, HTTPServer):
    def __init__(self, Loaded_Disk, *args, **kwargs):
        # Initialize ThreadPoolExecutor with max_workers
        self.executor = ThreadPoolExecutor(max_workers=5)
        self.RequestHandlerClass = kwargs["RequestHandlerClass"]
        self.Loaded_Disk = Loaded_Disk
        print(Loaded_Disk)
        super().__init__(*args, **kwargs)

    # Processes incoming client requests using a thread pool 
    def process_request(self, request, client_address):
        print(f"process_request called from {client_address}")
        self.executor.submit(self.process_request_thread, request, client_address)

    def process_request_thread(self, request, client_address):
        """Handles the request in a separate thread."""
        try:
            self.RequestHandlerClass(request, client_address, self)
        except Exception as e:
            print(f"Error handling request from {client_address}: {e}")

# END AI CODE: ChatGPT. PROMPT: Create a Python HTTP server with a fixed-size thread pool to handle requests concurrently.

    # Handles server shutdown and saves catalog data to disk
    def server_close(self):
        self.Loaded_Disk.save_catalog_to_disk()
        super().server_close()


# Class to handle catalog data persistence
class CatalogDiskLoader:
    def __init__(self, catalog_file):
        self.catalog_file = catalog_file
        self.load_catalog_from_disk()

    def load_catalog_from_disk(self):
        """Loads catalog data from disk into memory."""
        try:
            with open(self.catalog_file, 'r') as file:
                reader = csv.reader(file)
                for row in reader:
                    catalog_data.data[row[0]] = {
                        "tradingVolume": int(row[1]),
                        "price": float(row[2]),
                        "quantity": int(row[3])
                    }
        except FileNotFoundError:
            catalog_data.data = {}

    def save_catalog_to_disk(self):
        """Saves catalog data from memory back to disk."""
        print("Saving catalog data to disk...")
        try:
            with open(self.catalog_file, 'w', newline='') as file:
                writer = csv.writer(file)
                for stock, details in catalog_data.data.items():
                    writer.writerow([stock, details.get("tradingVolume"), details.get("price"), details.get("quantity")])
        except Exception as e:
            print(f"Error saving catalog data: {e}")

def restock_catalog():
    t = threading.current_thread()
    while getattr(t, "run", True):
        #run every 10 seconds
        time.sleep(10)
        for stock in catalog_data.data:
            if catalog_data.data[stock]["quantity"] == 0:
                catalog_data.data[stock]["quantity"] = 100
                print(f"Restocked {stock} to 100")
                #ask front end to clear cache
                clear_cache(stock)

# Method to start the server
def run_server(port, catalog_file):
    """Initializes and starts the HTTP server."""
    disk_loader = CatalogDiskLoader(catalog_file)
    server_address = ('', port)
    httpd = ThreadPoolHTTPServer(disk_loader, server_address, RequestHandlerClass=CatalogService)
    print(f'Catalog service running on port {port}')
    
    restock_thread = threading.Thread(target=restock_catalog)
    restock_thread.start()

    signal.signal(signal.SIGTERM, lambda x,_: shutdown(x, httpd))
    signal.signal(signal.SIGINT, lambda x,_: shutdown(x, httpd))
    signal.signal(signal.SIGQUIT, lambda x,_: shutdown(x, httpd))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        # exits already handled by signal handlers
        pass

def shutdown(sig, httpd):
    """Handles graceful shutdown of the server."""
    httpd.server_close()
    exit(0)

 
if __name__ == '__main__':
    # Define the port for the server to listen on
    PORT = 34000
    # Define the path to the catalog file
    CATALOG_FILE = 'data/catalog.csv'
    # Start the server
    run_server(PORT, CATALOG_FILE)
