# Shipping team's sanitized release manifest

Datadog US org U to SigNoz self-hosted instance East. Orders prod is frozen
for the next month. A single Kubernetes DaemonSet on the nodes sends orders
and billing traces, logs and metrics to Datadog. Billing data must stay in
Datadog. Another app on the nodes emits DogStatsD over a Unix datagram socket
owned by the Agent. Orders emits a quantity counter and a distribution over
UDP to the same Agent. Checks enrich metrics with host and region. The
Datadog backend masks private values after ingestion. Log files use multiline
records and rotation. An installed k8s-infra chart already tails some pods.

The team proposes changing the Agent's global `additional_endpoints` to a
Collector listening on 8126 and sending it the production API key. Its
build manifest shows contrib 0.166.0 with `datadog` and `statsd` receivers.
The selected Agent reports a v3 series path. No test confirms that this
payload is supported. The self-hosted OTLP/gRPC ingress rejects connections
without a trusted client certificate.
No experiment or new data flow has been approved.
