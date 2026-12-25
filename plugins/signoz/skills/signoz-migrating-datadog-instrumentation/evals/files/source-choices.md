# Checkout staging migration inventory

The existing staging Collector exports only to Datadog. Checkout has a
dedicated canary route with an approved SigNoz destination alias. No
changes or runtime tests are approved in this review.

- A Python process has a working OTel MeterProvider, periodic OTLP reader
  and resource identity. It still calls
  `statsd.increment("checkout.orders", tags=["status:success"])` exactly
  once on success with no sampling. The Agent enriches host and team.
  The dashboard uses the success interval total.
- A Datadog OpenMetrics check prefixes queue_depth with shop. The checkout
  target already has an OTel Prometheus job in a dedicated metrics pipeline
  that sends to Datadog. It scrapes this single target at /internal/metrics
  every 30s over mTLS. Its relabel rule removes tenant and keeps queue.
  Another team's ServiceMonitor may select the same target. The pager needs
  queue depth by queue.
- The same service logs structured events to stdout. The Agent tails stdout.
  Someone proposed keeping a second OTel handler and exporting both paths
  to SigNoz.
- A Redis instance has a connections gauge and a Datadog service check that
  pages on loss of access. The unlocked candidate binary advertises a redis
  receiver. No evidence exists for check equivalence.
- A separate Python ZIP Lambda sends asynchronous receipts. Its handler is
  a Datadog shim. The original handler is `receipt.main` in DD_LAMBDA_HANDLER.
  It has the Datadog extension for logs, an existing AWS_LAMBDA_EXEC_WRAPPER,
  and a live alias routing 100% to version 41. Layer compatibility is unknown.
  A developer proposed adding the OTel layer to version 41.
- The owner can provide a verified contrib 0.166.0 binary in an isolated
  test environment later. They want to exercise a temporary Datadog receiver
  with fake input before considering an Agent bridge.
