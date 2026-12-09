# Datadog monitor JSON

## Contents

- [`type`](#type)
- [Query alert grammar](#query-alert-grammar)
- [`options`](#options)
- [`message`](#message)

Where everything lives in a monitor, as returned by `GET /api/v1/monitor/<id>`
or the UI's *Export monitor* (JSON). A list export is an array of these.

```json
{
  "id": 12345678,
  "name": "Queue depth high on {{service.name}}",
  "type": "query alert",
  "query": "avg(last_5m):avg:shop.queue.depth{env:prod} by {service} > 30",
  "message": "{{#is_alert}}Queue {{value}} on {{service.name}}{{/is_alert}} @slack-oncall",
  "tags": ["team:shop", "env:prod"],
  "priority": 2,
  "options": {
    "thresholds": {"critical": 30, "warning": 20, "critical_recovery": 28},
    "notify_no_data": true, "no_data_timeframe": 10,
    "renotify_interval": 60, "renotify_statuses": ["alert", "no data"],
    "new_group_delay": 120, "evaluation_delay": 60,
    "require_full_window": false, "include_tags": true,
    "silenced": {}
  },
  "multi": true
}
```

## `type`

| `type` | Query grammar | Signal |
|---|---|---|
| `metric alert`, `query alert` | `<aggr>(<window>):<metric query> <op> <n>` | metrics (also APM trace metrics `trace.*`) |
| `query alert` with `change(` / `pct_change(` | `change(<aggr>(<window>),<shift>):<metric query> <op> <n>`, with the shift written `last_1h` or `1h_ago` | metrics |
| `query alert` with `anomalies(` / `forecast(` / `outliers(` | the function wraps the metric query | metrics |
| `log alert` | `logs("<search>").index("<idx>").rollup("<m>"[, "@attr"]).by("<facet>",...).last("<w>") <op> <n>` | logs |
| `trace-analytics alert` | `trace-analytics("<span search>").index(...).rollup(...).by(...).last("<w>") <op> <n>` | traces (spans) |
| `log alert` or `trace-analytics alert` written as a formula | `formula("<a> / <b> * 100").last("<w>") <op> <n>`. Each named query, with its search, indexes, compute and group-by, is in `options.variables` | logs or traces |
| `error-tracking alert` | `error-tracking("<search>").source(...).new()?.rollup("count").by("issue.id").last("<w>") <op> <n>` | exceptions |
| `llm-observability alert` | `llm-observability("<search>").rollup(...).by(...).last(...)` | LLM / AI traces |
| `service check` | `"<check>".over("<tags>").by("<tag>").last(<n>).count_by_status()` | agent checks |
| `event alert`, `event-v2 alert` | `events("<search>").rollup("count").last("<w>") <op> <n>` | events |
| `process alert` | `processes("<search>").over(...).last("<w>") <op> <n>` | processes |
| `composite` | monitor ids joined by `&&`, `\|\|`, `!` | other monitors |
| `slo alert` | `burn_rate("<slo id>").over("<w>") <op> <n>` or `error_budget(...)` | SLOs |
| `rum alert`, `synthetics alert`, `ci-pipelines alert`, `audit alert`, `cost alert`, `database-monitoring alert`, `network-performance alert` | various | not in SigNoz |

## Query alert grammar

`<aggr>(<window>):<metric query> <op> <threshold>`

- `<aggr>`: the **time aggregator** over the window, one of `avg`, `sum`,
  `min`, `max`, `last`, `percentile(p95)` (rare). It reduces each series
  to one number per evaluation.
- `<window>`: `last_1m`, `last_5m`, `last_15m`, `last_1h`, `last_4h`,
  `last_1d`, `last_1w`... Also `current_1d` style cumulative windows when
  `scheduling_options.evaluation_window` is set.
- `<metric query>`: a normal Datadog metric query, including space
  aggregation, filters, `by {...}`, `.as_count()`, `.rollup()`, and
  arithmetic between queries (`a / b * 100`). Translate it with
  `signoz-translating-datadog-queries`.
- `by {...}` makes the monitor a **multi alert**: one alert per group.
  Without it the monitor is a **simple alert** over the whole query.
- `<op>`: `>`, `>=`, `<`, `<=`, `==`, `!=`. The threshold in the query equals
  `options.thresholds.critical`.

## `options`

| Field | Meaning |
|---|---|
| `thresholds.critical` / `warning` | alert and warn levels (same comparison as the query) |
| `thresholds.critical_recovery` / `warning_recovery` | the value a series must cross back over to recover |
| `thresholds.ok` | service checks only |
| `threshold_windows` | anomaly monitors: `trigger_window`, `recovery_window` |
| `notify_no_data`, `no_data_timeframe` (minutes) | alert when a group sends nothing for that long |
| `on_missing_data` | newer form: `default`, `show_no_data`, `show_and_notify_no_data`, `resolve` |
| `require_full_window` | wait for a full window of data before evaluating |
| `evaluation_delay` (seconds) | evaluate the window that ended this many seconds ago |
| `new_group_delay`, `new_host_delay` (seconds) | ignore a new group for this long |
| `renotify_interval` (minutes), `renotify_statuses`, `renotify_occurrences` | re-send while the alert stays active |
| `escalation_message` | text added to re-notifications |
| `timeout_h` | auto-resolve after this many hours |
| `notify_by` | group notifications by these tags (multi alerts) |
| `include_tags` | add the group's tags to the notification title |
| `notify_audit` | notify when the monitor is edited |
| `silenced` | `{}` or `{"<scope>": <end ts or null>}`: muted scopes |
| `scheduling_options` | custom schedules and cumulative windows |
| `groupby_simple_monitor` | simple alert that still lists groups in the message |

Top level: `priority` (1–5, null), `tags`, `restricted_roles`,
`multi` (true when the query groups).

## `message`

Free text with Datadog template syntax:

| Syntax | Meaning |
|---|---|
| `{{value}}`, `{{threshold}}`, `{{warn_threshold}}` | the triggering value and thresholds |
| `{{<tag key>.name}}` | the **value** of that group tag: `{{host.name}}` is the host, `{{service.name}}` is the value of the `service` tag. The `.name` suffix is not part of the key |
| `{{<tag key>}}` | same, older form |
| `{{last_triggered_at}}`, `{{first_triggered_at}}` | timestamps |
| `{{#is_alert}}…{{/is_alert}}`, `{{^is_alert}}`, `{{#is_warning}}`, `{{#is_recovery}}`, `{{#is_alert_recovery}}`, `{{#is_warning_recovery}}`, `{{#is_no_data_recovery}}`, `{{#is_no_data}}`, `{{#is_renotify}}` | state-conditional blocks |
| `{{#is_match "<tag>" "<value>"}}…{{/is_match}}` | block shown only for one tag value |
| `@slack-<channel>`, `@pagerduty-<service>`, `@opsgenie-<team>`, `@teams-<channel>`, `@webhook-<name>`, `@<email>` | notification handles; each one routes the notification |
