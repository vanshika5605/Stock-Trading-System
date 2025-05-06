#!/bin/bash

rm -rf logs
mkdir logs

probs=(0.0 0.2 0.4 0.6 0.8)

for p in "${probs[@]}"
do
  echo "Running 5 clients for p = $p"
  for i in {1..5}
  do
    python3 client.py --client_id=$i --order_prob=$p > /dev/null 2>&1 &
  done
  wait
  echo "Finished for p = $p"
done

echo "All client runs complete."
