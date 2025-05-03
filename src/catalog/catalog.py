from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse
import threading
import signal
import csv
import json
import http.client
import time
import os, sys
base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(base_dir)
from threadpool_http_server import ThreadPoolHTTPServer

from RWLock import RWLock

# Class to store shared catalog data in memory
class CatalogData:
    def __init__(self):
        self.data = {}  # Dictionary to hold catalog data

# Shared instance of catalog data
catalog_data = CatalogData()

# HTTP request handler for the catalog service
class CatalogService(BaseHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        # Initialize a rw lock for thread safety
        self.rw_lock = RWLock()
        # Print the current catalog data
        # print(f"Printing catalog_data:{catalog_data.data}")
        super().__init__(*args, **kwargs)

    """Handles GET requests to retrieve stock details."""
    def do_GET(self):
        # print(f"Processing GET request in thread: {threading.current_thread().name}")
        stock_name = urlparse(self.path).path.split('/')[-1]
        print(f"[GET] Stock requested: {stock_name} (Thread: {threading.current_thread().name})")

        self.rw_lock.acquire_read_lock()
        try:
            stock_info = catalog_data.data.get(stock_name)
            # print(stock_info)
            if stock_info:
                response = {
                    "message": "success",
                    stock_name: {
                        "name": stock_name,
                        "quantity": catalog_data.data[stock_name]["quantity"],
                        "price": catalog_data.data[stock_name]["price"],
                        "tradingVolume": catalog_data.data[stock_name]["tradingVolume"]
                    }
                }   
            else:
                response = {"message": "stock not found"}
        finally:
            self.rw_lock.release_read_lock()

        self.respond_json(response)

    """Handles POST requests to update stock quantity."""
    def do_POST(self):
        length = int(self.headers.get('Content-Length', 0))
        payload = json.loads(self.rfile.read(length))
        stock_name = payload.get("name")
        quantity = payload.get("quantity")
        order_type = payload.get("type")

        # print(f"[POST] {order_type} {quantity} units of {stock_name} (Thread: {threading.current_thread().name})")

        self.rw_lock.acquire_write_lock()
        try:
            stock_info = catalog_data.data.get(stock_name)
            if stock_info:
                if order_type == "buy" and stock_info["quantity"] >= quantity:
                    stock_info["quantity"] -= quantity
                    stock_info["tradingVolume"] += quantity
                    clear_cache(stock_name)
                    message = "success"
                elif order_type == "sell":
                    stock_info["quantity"] += quantity
                    stock_info["tradingVolume"] += quantity
                    clear_cache(stock_name)
                    message = "success"
                else:
                    message = "insufficient stock" if order_type == "buy" else "invalid order type"
            else:
                message = "stock not found"
        finally:
            self.rw_lock.release_write_lock()

        self.respond_json({"message": message})

    def respond_json(self, data):
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    """Clean up resources after request handling."""
    def finish(self):
        # print(f"Completing request in thread: {threading.current_thread().name}")
        super().finish()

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

    def save(self):
        """Saves catalog data from memory back to disk."""
        print("Saving catalog data to disk...")
        try:
            with open(self.catalog_file, 'w', newline='') as file:
                writer = csv.writer(file)
                for stock, details in catalog_data.data.items():
                    writer.writerow([stock, details.get("tradingVolume"), details.get("price"), details.get("quantity")])
        except Exception as e:
            print(f"Error saving catalog data: {e}")

# Utility to clear cache
def clear_cache(stock_name):
    try:
        print(f"Clearing cache for {stock_name}")
        conn = http.client.HTTPConnection('localhost', 35000)
        payload = json.dumps({"name": stock_name})
        conn.request("POST", "/cache", payload, headers={"Content-type": "application/json"})
        response = conn.getresponse()
        print(json.loads(response.read().decode()))
    except Exception as e:
        print(f"Error clearing cache for {stock_name}: {e}")
    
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
    server_address = ('', port)
    httpd = ThreadPoolHTTPServer(server_address, RequestHandlerClass=CatalogService,max_workers=5, disk_loader=CatalogDiskLoader(catalog_file))
    print(f'Catalog service running on port {port}')
    
    restock_thread = threading.Thread(target=restock_catalog)
    restock_thread.start()

    signal.signal(signal.SIGTERM, lambda x,_: shutdown(x, httpd, restock_thread))
    signal.signal(signal.SIGINT, lambda x,_: shutdown(x, httpd, restock_thread))

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        # exits already handled by signal handlers
        pass

def shutdown(sig, httpd, restock_thread):
    """Handles graceful shutdown of the server."""
    print(f"Received signal {sig}, shutting down server")
    # wait for restock thread to finish
    restock_thread.run = False
    httpd.server_close()
    exit(0)

 
if __name__ == '__main__':
    # Define the port for the server to listen on
    PORT = 34000
    # Define the path to the catalog file
    CATALOG_FILE = 'data/catalog.csv'
    # Start the server
    run_server(PORT, CATALOG_FILE)