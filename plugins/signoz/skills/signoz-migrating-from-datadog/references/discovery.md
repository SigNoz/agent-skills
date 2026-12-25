# Find the Datadog side of a migration

## 1. Check the connection and scope

Use the approved [Datadog MCP server](https://docs.datadoghq.com/mcp_server/)
for the correct site and organization. Inspect the [tools](https://docs.datadoghq.com/mcp_server/tools/)
actually available for this identity and client. Use read permissions only.
Use the original export or the owning IaC if the tool omits fields or is
unavailable. Check access in the active session.

If the project already has an approved [Datadog API](https://docs.datadoghq.com/api/latest/)
client, use it within the same scope. Use existing authentication and
site configuration. Avoid secrets in command arguments, prompts, query
strings or debug output.
Do not install or reconfigure connectors during an audit.

## 2. Follow the workload into its resources

Start with verified service, environment, team and host selectors. Include
aliases, dynamic template defaults and monitors grouped by shared hosts or
clusters. Search for dependencies by metric name and query as well as title
and tags. A monitor for all services can still page for this one.

For host, container and cluster dependencies, [find comparable infrastructure](backend-checks.md#1-find-comparable-infrastructure)
even if today's host list is empty. Retain the full expected inventory.
An active subset can support a pilot while the rest stays unverified.

| Evidence | Example read tools when available | What to verify |
| --- | --- | --- |
| Hosts and service operations | `search_datadog_hosts`, `aggregate_spans` | Host aliases, deployments, resource name, operation, sampling |
| Dashboard definitions | `search_datadog_dashboards`, `get_datadog_dashboard` | Each widget, formula input, template and time override |
| Monitor dependencies | `search_datadog_monitors`, `search_datadog_monitor_groups`, `search_datadog_slos` | Full options, groups, downtime, notification rules, downstream SLOs |
| Time series | `search_datadog_metrics`, `get_datadog_metric_context`, `get_datadog_metric` | Origin, unit, type, interval, rollup, available tags |
| Logs | `list_datadog_log_indexes`, `list_datadog_log_pipelines`, `analyze_datadog_logs` | Filter order, remapping, parsing, sampling, exclusions, backend masking |

For an approved API client, use the current definitions of these read operations
where needed. Never assume a search result contains the complete source.

- `GET /api/v1/dashboard` lists custom and cloned dashboards. Check presets
  separately with the owner. Use `GET /api/v1/dashboard/{id}` for the definition.
- `GET /api/v1/monitor` and `GET /api/v1/monitor/{id}` provide monitors and
  individual definitions. Check `GET /api/v2/monitor/notification_rule` for
  additional routing and verify active downtime and recipients with the owner.
- `GET /api/v2/logs/config/metrics` and `GET /api/v2/apm/config/metrics` help
  trace derived metrics to filters, aggregation and groups.
- For read-only comparisons, the query operations are `POST /api/v2/query/timeseries`,
  `POST /api/v2/logs/analytics/aggregate` and `POST /api/v2/spans/analytics/aggregate`.
  Check time units, retention tier and sampling for each operation. A span
  analytics aggregate may represent a different population from an APM metric.

Follow returned paging metadata for the selected operation. Preserve filters,
order and window across pages. On a cap, narrow by group or time without
double counting. Honor rate limits. Keep an explicit unknown row for access
denials, hidden fields, excluded indexes, missing pages and unexamined presets.

## 3. Build the work list

Use `signoz_list_services` for traced entries. Check metrics and logs
independently in the same window. A service without entry spans can still
have request metrics, logs or infrastructure dependencies.

Use a short in-memory table. Record the baseline query and units once per
dependency. Keep the source, target, environment and route fixed.

| Requirement | Producer and transformation | Owner and next check |
| --- | --- | --- |
| Checkout errors by region, panel and rule | APM trace metric before retention sampling | Service team verifies counts against entry requests by region |
| Failure search in one index | Agent tail, backend masking and index exclusion | Logging team ports masking upstream and proves equivalent scope |
| Queue depth by host | DogStatsD gauge with Agent host enrichment | Platform team verifies host identity and the last value per interval |

Mark each row required, optional or retained with the owner. Count shared
dependencies once and link all consumers. Preserve the original list and
give each item a decision, evidence reference, remaining risk and next owner.
Keep conversion effort separate from readiness to hand over.

| Decision | Minimum evidence and next step |
| --- | --- |
| Move | A required outcome and supported path. Start with one representative dependency and its downstream resources. |
| Repair first | Cite a specific fault such as a broken handle, missing group or stale query. Agree the intended behavior with its owner before copying it. |
| Reuse | Match provenance and current definition via [target discovery](resources.md). Verify the saved query, groups and any delivery requirements before counting it as covered. |
| Review for retirement | Cite usage or duplicate evidence, the time range, affected consumers and the replacement if any. Keep coverage until the owner decides. |
| Retain or redesign | Name the gap and an alternative, such as retaining a synthetic check while testing a replacement probe. |
| Unknown | Name the missing source, permission or target check. With source-only access, target coverage stays unknown. |

Join history by site, org and source ID for the relevant revision and groups.
Use authorized transition counts, incident links, dashboard usage
or owner evidence. Check retention, downtime, seasonality and sparse traffic.
A quiet disaster-recovery rule may still be critical. Absence of history
cannot justify retiring it. Never delete or mute from this list.

Reconcile the inventory totals by kind, including unsupported and unknown
items. Keep an explicit gap for an incomplete listing even if every visible
item has a decision. Choose one representative pilot with a tested rollback
before expanding to items that share its collection path.
