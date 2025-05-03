from http.server import HTTPServer
from socketserver import ThreadingMixIn
from concurrent.futures import ThreadPoolExecutor

# BEGIN AI CODE: ChatGPT. PROMPT: Create a Python HTTP server with a fixed-size thread pool to handle requests concurrently.

class ThreadPoolHTTPServer(ThreadingMixIn, HTTPServer):
    def __init__(self, *args, max_workers=5, disk_loader=None, **kwargs):
        self.executor = ThreadPoolExecutor(max_workers=max_workers)
        self.disk_loader = disk_loader
        super().__init__(*args, **kwargs)

    def process_request(self, request, client_address):
        print()
        print(f"[ThreadPool] Handling request from {client_address}")
        self.executor.submit(self.__new_request_thread, request, client_address)

    def __new_request_thread(self, request, client_address):
        try:
            self.RequestHandlerClass(request, client_address, self)
        except Exception as e:
            print(f"[ThreadPool] Error in request thread: {e}")

    def server_close(self):
        if self.disk_loader and hasattr(self.disk_loader, 'save'):
            print("[ThreadPool] Saving state before shutdown...")
            self.disk_loader.save()
        super().server_close()

# END AI CODE: ChatGPT. PROMPT: Create a Python HTTP server with a fixed-size thread pool to handle requests concurrently.