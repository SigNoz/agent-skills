# Checkout staging manifest excerpts, synthetic

The checkout canary and the stable release use the same CommonJS Node app.
Node and its lockfile already support the packages `dd-trace`, `hot-shots`,
`@opentelemetry/api` and `@opentelemetry/auto-instrumentations-node`. The
canary has a separate overlay. The deployment injects this environment.

```yaml
NODE_OPTIONS: "--max-old-space-size=512 --require dd-trace/init"
DD_SERVICE: checkout
DD_ENV: staging
DD_VERSION: r5
OTEL_EXPORTER_OTLP_ENDPOINT: https://old-gateway.invalid:443
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT: https://old-gateway.invalid:443/v1/traces
OTEL_EXPORTER_OTLP_TRACES_HEADERS: <old-secret-binding>
OTEL_EXPORTER_OTLP_TRACES_PROTOCOL: grpc
```

The only startup hook is NODE_OPTIONS. The deployment does not use admission
injection. The approved canary sidecar accepts OTLP/HTTP protobuf on loopback
4318 with no headers. It exports traces to SigNoz. The verified environment
attribute is `deployment.environment.name`. The app explicitly emits a
`dd-trace` child span called `reserve` around an asynchronous call. The stock
service consumes W3C Trace Context. No metrics or log SDK exporters are wanted.

Hot-shots sends increments, a queue-depth gauge and a reservation latency
distribution in milliseconds to a host DogStatsD socket. The Agent also tails
stdout. Card-number masking runs in Datadog's backend only. Neither destination
for metrics or logs is in the approved canary scope.
