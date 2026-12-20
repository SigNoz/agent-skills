# Replace a Datadog producer without losing its consumers

Start from the [workload](workloads.md) and [identity](identity.md) inventory.
Follow the active transport. A present SDK, Helm value or environment variable
may have been overridden at startup.

## DogStatsD increments

For an unsampled, non-negative Python increment, keep the event boundary and
approved dimensions. This example assumes a configured OTel MeterProvider,
a periodic reader and a scoped export path in the canary. Create the instrument
once per process after SDK setup, outside the request handler.

```python
from opentelemetry import metrics

orders = metrics.get_meter("checkout").create_counter("checkout.orders", unit="{order}")
```

```diff
-    statsd.increment("checkout.orders", tags=["status:success"])
+    orders.add(1, {"status": "success"})
```

Replace the call only in the canary. Sending both increments to the same
backend double counts. Retain the control's client. Verify namespace prefixes,
client sampling, host and global tags, status as a point attribute and
[OTel identity](identity.md) as resource attributes on each branch. Ensure
the reader exports before shutdown. Without a configured provider the API
can silently record nothing.

For a synthetic check record three successes and one failure on their actual
paths. Expect a success total of three at each destination. Compare interval
increases with the Datadog count over aligned flush boundaries. Repeat across
a restart. A cumulative total and a per-second rate need different reductions.
For an unchanged client keep the [raw StatsD path](workloads.md#2-dogstatsd-and-application-metrics).

## Prometheus and OpenMetrics

1. Trace `openmetrics_endpoint`, `prometheus_url`, scrape annotations,
   ServiceMonitors and collector jobs to their targets. Reuse an existing
   [Prometheus scrape](https://signoz.io/docs/userguide/prometheus-metrics/)
   that already sees the approved workload. Keep the application's exporter.
   Check for a second job or replica that would send the same series to SigNoz.
2. If only Datadog scrapes it, translate the effective check to a dedicated
   `prometheus` receiver job and attach it to a scoped metrics pipeline.
   Preserve discovery, scheme, path, authentication references, TLS, interval,
   timeouts, allowlists and relabeling. Restrict the job to the pilot. Check
   scrape load before running in parallel. Assign one scrape owner per target
   per destination or use the deployment's sharding mechanism.
3. Inspect returned names after namespace and suffix changes. Compare tags
   before and after relabeling, counter resets, bucket boundaries, units
   and series count per instance. Validate an included metric and an excluded
   neighbor. Remove only the new job or branch on rollback.

## Hosts and integration checks

Use the [SigNoz metrics migration guide](https://signoz.io/docs/migration/migrate-from-datadog/metrics/)
and the actual Collector component list. Translate each instance and its
dependent checks separately.

| Datadog source | Candidate and required checks |
| --- | --- |
| Host CPU, disk or memory | Run `hostmetrics` once per selected host with the required scrapers. Verify host filesystem access, mount exclusions, host identity and core count. Compare a CPU time delta per second with utilization only after accounting for state, cores and percentage scale. |
| MySQL, PostgreSQL, Redis or MongoDB | Check `mysql`, `postgresql`, `redis` or `mongodb` support. Preserve instance and database scope, least-privilege monitoring grants, TLS, collection interval and connection limits. Test one known metric and its dimensions on one instance. |
| Custom query, service check or database monitoring | Inventory check status, query text sensitivity, plans and alert semantics separately. A replacement connection gauge cannot prove a health check or query analytics. Retain each uncovered check. |

Use a single poller for shared cluster checks. Restore the original collection
path on failure and remove only the pilot poller with its owner's approval.

## Application logs

Choose the existing structured logger's OTel bridge or its collected stdout
for each destination. Confirm whether a bridge replaces or adds a handler.
Preserve log levels, resource fields and the active span context across async
work. Send one allowed synthetic event with a unique ID. Verify one copy per
destination and the correct parent trace. Check an untraced event for stale
IDs. Preserve [existing log rules](workloads.md#3-logs-hosts-and-infrastructure)
on both paths.

## AWS Lambda

Inventory the published version and alias weights, handler, function package
type, Datadog layer and extension, `DD_LAMBDA_HANDLER`, `AWS_LAMBDA_EXEC_WRAPPER`,
other preload hooks, active X-Ray tracing and log subscriptions. Compare the
rendered changes with the deployed version. Verify runtime, region, architecture,
layer compatibility, execution role, egress and secret references.

For a [ZIP function](https://signoz.io/docs/aws-monitoring/lambda/lambda-traces/)
restore the original application handler as the entry point for the new
wrapper. Publish a new version. For a [container image](https://signoz.io/docs/aws-monitoring/lambda/lambda-traces-container-image/)
inspect the entry point and installed packages in the image. Never stack two
automatic instrumentors. Keep extension-provided logs or metrics covered.
With authority shift only the canary alias weight. Verify cold and warm starts,
one invocation trace, propagation, flush before freeze, error rates and cost.
Roll back to the recorded alias weights and verify the old version still works.
