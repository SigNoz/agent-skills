# Change the workload that owns the signal

## 1. Traces and application code

When a Collector change cannot cover the service, move one canary replica or
revision to OTel. Keep the original binary, deployment and a Datadog control
replica. Use one automatic instrumentor per process. Check injected libraries
and startup flags as well as dependencies. Disable the old hook only in the
canary as part of the tested swap. Check workers, jobs and subprocesses too.

For a CommonJS service with a compatible Node release and verified package
versions, add `@opentelemetry/api` and `@opentelemetry/auto-instrumentations-node`
using its package manager and lockfile. In the canary only, change the preload
before the first application import. Preserve unrelated flags.

```diff
-node --require dd-trace/init server.js
+node --require @opentelemetry/auto-instrumentations-node/register server.js
```

Check `NODE_OPTIONS` and manual `init()` calls for a second tracer. ESM loaders
need their runtime's instructions. Set `OTEL_SERVICE_NAME`, service version and
the environment resource attribute used by this deployment. Route traces to
the approved Collector with the exact protocol. For an OTLP/HTTP traces
endpoint include `/v1/traces` in `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`.
Check inherited headers. For a traces-only Node SDK set
`OTEL_METRICS_EXPORTER=none` and `OTEL_LOGS_EXPORTER=none` where supported.
Verify the effective readers and processors. Keep existing exporters for
signals the workload already sends through OTel.
A preload does not port custom spans.

- Python. Check compatible instrumentations and OTLP exporter packages in
  the locked environment. Replace the canary's `ddtrace-run` wrapper with
  `opentelemetry-instrument` before the existing entry point. Port explicit
  patching, decorators and framework hooks. Verify worker initialization.
- JVM. Swap the canary's `-javaagent` path for the verified OTel Java agent.
  Check `JAVA_TOOL_OPTIONS`, container injection and startup order. For .NET
  review profiler variables and startup hooks before choosing auto or SDK.
- Ruby and PHP. Check Bundler auto-require, framework initializers, PHP
  extensions and worker pools. Replace the actual boot hook in the canary.
  Verify request boundaries, context reset and flush on long-lived workers.
- Go and manual spans. Replace Datadog setup with a tracer provider, resource,
  exporter and shutdown flush. Propagate the returned context through calls.
  End each span once. Preserve names, kinds, safe attributes, links, error
  status and exception events. Port metrics, log injection and shutdown too.

Match `DD_SERVICE`, `DD_ENV`, `DD_VERSION` and required unified tags to observed
resource keys. Verify sampling, baggage allowlists and inject/extract formats
on both sides of a mixed hop, including async queues. Use compatible W3C Trace
Context where supported. Do not assume either SDK understands the other's
propagator. Check 64/128-bit IDs, parentage and sampling decisions on a real
permitted request. Do not copy decimal Datadog correlation fields as OTel IDs.

## 2. DogStatsD and application metrics

Trace each call through its client, sample rate, flush interval, tag enrichment
and Agent aggregation. Check [OTel instrument semantics](https://opentelemetry.io/docs/specs/otel/metrics/api/).

| Source behavior | Candidate | Verify |
| --- | --- | --- |
| Non-negative increments | Counter | Delta or cumulative, resets, rates and interval totals |
| Signed increments or decrements | UpDownCounter | Net change and group sums |
| Current reading | Gauge or observable gauge | Absolute value, staleness and delta-style gauge calls |
| Timing, histogram or distribution | Histogram with explicit unit | Buckets, ms to s scaling, population and quantile error |
| Unique set, event or service check | Separate design | Retain source until semantics and dependent monitors are covered |

For an unchanged client, the [StatsD receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/v0.166.0/receiver/statsdreceiver)
can aggregate raw datagrams. Check build support for UDP or `unixgram`,
socket mounts and permissions, tags, sampling and distribution mappings.
Use distinct bindings when both transports are needed. Keep each stream on
one aggregator. Never bind the Agent's live socket. Test loss and grouping.
A histogram conversion cannot promise DDSketch equivalence. Client
redirection can stop Datadog traffic. Keep a separate control or a proven
dual path. Retain the Agent while any clients, checks or tag enrichment
depend on it.

## 3. Logs, hosts and infrastructure

- Trace each source through stdout, files, SDKs, forwarders and indexes.
  Choose one path per destination. Port exclusions, multiline and timestamp
  parsing, severity, trace correlation and retention requirements. Preserve
  client-side masking. Identify where each rule first takes effect.
  If a rule runs only inside Datadog, reproduce it
  on the new path and test matching events and parser failures. Otherwise
  keep the original fields and values.
- For `filelog` check include and exclude paths, permissions, rotation, start
  position, persistent checkpoints and restart behavior. Use separate state.
  Prevent collector self-ingestion and replay of old files.
- For Kubernetes inspect Agent DaemonSets, cluster checks, admission mutations,
  sidecars, host ports, socket mounts and RBAC. Check chart presets for automatic
  log tails. Scope collection to the canary and test exclusion of neighbors.
  Run cluster-wide scrapes once. Match namespace, pod UID, node and owner.
- For VMs check host mounts, host identity and enabled scrapers. For cloud or
  vendor integrations identify the original poller, account, region, permissions,
  rate limits, costs and dimensions. Confirm a supported replacement and its
  data. An SDK cannot replace all host or managed integration checks.
- For serverless functions inspect wrappers, layers, extensions and managed
  log subscriptions. Use a separate revision or alias. Test cold and warm
  invocations, flush before suspension, duplicate forwarding and billing
  impact. Keep the old revision available for rollback.
