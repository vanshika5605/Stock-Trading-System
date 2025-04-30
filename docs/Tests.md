# Tests

All the tests below were performed using a Cache size of 10, order probability (p) of 0.5 and number of queries per client as 3, unless otherwise mentioned.

First we start the frontend service, catalog service and 2 order replicas with ids -1 and 2.

// add screenshots of starting

### Test 1: Testing if the caching is working (Part 1)

Launch client multiple times to see if caching is working

// add screenshots

Upon receiving a request from the client, the front_end first checks if the stock details are mentioned in the cache. If not, then it proceeds with making a GET request to the catalog service to fetch stock details.

We can observe how caching is implemented in the below logs from frontend:

// add ss

We can see when the client requested information about "GameStart" the first time, the product info was not present in cache, hence the front_end made a GET request to the catalog service to fetch the details. However, when the client again requested the "GameStart" info, this time the details were present in the cache and hence no backend request was made this time.

Also, whenever the order service restocks or places an order, it sends a request to the front_end service to remove that product information from cache.

// add ss

### Test 2: Testing if the replication is working (Part 2)

We can see in the below screenshots that the front_end service elects the leader of the order replicas. It first tries to elect the replicas with highest id i.e 3. Since the order replica 3 was not active, it then tried electing the next replica with id =2. Since it successfully made a connection, the leader election for replica=2 was completed.

//Add logs where the leader is elected

Next, this leader information was sent to all order replicas.

We can observe the same from the order replica 1 logs. Although the order number=1 was placed with replica id=2, this order information was successfully synced with order replica 1.

### Test 3: Testing if fault tolerance is working (Part 3)

For testing Fault tolerance, there are mainly the following scenarios be considered

- When a replica (either leader or non-leader) crashes and restarts, it should sync the orders that it missed
- When the leader crashes, the frontend should elect a new leader to query
- As long as there is atleast one replica alive, the system should be failure-transparent to the client

To test above scenarios, we will start 3 order service replicas. We can see that after 3 replicas are started, Replica 3 is chosen as the leader. The orders are processed by the leader and sent to the replicas so that they can update their logs.

// add ss where leader election is shown

#### Scenario 1:

Here we will kill the leader while clients are still making orders, and check if the orders are synced on restart.

We then kill the leader replica 3, run client.py to simulate more orders and restart replica 3. The following is then observed:

- After The leader crashes, the frontend elects the next highest port, Replica 2, as the leader.

// add ss where a new leader is elected

- Leader 2 subsequently handles the orders, replicating the info to only Replica 1 (3 is down)

// add ss where client continues ordering

We can see that the failure is transparent to the client and it can continue ordering.

- When Replica 3 is restarted, it checks that it is missing an order from it's catalog and asks the leader, `Replica 2` for the missing orders

// add ss of syncing

- when all replicas are shut down, all the three have the same log files. This process is repeated, and yet the log files are observed to be in sync.

// add ss of the log files

### Test 4: Testing if the order details fetched are correct

Run clients concurrently

// add ss

Get order details using curl command:

```command```

// add ss

### Test 5: Deployment on AWS


