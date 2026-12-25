# Choose a path per signal

## Contents

- [Verify the destination](#1-verify-the-destination)
- [Send one canary to both destinations](#2-send-one-canary-to-both-destinations)
- [Consider a temporary Agent bridge](#3-consider-a-temporary-agent-bridge-for-a-frozen-application)

## 1. Verify the destination

Reuse a current `signoz_get_org_overview` for the target workspace or fetch
one if available. Compare `data.ingestion.endpoint` and `tls` with the
approved deployment, following any intermediate Collector to its exporter.
If missing or unknown, check the operator's receiver configuration or
[ingestion settings](https://signoz.io/docs/ingestion/cloud-vs-self-hosted/).
Keep a required config reference in an offline patch. Resolve a mismatch
before export. A configured URL alone says nothing about reachability.
Confirm DNS, region, TLS trust, protocol, proxy, network policy and tenant
before connecting. The UI, query API and MCP URLs serve different purposes.
Never send a Datadog key to SigNoz or use a SigNoz API token for ingestion.
Skip `signoz_list_ingestion_keys`, `signoz_get_ingestion_key` and
`signoz_create_ingestion_key`. All three return secrets. Have the owner
provision a missing secret through the deployment's secret store.

- SigNoz Cloud uses TLS. Verify the actual `ingest.<region>.signoz.cloud:443`
  host and bind `signoz-ingestion-key` from a secret only on the SigNoz path.
- Self-hosted targets use the actual receiver or ingress. Common receiver
  ports are 4317 for OTLP/gRPC and 4318 for OTLP/HTTP. Check local auth,
  trusted CAs and the client certificate policy. If the ingress rejects clients
  without a trusted certificate, configure mutual TLS using secret references.
  If the evidence only says mTLS is supported, preserve it and confirm whether
  it is mandatory. Omit Cloud credentials. Never disable certificate verification.
- Trace effective [OTLP settings](https://opentelemetry.io/docs/specs/otel/protocol/exporter/)
  through code, launch flags and environment. Signal-specific endpoints,
  protocols and headers can override shared settings independently. For SDK
  OTLP/HTTP, the base endpoint normally gets `/v1/traces`, `/v1/logs` or
  `/v1/metrics` appended. A signal-specific URL needs the exact path. Do not
  append HTTP paths to gRPC or pass a comma-separated list of destinations.

## 2. Send one canary to both destinations

- For existing OTel, reuse its SDK and Collector. Add only the missing route.
- For an editable app using a Datadog SDK, [swap the canary instrumentor](workloads.md)
  and enable both Collector exports in the same pilot. Use one OTLP endpoint
  in the app. Check the [Datadog ingestion path](https://docs.datadoghq.com/opentelemetry/)
  for each signal. Keep the original replicas on Datadog. Label cohorts
  independently of service, environment and version.
- A separate Datadog-only rollout is optional. Use it to isolate a concrete
  compatibility risk, such as custom span loss, when the control cannot.
  If fan-out cannot preserve coverage or lacks authorization, keep the
  working route and report the affected signal. For a frozen app see step 3.

An exporter list shares the same processed data across all destinations.
For different tags, masking or exclusions, branch after shared processors
and apply [destination-specific changes](identity.md) only on that branch.
Keep the original path and archives unchanged.

Follow traffic to the actual exporter. An Agent listening for OTLP may still
send only to Datadog. Append a separate exporter only if all traffic in the
pipeline is approved and ready to send as is.
A shared pipeline exports every matching tenant. Split at the workload or
use an isolated, tested allowlist before export. Prove other services and
unlabeled events cannot reach the new destination. If unsure, leave it alone.

This example extends a dedicated checkout traces pipeline on contrib v0.166.0.
Use `otlp_grpc` on builds that provide it. Older builds may require the `otlp`
exporter name. Supply a verified Cloud host and port via config and the key
via a secret reference. Keep existing definitions. This example already
uses `attributes/redact`. Leave it out if the source pipeline omits it.

```diff
 exporters:
+  otlp_grpc/signoz:
+    endpoint: ${env:SIGNOZ_OTLP_GRPC_ENDPOINT}
+    headers:
+      signoz-ingestion-key: ${env:SIGNOZ_INGESTION_KEY}
+    tls:
+      insecure: false
 service:
   pipelines:
     traces/checkout:
       receivers: [otlp/checkout]
       processors: [memory_limiter, attributes/redact, batch]
-      exporters: [datadog]
+      exporters: [datadog, otlp_grpc/signoz]
```

Merge into the actual config. Preserve other destinations and all receivers,
processors, connectors and ordering. Inspect rendered lists after Helm or IaC
overrides. Keep the existing [Datadog connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/v0.166.0/connector/datadogconnector)
and its pre-sampling statistics path. Adding a Datadog exporter alone does
not guarantee APM statistics. Attach the new exporter at one intended sampling
point. Repeat for the approved metrics or logs, preserving their processors.

[Collector fan-out](https://opentelemetry.io/docs/collector/architecture/)
can share backpressure. Size timeouts, queues, retries, memory and storage per
destination. For a short finite retry budget, set
`initial_interval <= max_interval <= max_elapsed_time` together. The default
backoff can exceed the budget and fail validation. Validate with the deployed
build. Test a refused connection and a stalled target past queue capacity.
Measure control latency. Compare counts and unique IDs on both paths across
the outage and recovery. Timed-out requests can arrive alongside retries.
Isolate pipelines or processes if needed. To roll back, restore the
original lists and remove only the newly unused configuration.

## 3. Consider a temporary Agent bridge for a frozen application

Use only if installed versions support the exact path. [Datadog dual shipping](https://docs.datadoghq.com/agent/configuration/dual-shipping/)
describes Datadog destinations. It does not establish third-party compatibility.
Verify each independently against the actual Agent and receiver.

| Producer | Inspect | Test before enabling |
| --- | --- | --- |
| Agent APM | `apm_config.additional_endpoints` | HTTP path, compression, payload version, parent and trace IDs |
| Agent series | top-level `additional_endpoints` | Series version, sketches, tags, derived metrics, unsupported checks |
| Agent logs | `logs_config.additional_endpoints` | Transport, framing, compression, processing rules and fields |
| Raw DogStatsD client | UDP or Unix datagram socket | Use the [StatsD path](workloads.md), distinct from Agent HTTP |

The [contrib Datadog receiver at v0.166.0](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/v0.166.0/receiver/datadogreceiver)
is alpha. Inspect the deployed build's handlers for the exact requests, including
new series endpoints. Check actual translated output. An HTTP success alone
can hide drops. Bind a distinct private listener with verified transport, port,
auth and network restrictions. Keep the primary Agent path. Verify which
credential the Agent sends and where. Never forward real Datadog keys to a
bridge or enable metadata proxying via `/intake` implicitly. If credential
isolation, scope or payload support cannot be proven, use a native canary.

Require explicit acceptance for experimental production paths. Record remaining
Agent dependencies, removal owner and the conditions to exit the bridge.
Rediscover names and replay dependent resources when the path changes.
