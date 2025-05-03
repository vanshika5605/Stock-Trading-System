#!/usr/bin/env bash

BASE_URL="http://localhost:34000"      # change if the port differs

echo "===== Catalog service basic tests ====="

# 1. GET existing stock (assumes GameStart is in catalog.csv)
echo -e "\n[1] GET /GameStart"
curl -s "$BASE_URL/GameStart"

# 2. GET non‑existent stock
echo -e "\n[2] GET /DoesNotExist"
curl -s "$BASE_URL/DoesNotExist"

# 3. POST buy 10 units of GameStart
echo -e "\n[3] POST buy 10 GameStart"
curl -s -X POST -H "Content-Type: application/json" \
     -d '{"name":"GameStart","quantity":10,"type":"buy"}' \
     "$BASE_URL/order"

# 4. GET again to confirm quantity decreased
echo -e "\n[4] GET /GameStart after buy"
curl -s "$BASE_URL/GameStart"

# 5. POST buy an excessive amount (should fail with \"insufficient stock\")
echo -e "\n[5] POST buy 10000 GameStart"
curl -s -X POST -H "Content-Type: application/json" \
     -d '{"name":"GameStart","quantity":10000,"type":"buy"}' \
     "$BASE_URL/order"


# 6. POST sell 20 units of GameStart
echo -e "\n[6] POST sell 20 GameStart"
curl -s -X POST -H "Content-Type: application/json" \
     -d '{"name":"GameStart","quantity":20,"type":"sell"}' \
     "$BASE_URL/order"

# 7. GET again to confirm quantity increased
echo -e "\n[7] GET /GameStart after sell"
curl -s "$BASE_URL/GameStart" 