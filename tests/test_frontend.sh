#!/usr/bin/env bash

BASE_URL="http://localhost:35000"     # change if your front‑end runs elsewhere

echo "===== Front‑end service basic tests ====="

# 1. Leader info
echo -e "\n[1] GET /leader"
curl -s "$BASE_URL/leader"

# 2. Stock lookup – first time (cache miss → backend)
echo -e "\n[2] GET /stocks/GameStart   (expect backend fetch)"
curl -s "$BASE_URL/stocks/GameStart"

# 3. Stock lookup – second time (should hit cache)
echo -e "\n[3] GET /stocks/GameStart   (expect cache hit)"
curl -s "$BASE_URL/stocks/GameStart"

# 4. Place BUY order (5× GameStart) via frontend
echo -e "\n[4] POST /order  (buy 5 GameStart)"
curl -s -X POST -H "Content-Type: application/json" \
     -d '{"name":"GameStart","quantity":5,"type":"buy"}' \
     "$BASE_URL/order"

# 5. Fetch order #44 back through frontend
echo -e "\n[5] GET /orders/44"
curl -s "$BASE_URL/orders/44"

# 6. Invalidate just‑cached stock (simulate catalog telling frontend to clear)
echo -e "\n[6] POST /cache   (remove GameStart)"
curl -s -X POST -H "Content-Type: application/json" \
     -d '{"name":"GameStart"}' \
     "$BASE_URL/cache"

# 7. Stock lookup again – should miss cache and re‑fetch
echo -e "\n[7] GET /stocks/GameStart   (after cache clear)"
curl -s "$BASE_URL/stocks/GameStart"

# 8. Oversized BUY to hit error path (“insufficient stock”)
echo -e "\n[8] POST /order  (buy 100000 GameStart – expect error)"
curl -s -X POST -H "Content-Type: application/json" \
     -d '{"name":"GameStart","quantity":100000,"type":"buy"}' \
     "$BASE_URL/order"

# 9. Fetch non‑existent order ID to get 404‑style response
echo -e "\n[9] GET /orders/9999  (should return error)"
curl -s "$BASE_URL/orders/9999"