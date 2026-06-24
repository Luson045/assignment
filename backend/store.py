import threading

class Store:
    def __init__(self):
        self.lock = threading.Lock()
        self.users: dict = {}
        self.transactions: list = []
        self.seen_keys: set = set()


store = Store()
