# Tests

All the tests below were performed using a Cache size of 10, order probability (p) of 0.5 and number of queries per client as 3, unless otherwise mentioned.

First we start the frontend service, catalog service and 2 order replicas with ids -1 and 2.

![alt text](images/image-1.png)

### Test 1: Testing if the caching is working(Part 1)

Launch client multiple times to see if caching is working

![alt text](images/image-4.png)

Upon receiving a request from the client, the front_end first checks if the stock details are mentioned in the cache. If not, then it proceeds with making a GET request to the catalog service to fetch stock details.

We can observe how caching is implemented in the below logs from frontend:

![alt text](images/image-5.png)

We can see when the client requested information about "BoarCo" and "MenhirCo" in the first 2 queries, the stock info was not present in cache, hence the front_end made a GET request to the catalog service to fetch those details.

However we see that when in query 3, the client requests info for "MenhirCo" again, it is unable to find it in cache. This is because whenever an order is placed, the cache is invalidated. A request is sent to the front_end service to remove that stock information from cache. This shows successful Cache Invalidation.

Now when in the second section of queries, in query 1 "BoarCo" is requested, it is again fetched from catalog service. But now in query 2, when the client again requested the "BoarCo" info, this time the details were present in the cache and hence no backend request was made this time.

![alt text](images/image-6.png)

### Test 2: Testing if the replication is working (Part 2)

We can see in the below screenshots that the front_end service elects the leader of the order replicas. It first tries to elect the replicas with highest id i.e 3. Since the order replica 3 was not active, it then tried electing the next replica with id =2. Since it successfully made a connection, the leader election for replica=2 was completed.

![alt text](images/image-8.png)

Next, this leader information was sent to all order replicas. We can observe the same from the order replica logs.

![alt text](images/image-9.png)

Now when I run the below client requests:

![alt text](images/image-11.png)

Although the order number=34 was placed with replica id=2, this order information was successfully synced with order replica 1. It can be observed in below logs:

Replica 2 logs:

![alt text](images/image-12.png)

Replica 1 logs:

![alt text](images/image-13.png)

### Test 3: Testing if fault tolerance is working (Part 3)

For testing Fault tolerance, there are mainly the following scenarios be considered

- When a replica (either leader or non-leader) crashes and restarts, it should sync the orders that it missed
- When the leader crashes, the frontend should elect a new leader to query
- As long as there is atleast one replica alive, the system should be failure-transparent to the client

To test above scenarios, we will start 3 order service replicas. We can see that after 3 replicas are started, Replica 3 is chosen as the leader. The orders are processed by the leader and sent to the replicas so that they can update their logs.

![alt text](images/image-14.png)

#### Scenario 1:

Here we will kill the leader while clients are still making orders, and check if the orders are synced on restart.

We place below client requests:

![alt text](images/image-16.png)

The first set of requests are placed while replica 3 is alive and second set is made after replica 3 is killed.

We then kill the leader replica 3, run client.py to simulate more orders and restart replica 3. The following is then observed:

- After The leader crashes, the frontend elects the next highest port, Replica 2, as the leader. It can be observed in the below logs:

![alt text](images/image-17.png)

- Leader 2 subsequently handles the orders, replicating the info to only Replica 1 (3 is down)

Client succesfully places order with transaction id - 38 even after replica 3 is down.

![alt text](images/image-18.png)

And Replica 2 syncs with Replica 1:

![alt text](images/image-19.png)

We can see that the failure is transparent to the client and it can continue ordering.

- When Replica 3 is restarted, it checks that it is missing orders (37 and 38) from it's catalog and asks the leader, `Replica 2` for the missing orders

![alt text](images/image-20.png)

- when all replicas are shut down, all the three have the same log files. This process is repeated, and yet the log files are observed to be in sync.

![alt text](images/image-21.png)

### Test 4: Testing if the order details fetched are correct

Run clients:

![alt text](images/image-22.png)

We can see that in the above requests, after placing orders - 39, 40 and 41. When the client tries to match the info as per the implementation provided, it successfully matches the information. Hence this shows the order details api is working correctly.

### Test 5: Deployment on AWS

Client is sending out one request:

![alt text](images/aws-client.png)

Frontend, Order and catalog service outputs:

![alt text](images/aws-frontend.png)
![alt text](images/aws-order-1.png)
![alt text](images/aws-order-2.png)
![alt text](images/aws-order-3.png)
![alt text](images/aws-catalog.png)