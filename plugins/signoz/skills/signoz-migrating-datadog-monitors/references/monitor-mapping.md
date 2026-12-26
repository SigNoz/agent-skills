# Datadog monitor → SigNoz alert rule

## Contents

- [1. Alert and rule types](#1-type--alerttype-and-ruletype)
- [2. Window and time aggregator](#2-window-and-time-aggregator--evaluation-and-matchtype)
- [3. Thresholds](#3-thresholds)
- [4. Query adjustments](#4-the-query)
- [5. Change](#5-change-and-pct_change)
- [6. Anomalies](#6-anomalies)
- [7. No data, delays, and re-notification](#7-no-data-delays-and-re-notification)
- [8. Message and annotations](#8-message--annotations)
- [9. Notification handles](#9-notification-handles--channels)
- [10. Labels, state, and identity](#10-labels-state-and-identity)

Field by field. Exact JSON for the SigNoz side comes from
`signoz://alert/instructions`, `signoz://alert/examples`, and the
`signoz_create_alert` schema; this file says which values to put there.

Every rule uses `schemaVersion: "v2alpha1"`, `condition.compositeQuery.panelType: "graph"`,
and an explicit `selectedQueryName`.

## 1. Type → alertType and ruleType

| Datadog `type` / query shape | SigNoz | Grade ceiling |
|---|---|---|
| `metric alert` / `query alert` on a metric | `METRIC_BASED_ALERT`, `threshold_rule` | exact |
| `query alert` on an APM trace metric (`trace.<op>.hits`, `.errors`, `.duration`, `p95:trace.*`) | `TRACES_BASED_ALERT`, `threshold_rule` on spans (entry spans, as the query skill translates trace metrics) | approximate |
| `query alert` with `change(` / `pct_change(` | `threshold_rule` with a formula and `timeshift` (§5) | approximate |
| `query alert` with `anomalies(` | `anomaly_rule` (§6) | approximate |
| `query alert` with `forecast(` | none. The trigger tests a confidence bound over the future horizon (upper for an above threshold, lower for below) | unsupported |
| `query alert` with `outliers(` | none | unsupported |
| `log alert` | `LOGS_BASED_ALERT`, `threshold_rule` | exact for counts |
| `trace-analytics alert` | `TRACES_BASED_ALERT`, `threshold_rule` | approximate unless the span populations and aggregation semantics match |
| `error-tracking alert` counting occurrences | `EXCEPTIONS_BASED_ALERT` with exception SQL | approximate. First-seen issues (`.new()`) are unsupported |
| `llm-observability alert` | `AI_TRACES_BASED_ALERT` with `builder_ai_query` | approximate. Check what each row counts |
| `service check` | none. If the check is agent liveness (`datadog.agent.up`), offer an absent-data rule on a metric that host always sends, filtered to that host because absent-data is rule-wide (§7) | unsupported (offer is approximate) |
| `process alert` | none, unless host metrics carry process data; then a metric rule | unsupported |
| `event alert` | none, unless the events are ingested as logs | unsupported |
| `composite` | none. Name the component monitors; migrate each on its own. Note: Datadog combines components group by group, so components with different groups (`service:payment` vs `service:frontend`) never trigger together and the composite stays "No Data" | unsupported |
| `slo alert` | none | unsupported |
| `rum`, `synthetics`, `ci-pipelines`, `audit`, `cost`, `database-monitoring`, `network-performance` | none | unsupported |

## 2. Window and time aggregator → evaluation and matchType

`<aggr>(last_<w>)` sets `evaluation: {kind: "rolling", spec: {evalWindow: "<w>", frequency: "1m"}}`
(frequency 5m for windows of 1h or more). Write `1d` as `24h`.

For ratios of window totals, use §4 before selecting the reducer. For a
single series, map its time aggregation to the threshold tier's `matchType`.

| Datadog aggregator | op `>` / `>=` | op `<` / `<=` | Why |
|---|---|---|---|
| `avg` | `on_average` | `on_average` | mean of the points |
| `sum` | `in_total` | `in_total` | sum of the points |
| `max` | `at_least_once` | `all_the_times` | max > X ⇔ some point > X; max < X ⇔ every point < X |
| `min` | `all_the_times` | `at_least_once` | min > X ⇔ every point > X; min < X ⇔ some point < X |
| `last` | `last` | `last` | the newest point |
| `percentile(pNN)` | none | none | unsupported over time; report it |

Set `stepInterval: 60` on every query unless the source used a larger
`.rollup()`. Keep the step shorter than the evaluation window.
`sum` + `in_total` over a rate is not a count: for a count,
the query must use `increase` (see §4).
`==` and `!=` map with `avg`, `sum` and `last` as shown. With `max` or `min`
no `matchType` gives the same decision: report the monitor as unsupported.

## 3. Thresholds

| Datadog | SigNoz `condition.thresholds` (`kind: "basic"`) |
|---|---|
| `thresholds.critical` | tier `{name: "critical", target, op, matchType, channels}` |
| `thresholds.warning` | tier `{name: "warning", ...}` with the same op and matchType |
| `thresholds.critical_recovery` | `recoveryTarget` on the critical tier |
| `thresholds.warning_recovery` | `recoveryTarget` on the warning tier |
| query `>` / `>=` / `<` / `<=` / `==` / `!=` | `op`: `above` / `above_or_equal` / `below` / `below_or_equal` / `equal` / `not_equal` |
| `thresholds.ok` | none (service checks only) |

Compare units after both queries' formulas. Verify the Datadog measure's
unit (native Trace Analytics `@duration` is in ns). If the final units differ,
convert the targets and recovery targets or set the series unit and each
tier's `targetUnit` as described in the alert guide.

SigNoz evaluates tiers independently. If warning and critical overlap, both
can fire for the same series. Report this difference even if their numeric
thresholds are unchanged.

## 4. The query

- Omit `limit` and `order` on ordinary alert queries, formulas and their
  inputs. A descending display limit can hide every group below a threshold.
- Only reproduce a top-N selection if the source alert deliberately ranks
  groups. Match its statistic, direction, N and window separately from the threshold reducer.
  Replay windows where group membership changes. Compare selected groups,
  firing and recovery on both sides. If the selection cannot be reproduced
  or verified, keep Datadog active and block activation. Evaluating all
  groups also changes a ranked alert.
- **Formula inputs are `disabled: true`;** `selectedQueryName` is the formula.
- **Counts over the window** (`sum(last_10m):…as_count() > 500`): use
  `timeAggregation: "increase"` per step and `matchType: "in_total"`. With
  `rate`, `in_total` sums per-second values, which is not a count.
- **Sum of step ratios** (`sum(last_5m): a.as_rate() / b.as_rate() * 100 > 20`).
  The [classic Datadog evaluation](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/)
  divides before summing. For count inputs use aligned `rate` queries,
  the per-step formula `A / B * 100` and `in_total`. Skip cumulative functions.
  Verify the step duration and grouping on both sides. Changing the number
  of steps can change the sum. Hold on gaps or a zero denominator.
- **Ratios of window totals** (`sum(last_5m): a.as_count() / b.as_count() * 100 > 20`).
  Datadog sums before division. To reproduce this on an evaluator that
  queries one fresh window per tick, use the following checks.
  1. Use aligned steps shorter than the window that divide it evenly. Use
     `increase` for counts and the same grouping on both inputs. Apply
     `"functions": [{"name": "cumulativeSum"}]` to each input. Select
     `A / B * 100` with `matchType: "last"` for each tier. This divides
     running totals at every step. Only the last complete point represents
     the whole window. A single window-sized step loses unaligned ticks.
  2. Query each window separately, including one shifted by the evaluation
     cadence. Check the final point against `100 * sum(raw A) / sum(raw B)`
     from the same complete steps without functions. Compare every tier and
     recovery decision. Inspect a window with uneven traffic. With errors
     `[1, 0]` and requests `[1, 99]` the answer is 1%. Averaging the two
     percentages gives 50%. Agreement on steady traffic alone proves little.
  3. Check for missing groups, gaps, zero denominators, a stale last point
     and extra history before the window. Confirm how the deployed evaluator
     handles them. Never fill missing counts to force agreement. If the
     functions, reset boundary or comparisons cannot be verified, keep
     activation on hold.
- **Log and span monitors**: `.rollup("count")` → `count()`;
  `.rollup("cardinality", "@x")` → `count_distinct(x)`;
  `.rollup("avg", "@x")` → `avg(x)`; `.rollup("pc95", "@duration")` →
  `p95(duration_nano)` with units checked. `.last("5m")` is the window. A
  count or sum over the window uses `matchType: "in_total"`. For other rollups,
  `in_total` changes the statistic. A window-sized step with `last` uses a
  complete aligned bucket. Between bucket boundaries, a rolling window of
  that size contains only partial buckets, which the threshold evaluator
  discards. Keep the evaluation cadence and test with a shorter step.
  A percentile of a full rolling window needs an aggregation over that
  window's events. Reducing smaller bucket percentiles changes it. Report
  that difference if the user accepts an approximation.
- **Group by**: keep the translated `groupBy` in the query (one alert per
  series, like a multi alert). A simple alert has no `groupBy`.

## 5. change() and pct_change()

`change(avg(last_5m),last_1h):<q> > 10` compares the window aggregate now
with the same aggregate one shift ago.

- Query A: the translated query, `disabled: true`.
- Query B: the same query with `functions: [{name: "timeshift", args: [{value: <shift seconds>}]}]`, `disabled: true`.
- Formula F1: `A - B` for `change`, `(A - B) / B * 100` for `pct_change`.
  `selectedQueryName: "F1"`.
- matchType from the inner aggregator as in §2.

Grade approximate: Datadog subtracts two window aggregates; SigNoz subtracts
step by step and then reduces. Datadog's absolute-change variants
(`abs(change(...))`) map to `abs(A - B)`.

## 6. anomalies()

`avg(last_4h):anomalies(<q>, '<algo>', <bounds>, ...) >= 1` →
`ruleType: "anomaly_rule"`.

| Datadog | SigNoz |
|---|---|
| inner query | the translated query with `functions: [{name: "anomaly", args: [{name: "z_score_threshold", value: <bounds>}]}]` |
| `bounds` (2, 3...) | tier `target` = bounds, `op: "outside_bounds"` (or `above` / `below` with a signed target when `direction` is `above` / `below`) |
| `'basic'` / `'agile'` / `'robust'`, `seasonality='daily'`, `'weekly'` | `condition.seasonality`: `hourly` for basic, `daily` / `weekly` from the argument or the algorithm default (agile and robust default to weekly) |
| `threshold_windows.trigger_window` | `evaluation.spec.evalWindow` |
| `>= 1` / `>= 0.5` (fraction of the window that must be anomalous) | `matchType: "all_the_times"` for 1, `at_least_once` for small fractions; anything else approximate |

Always approximate: Datadog's algorithms are not a z-score. Tell the user to
watch the rule for a week before enabling notifications.

## 7. No data, delays, and re-notification

| Datadog option | SigNoz | Notes |
|---|---|---|
| `notify_no_data: true`, `no_data_timeframe: N` | `condition.alertOnAbsent: true`, `condition.absentFor: N` (minutes) | without `no_data_timeframe` Datadog recommends 2 × the window. Approximate on a multi alert: see below the table |
| `notify_no_data: false` | `condition.alertOnAbsent: false` | absent notifications are off, except the count case below. Report any separate source missing-data state behavior |
| `on_missing_data: "show_and_notify_no_data"` | `alertOnAbsent: true`, `absentFor` = 2 × window unless given | |
| `on_missing_data: "show_no_data"` / `"default"` | `alertOnAbsent: false` | except the count case in the next row |
| a log or span monitor with a `count` rollup whose comparison 0 satisfies, such as `< 1`, `<= 5` or `== 0`, and `on_missing_data` `default` or unset | `alertOnAbsent: true`, `absentFor: 1` | approximate, and it applies whatever `notify_no_data` says. Datadog evaluates an empty count window as 0, so the monitor alerts when nothing arrives. A SigNoz query with no matching rows returns no series, and the threshold is never evaluated. The window already supplies the wait, so keep `absentFor` at one minute. Report that SigNoz sends this as a no-data alert on the rule's channels, not as a tier, and that a tier already firing resolves when the window empties. If the monitor re-notifies in the alert state, add `nodata` to `alertStates`. With `usePolicy: true` the no-data alert has no `threshold.name` or `severity` label: confirm a policy matches the rule's own labels, or put a channel on the tier. A metric monitor keeps its `notify_no_data` setting |
| `on_missing_data: "resolve"` | `alertOnAbsent: false` | approximate. A successful evaluation with no qualifying sample resolves a previously firing threshold. SigNoz has no Datadog-style state switch or synthetic zero for an empty result |
| `require_full_window: true` | `requireMinPoints: true`, `requiredNumPoints` based on window and step | approximate. Datadog requires data in the first bucket and allows up to three empty buckets. SigNoz checks a minimum point count |
| `evaluation_delay: S` | none | SigNoz has no evaluation delay. Report it. If S is large (metrics that arrive late), suggest a longer window |
| `new_group_delay: S` | `notificationSettings.newGroupEvalDelay` | approximate on grouped metrics. SigNoz uses first-seen metric label values and evaluates immediately if they are unknown. Log, trace, and ungrouped rules have no equivalent |
| `new_host_delay: S` | same field when a metric query groups by host | approximate. This legacy option refers to new hosts. For a group without host or a simple alert, report the option and leave the delay unset |
| `renotify_interval: M` | `renotify: {enabled: true, interval: "<M>m"}` | |
| `renotify_statuses: ["alert","warn","no data"]` | `alertStates`: `alert`/`warn` → `firing`, `no data` → `nodata` | |
| `renotify_occurrences` | none | report |
| `escalation_message` | none | append to the `description` annotation as "On re-notification: …" and report |
| `timeout_h` | none | report: SigNoz alerts resolve when the condition clears |
| `notify_by: [keys]` | `notificationSettings.groupBy: [resolved keys]` | |
| multi alert without `notify_by` | `notificationSettings.groupBy` = the query's group keys | one notification per group, as in Datadog |
| `include_tags` | none | title formatting |
| `notify_audit` | none | Datadog can notify tagged users on monitor edits |
| `groupby_simple_monitor` | see source notification grouping | report the configured value and effective grouping |
| `scheduling_options.evaluation_window` (`current_1d`...) | `evaluation.kind: "cumulative"` with the matching `schedule` | check the timezone |

`alertOnAbsent` is rule-wide: SigNoz raises it only when the whole query
returns no series. A Datadog multi alert (`by {host}`) with no-data
notifications raises no-data for each group that stops reporting. On a
grouped rule, grade the no-data setting approximate and report that one
missing group does not alert while the others still report. The count row
above also fires only when every group is silent. Datadog does the same for a
grouped log monitor and alerts per group for a grouped span monitor, so report
the difference for spans.

## 8. Message → annotations

Use a static `alert` title. Put dynamic text in `annotations.summary` and
`annotations.description`. Move resolved routing mentions into routing
settings and keep example handles as message text.

| Datadog | SigNoz |
|---|---|
| `{{value}}` | `{{$value}}` |
| `{{threshold}}`, `{{warn_threshold}}` | `{{$threshold}}` (one per tier) |
| `{{<key>.name}}`, `{{<key>}}` | look up the resolved query group key in `$labels`, for example `{{ index $labels "host.name" }}`. If the query result lacks the key, omit the placeholder from the annotations and report why. Keep the source grouping |
| `{{#is_alert}}…{{/is_alert}}`, `{{#is_warning}}…` | if you keep the inner text, report that it can appear outside the source state and grade approximate |
| `{{^is_alert}}`, `{{#is_recovery}}`, `{{#is_alert_recovery}}`, `{{#is_warning_recovery}}`, `{{#is_no_data_recovery}}`, `{{#is_no_data}}`, `{{#is_renotify}}` | drop the block and list it in the report; SigNoz notifications do not branch on state |
| `{{#is_match "k" "v"}}` | drop and report |
| `{{last_triggered_at}}` and other timestamps | drop and report |
| Markdown links, code fences | keep |

SigNoz formats `{{$value}}` and `{{$threshold}}` with `compositeQuery.unit`
(a series in `ns` prints as `312 ms`). When the rule sets a unit, remove the
unit word that follows `{{value}}` in the Datadog text ("p95 is {{value}} s"
→ "p95 is {{$value}}"), or the message prints both. When it sets no unit,
`$value` is the raw series number: if the translation changed units, say the
new unit in the text.

## 9. Notification handles → channels

For `signoz-migrating-from-datadog` use these mappings only to describe
intended production routing. Step 6 of the monitor skill governs all staged
rules, including disabled ones. Use only verified direct non-paging test
channels and remove live mentions. Return unresolved handles and affected
rule IDs to the coordinator together. Send no per-rule prompts.

1. Review every `@handle` in the message and `escalation_message`. Identify
   destinations from context. List literal examples and placeholders in the
   preview and leave them in the message text. If intent is unclear, ask
   before assigning a route.
2. For actual destinations, list SigNoz channels once
   (`signoz_list_notification_channels`, all pages). With no inline
   destination, defer this lookup until selecting a route. State that the
   export does not show routing added by Datadog notification rules.
3. Match by name, ignoring case and the provider prefix:
   `@slack-payments-oncall` matches a channel whose displayName is
   `payments-oncall` or `slack-payments-oncall`; `@webhook-ops-hook` matches
   `ops-hook`. An email handle matches an email channel that sends to
   that address.
4. A match goes on **every** tier's `channels` (Datadog notifies the same
   handles for warning and critical unless `{{#is_warning}}` blocks route
   differently; if they do, route per tier). A handle that appears only
   inside a recovery block (`{{#is_recovery}}`, `{{#is_alert_recovery}}`,
   `{{#is_warning_recovery}}`, `{{#is_no_data_recovery}}`), a
   `{{#is_no_data}}` block or a `{{#is_renotify}}` block is not a firing
   destination: leave it off the tiers and report it.
5. For unmatched handles list the unresolved tiers in the preview. For
   standalone requests ask once whether to pick an existing channel, use
   notification policies (`usePolicy: true`) or set up a new channel.
   Never create a channel unasked or guess a near name. Hold any tier
   that still lacks a valid route. A coordinated test always requires
   direct verified non-paging channels.
6. For requested policy routing use actual rule and group labels. A filter
   alone does not establish a group label. Check `threshold.name` and
   lowercase `severity` for each tier. For absent data check `nodata="true"`
   and `alertname="[No data] <rule name>"` without tier or group labels.
   Include every matching policy, including `true`. Omit tier channels with
   `usePolicy: true`. No policy match means no route. If policies cannot
   be read, require equivalent current owner or IaC evidence before activation.

## 10. Labels, state, and identity

| Datadog | SigNoz |
|---|---|
| monitor `id` | label `datadog_monitor_id: "<id>"` (used to find earlier copies) |
| always | label `migrated_from: "datadog"` |
| `tags: ["k:v"]` | labels `k: "v"` (keys must match `[a-zA-Z_.][a-zA-Z0-9_.]*`; replace other characters with `_` and say so). Skip `severity` and `threshold.name` |
| `priority: N` | label `priority: "P<N>"` |
| `silenced` with scopes | report separately and [check maintenance windows](maintenance.md) before proposing a transfer |
| `restricted_roles` | none; report |
| `name` | static `alert` title, with dynamic group values in `annotations.summary` |

Apply Step 9's activation checks before using standalone defaults.
Coordinated runs start in preview and require an explicit safe test mode.
Keep drafts disabled. Report the unchanged Datadog state.
