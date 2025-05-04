## Deployment on AWS

The services were deployed on an AWS `t2.medium` instance. The following shows an outline of steps followed:
- Get the AWS secrets and permissions file from the AWS Learners Canvas and copy paste the contents under AWS CLI in ~/.aws/credentials
- use `aws configure` to set up our local client for access
- start an instance using
 ```aws ec2 run-instances --image-id ami-0d73480446600f555 --instance-type t2.medium --key-name vockey > instance.json```
- Get the public dns name from the instance id in `instance.json` using `aws ec2 describe-instances --instance-id i-056dc352f8729b0f9`. In our case it is `ec2-54-90-138-193.compute-1.amazonaws.com`
- run `chmod 400 labuser.pem`
- ssh into the instance using `ssh -i labsuser.pem ubuntu@ec2-54-90-138-193.compute-1.amazonaws.com`
- copy our repo to the instance using `scp -i labsuser.pem -r . ubuntu@ec2-54-90-138-193.compute-1.amazonaws.com`
- open the port for our frontend service using `aws ec2 authorize-security-group-ingress --group-name default --protocol tcp --port 34569 --cidr 0.0.0.0/0`
- start all the services on the instance
- start `client.py` on our local instance to issue requests

## Plots
5 Clients were used and the porbabilities were varied from 0 to 0.8. The average latenyc for 100 requests of `query` and `buy` were compared, both with and without caching. The plot is given below:

![](images/without-cache-plot.png)

![](images/with-cache-plot.png)

As can be seen, the performance improves when cache was enabled for both type of requests. The performance improves more for LOOKUP requests since these don't send any data back to the backend, it is the perfect candidates for using a Cache. Caching also improved performance in TRADE requests, although marginally. As order probability increases, LOOKUP requests were more affected.


## Answers

#### Can the clients notice the failures (either during order requests or the final order checking phase) or are they transparent to the clients?
Clients cannot notice the failures unless all the replicas are taken offline. This is during both request and checking phase. This is because of the Fault Tolerance mechanism that we studied in class.

#### Do all the order service replicas end up with the same database file?
Yes, because of the implementation of Fault Tolerance. An example of this can be seen in [output.md](./output.md)