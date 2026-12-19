# Map the workload identity once per route

## 1. Resolve the effective values

Follow startup code, SDK overrides, injected settings, deployment overlays,
resource detectors and Collector transforms. Match the running Datadog
service, environment and version. Distinguish a variable name from the tag
it produces. Check the target SDK supports each setting.

Use [Datadog unified tagging](https://docs.datadoghq.com/opentelemetry/instrument/migrate/)
and [OTel resource attributes](https://opentelemetry.io/docs/specs/semconv/resource/).
Apply an unambiguous mapping in the authorized patch without asking the user
to translate each variable.

| Datadog input | OTel setting or resource attribute | Check |
| --- | --- | --- |
| `DD_SERVICE`, `service` | `OTEL_SERVICE_NAME` sets `service.name` | Preserve the deployed service name. Resolve competing SDK settings. |
| `DD_ENV`, `env` | `deployment.environment.name` | Check the environment mapping and old filters below. |
| `DD_VERSION`, `version` | `service.version` | Keep the deployed version, even if the image tag differs. |
| `host` | `host.name` | Verify host identity and aliases with the host detector or inventory. |
| `kube_namespace`, `pod_name` | `k8s.namespace.name`, `k8s.pod.name` | Verify pod association and metadata enrichment. |
| `DD_TAGS` | Approved stable resource attributes | Preserve scope and spelling. Keep request and metric point dimensions on their events or points. |

Merge resource settings into `OTEL_RESOURCE_ATTRIBUTES` or the existing SDK
resource. Keep unrelated entries and avoid duplicate keys. Review privacy
and cardinality. Never copy arbitrary environment variables, credentials,
endpoints or tracer controls into resource attributes. Leave Agent settings
needed by other signals intact.

## 2. Preserve selection on both destinations

Use [OTel deployment names](https://opentelemetry.io/docs/specs/semconv/resource/deployment-environment/)
when the tier is known. For example, the checkout manifest explicitly ties
`DD_ENV=prod` to the production deployment. For version r5 on the payments
team with an existing shop namespace, use these canary settings.

```text
OTEL_SERVICE_NAME=checkout
OTEL_RESOURCE_ATTRIBUTES=service.namespace=shop,deployment.environment.name=production,service.version=r5,team=payments
```

If Datadog monitors select `env:prod`, keep that spelling on the Datadog
branch with a supported, tested branch-local transform before Datadog stats
and export. Verify the resulting service tags and monitor groups. Check the
[Datadog mapping](https://docs.datadoghq.com/opentelemetry/mapping/semantic_mapping/)
on the installed versions. If branch isolation is unavailable, preserve
the existing value during overlap and record any deferred normalization.
Never rename a shared resource upstream and silently break the control.

For example, add this [transform processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/v0.166.0/processor/transformprocessor)
only to the dedicated checkout canary's Datadog trace pipeline before its
statistics connector. Leave it out of the SigNoz pipeline. Preserve existing
shared processors on both branches. Validate with the deployed build.

```yaml
processors:
  transform/datadog_env:
    trace_statements:
      - >-
        set(resource.attributes["deployment.environment.name"], "prod")
        where resource.attributes["service.namespace"] == "shop"
        and resource.attributes["service.name"] == "checkout"
        and resource.attributes["deployment.environment.name"] == "production"
```

Test this on isolated outputs. Expect `prod` only on the Datadog branch and
`production` on SigNoz. An absent environment must stay absent. This processor
changes a value on already scoped traffic. It cannot isolate a shared receiver.

Keep custom values such as `prod-eu` distinct. A similar spelling or one
search hit cannot establish that two values select the same workloads.
On conflicting sources, hold the affected mapping and list the alternatives
once for all dependent resources.

## 3. Verify what arrived

Record source tag and value, target key, context and value, signal or metric,
route and revision. Mark local mappings provisional until [verification](verification.md)
proves the intended group is present and a neighboring group excluded. Check
legacy `deployment.environment` and StatsD point tags separately. Share the
verified mapping in memory with the coordinator. Recheck after any route,
scope or revision change.
