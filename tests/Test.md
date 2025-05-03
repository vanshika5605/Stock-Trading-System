## Boot the services

Utilise instructions in src/README.md

## Make the test scripts executable

```chmod +x tests/*.sh```

## Execute the tests

### Catalog tests
./tests/test_catalog.sh |& tee tests/output-catalog.log

### Order Service tests
./tests/test_order.sh |& tee tests/output-order.log

### Frontend tests
./tests/test_frontend.sh |& tee tests/output-frontend.log