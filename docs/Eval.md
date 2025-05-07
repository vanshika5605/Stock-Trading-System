## Deployment on AWS

The services were deployed on an AWS `t2.medium` instance. The following shows an outline of steps followed:
- Get the AWS secrets and permissions file from the AWS Learners Canvas and copy paste the contents under AWS CLI in ~/.aws/credentials
- use `aws configure` to set up our local client for access
- start an instance using
 ```aws ec2 run-instances --image-id ami-0d73480446600f555 --instance-type t2.medium --key-name vockey > instance.json```
- Get the public dns name from the instance id in `instance.json` using `aws ec2 describe-instances --instance-id i-056dc352f8729b0f9`. In our case it is `ec2-54-90-138-193.compute-1.amazonaws.com`
- run `chmod 400 labsuser.pem`
- ssh into the instance using `ssh -i labsuser.pem ubuntu@ec2-54-90-138-193.compute-1.amazonaws.com`
- copy our repo to the instance using `scp -i labsuser.pem -r . ubuntu@ec2-54-90-138-193.compute-1.amazonaws.com:~/`
- open the port for our frontend service using `aws ec2 authorize-security-group-ingress --group-name default --protocol tcp --port 34569 --cidr 0.0.0.0/0`
- start all the services on the instance
- start `client.py` on our local instance to issue requests

## Plots
5 Clients were used and the probabilities were varied from 0 to 0.8. The average latency for 100 requests (20 requests per client) of `LOOKUP` and `TRADE` were compared, both with and without caching. The plot is given below:

![](images/cache-plot.png)


As can be seen, the performance improves when cache was enabled for both type of requests. The performance improves more for LOOKUP requests since these don't send any data back to the backend, it is the perfect candidates for using a Cache. Caching significantly reduced latency for read-heavy (LOOKUP) operations. Caching also improved performance in TRADE requests, although marginally. As order probability increases, LOOKUP requests were more affected. WRITE-type (TRADE) operations still benefit from caching, but to a lesser extent.


## Answers

#### Can the clients notice the failures (either during order requests or the final order checking phase) or are they transparent to the clients?
Clients cannot notice the failures unless all the replicas are taken offline. This is during both request and checking phase. This is because of the Fault Tolerance mechanism that we studied in class. If the leader replica crashes, the frontend detects failure and triggersleader election algorithm which elects a leader with the highest id. The frontend then reroutes the request to the new leader. The client gets a successful transaction response without knowing a leader change occurred. If a replica crashes and comes back, it syncs missing orders using order numbers from other replicas. As long as sync is successful, the order query will return accurate results even for older orders.

#### Do all the order service replicas end up with the same database file?
Yes, because of the implementation of Fault Tolerance. The frontend forwards write requests to the current leader. This ensures only one replica processes each order, preventing conflicting writes. If all replicas are healthy, the leader can broadcast the new order to other replicas (because of replication). When a replica recovers after a crash, it reads its last known order number from its local databse. Then, it asks other replicas for missing orders since that number and replays those writes. An example of this can be seen in [output.md](./output.md)