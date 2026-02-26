# Distributed Stock Trading System

A fault-tolerant, high-availability stock trading platform implemented as a Dockerized, multi-tier microservice system.  
Built to support concurrent client traffic with low-latency reads via an in-memory LRU cache, replicated order storage, and crash-recovery behavior.

## Highlights
- **Fault-tolerant + highly available**: replicated order service with leader routing and automatic failover.
- **Concurrent request handling**: dynamic thread pools for multi-client workloads.
- **Low-latency reads**: server-side **LRU cache** for stock quote lookups with push-based invalidation after trades.
- **AWS performance validation**: achieved **1,000+ concurrent requests/second** with **sub-150 ms** average response latency (workload details below).
- **Containerized deployment**: services run as separate containers or processes for local and cloud deployment.

---

## Architecture

### Services
- **Frontend Service (API Gateway)**
  - Exposes REST APIs to clients
  - Checks the LRU cache for `GET /stocks/<stock_name>`
  - Forwards requests to Catalog and to the Order Leader

- **Catalog Service**
  - Stores stock metadata and available volume (initialized with 10+ stocks, each with initial volume 100)
  - Sends cache invalidation messages to Frontend after successful trades

- **Order Service (3 replicas)**
  - **Leader-follower replication**
  - Leader persists new orders and replicates them to followers
  - Followers can catch up after downtime by requesting missing orders

### High-level flow
1. Client calls `GET /stocks/<stock_name>`
2. Frontend checks LRU cache
   - Cache hit: return cached quote
   - Cache miss: fetch from Catalog, store in cache, return response
3. Client optionally submits a trade `POST /orders`
4. Frontend forwards trade to the Order Leader
5. Leader persists the order and propagates it to followers
6. Catalog sends an invalidation request to Frontend to evict the traded stock from cache

---

## API

### Get stock quote
`GET /stocks/<stock_name>`

Example response:
```json
{
  "data": {
    "name": "AAPL",
    "price": 123.45,
    "volume": 100
  }
}
```

### Place an order
`POST /orders`

Example request:
```json
{
  "name": "AAPL",
  "type": "buy",
  "quantity": 3
}
```

Example response:
```json
{
  "data": {
    "number": 42,
    "name": "AAPL",
    "type": "buy",
    "quantity": 3
  }
}
```

### Query an existing order
`GET /orders/<order_number>`

Success:
```json
{
  "data": {
    "number": 42,
    "name": "AAPL",
    "type": "buy",
    "quantity": 3
  }
}
```

Not found:
```json
{
  "error": {
    "code": 404,
    "message": "Order number 42 not found"
  }
}
```

---

## Caching

- Frontend maintains an in-memory cache for stock quote responses.
- Cache size is **configurable at startup** and should be set lower than the number of stocks to trigger eviction.
- Uses **LRU (least recently used)** replacement.
- **Consistency**: after each successful trade, Catalog pushes an invalidation request so the Frontend removes that stock from cache.

Suggested config knobs:
- `CACHE_ENABLED=true|false`
- `CACHE_SIZE=<int>`

---

## Replication

- Order service runs with **3 replicas**, each with a unique replica ID and its own local database file.
- Leader is selected deterministically by the Frontend:
  - Frontend picks the highest replica ID that responds to health checks.
- Reads and writes for orders go to the leader:
  - On successful trades, the leader replicates the new order to followers.

---

## Fault tolerance

### Leader failover
- If the leader becomes unresponsive, Frontend re-runs leader selection and continues handling:
  - `POST /orders`
  - `GET /orders/<order_number>`

### Replica catch-up after restart
- When a replica restarts after a crash:
  - It checks its latest local order number
  - Requests missed orders from peers
  - Applies updates until it is consistent

---

## Running locally

This repo is structured for local microservice execution and containerized deployment.

### Option A: Docker Compose (recommended)
```bash
docker compose up --build
```

### Option B: Run services as separate processes
Run each service in its own terminal (or use your preferred process manager).  
If you have service-specific instructions in `docs/`, follow those steps.

---

## Testing

- Unit and integration tests live in `tests/`.
- End-to-end checks validate:
  - trade correctness
  - cache invalidation behavior
  - replication consistency
  - leader failover correctness
  - replica catch-up after restart

Run:
```bash
pytest -q
```

---

## Performance evaluation (AWS)

### Workload
5 clients generate traffic across multiple iterations:
1. query a random stock
2. with probability **p**, submit a follow-up trade request

`p` is swept: **0%, 20%, 40%, 60%, 80%**

### Metrics
- request latency for:
  - `GET /stocks/<stock_name>`
  - `POST /orders`
  - `GET /orders/<order_number>`
- caching impact:
  - compare results with caching **ON** vs **OFF**
- cache eviction trace:
  - show which items are in cache over time, demonstrating LRU replacement

### Result summary
- Sustained **1,000+ concurrent requests/second**
- **Sub-150 ms** average response latency under tested workload

---

## Failure injection experiments

While clients are running:
- Kill a random order replica, then restart it after a delay
- Repeat multiple times, including killing the leader

Verify:
- client-visible behavior is transparent or minimally disruptive
- all replicas converge to consistent order state (same logical order history)

---

## Course context

Built as part of **COMPSCI 677: Distributed and Operating Systems**.  
Focus areas: replication, caching, consistency, fault tolerance, and cloud deployment.
