## Getting started

The `order`, `frontend` and `catalog` services are in their respective directories.

Step 1: Start the catalog service using
```
python3 catalog.py
```

Step 2: Then start the order replicas using
```
python3 order.py --port <port> --replica_id <id>
```

Step 3: Then start the frontend

With caching:
```
python3 front_end.py --cache on
```
Without caching:
```
python3 front_end.py --cache off
```
Step 4: And then the client using
```
python3 client.py
```
### Note:  the hosts and port numbers can be configured in `config.properties`

