import threading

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