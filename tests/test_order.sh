#!/usr/bin/env bash

BASE_URL="http://localhost:34003"    # adjust to the replica’s host:port

echo "===== Order service basic tests ====="

# 1. Service status
echo -e "\n[1] GET /status"
curl -s "$BASE_URL/status"

# 2. Current last transaction ID
echo -e "\n[2] GET /last"
curl -s "$BASE_URL/last"

# 3. Place BUY order (5× GameStart)
echo -e "\n[3] POST /orders (buy 5 GameStart)"
curl -s -X POST -H "Content-Type: application/json" \
     -d '{"name":"GameStart","quantity":5,"type":"buy"}' \
     "$BASE_URL/orders"

# 4. Confirm last transaction ID incremented
echo -e "\n[4] GET /last (after buy)"
curl -s "$BASE_URL/last"

# 5. Fetch order #35 
echo -e "\n[5] GET /35   (details of order no 35)"
curl -s "$BASE_URL/35"

# 6. Trigger “insufficient stock” error
echo -e "\n[6] POST /orders (buy 100000 GameStart)"
curl -s -X POST -H "Content-Type: application/json" \
     -d '{"name":"GameStart","quantity":100000,"type":"buy"}' \
     "$BASE_URL/orders"

# 7. Place SELL order (2× GameStart)
echo -e "\n[7] POST /orders (sell 2 GameStart)"
curl -s -X POST -H "Content-Type: application/json" \
     -d '{"name":"GameStart","quantity":2,"type":"sell"}' \
     "$BASE_URL/orders"

# 8. Fetch a non‑existent order to hit error path
echo -e "\n[8] GET /9999  (should return error)"
curl -s "$BASE_URL/9999"