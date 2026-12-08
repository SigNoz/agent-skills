# SigNoz ClickHouse schema, for a Datadog translator

## Contents

- [Databases](#databases)
- [Metrics](#metrics)
- [Traces](#traces)
- [Logs](#logs)
- [Field metadata](#field-metadata)
- [What this changes in a translation](#what-this-changes-in-a-translation)

Read this when a Query Builder translation is in doubt, or when a Datadog query
can only be answered with ClickHouse SQL (`signoz_execute_builder_query` with a
`clickhouse_sql` query). Prefer the Query Builder. SQL is the fallback, and its
results do not follow dashboard variables unless you template them.

Checked against SigNoz ClickHouse 25.12 (Foundry install, December 2026). For a
table's full definition, run `SHOW CREATE TABLE <database>.<table>` as ClickHouse
SQL. Query
the `distributed_*` tables. The plain tables are per-shard.

## Databases

| Database | Holds |
|---|---|
| `signoz_metrics` | Metric samples, series labels, metric metadata, rollups, exponential histograms |
| `signoz_traces` | Spans (`signoz_index_v3`), span resources, error index, trace summary, service-map graph |
| `signoz_logs` | Log records (`logs_v2`), log resources |
| `signoz_metadata` | Field keys per signal and context (what the field-keys tool reads) |
| `signoz_meter` | SigNoz usage and billing meters (`source="meter"`) |
| `signoz_analytics` | Alert rule state history |
| `signoz_audit` | Audit logs |

## Metrics

A metric is split into two tables, joined on `fingerprint`.

- `time_series_v4`: one row per series per hour. Columns: `metric_name`,
  `temporality` (Cumulative, Delta, Unspecified), `type` (Gauge, Sum,
  Histogram, ExponentialHistogram, Summary), `is_monotonic`, `unit`, `labels`
  (JSON string), and the maps `attrs`, `scope_attrs` and `resource_attrs`.
  `__normalized` tells whether the name was dot-to-underscore normalized.
  Coarser copies exist: `time_series_v4_6hrs`, `_1day` and `_1week`. The query
  layer picks one based on the window.
- `samples_v4`: `(metric_name, fingerprint, unix_milli, value, flags)`. A
  sample with `flags & 1 = 1` is a "no recorded value" marker. Exclude it.
- `samples_v4_agg_5m` and `samples_v4_agg_30m`: pre-aggregated
  `last/min/max/sum/count` per 5 or 30 minutes. They are used for long windows.
  This is why a 30-day panel can disagree slightly with Datadog's own rollup.
- Exponential histograms (`ExponentialHistogram`, how DogStatsD histograms
  and distributions usually arrive through the collector's `statsd` or
  Datadog receiver) are **dropped** unless the ingester sets
  `enable_exp_hist: true`. Even then, only **delta** temporality is kept, and
  only `X.count`, `X.sum`, `X.min` and `X.max` are written as samples. No
  sketch is stored, so **no percentiles exist** for these metrics (the
  `exp_hist` table and its `quantilesDD` column are no longer written). A
  Datadog `p95:` on a distribution that reached SigNoz this way is
  `unsupported`.
  `avg` is still possible as `X.sum / X.count`, and `max`/`min` from
  `X.max`/`X.min`.
- `metadata`: one row per metric, attribute name and value, with first and last
  seen times. The metric list and attribute value suggestions come from here.
- `metric_reduction_rules` and `*_reduced_*`: per-metric label dropping, used
  for cost control. A label dropped by a rule cannot be grouped by, even though
  Datadog had it. Check this table when a `by {tag}` returns one series.

A classic histogram arrives as three metrics: `X.bucket` (with an `le`
label), `X.count` and `X.sum`. That is why the Query Builder offers p50 to p99
on `X.bucket`, and why `avg` is `X.sum / X.count` in a formula.

Labels are flat in `labels`. Resource and point attributes are both visible as
plain keys there. The Query Builder `fieldContext` (`resource` or `attribute`)
decides which map is read when a key exists in both.

## Traces

`signoz_index_v3` is the span table. One row per span.

| Column | Meaning | Datadog analogue |
|---|---|---|
| `timestamp` (ns), `ts_bucket_start` | Span start, and the 30-minute bucket used for pruning | |
| `trace_id`, `span_id`, `parent_span_id` | IDs (hex) | `trace_id`, `span_id` (decimal in DD) |
| `name` | Span name | `resource_name` (often) or `operation_name` |
| `kind`, `kind_string` | 1 to 5, and `Internal`/`Server`/`Client`/`Producer`/`Consumer` | `span.kind` |
| `duration_nano` | Duration in ns | `@duration` (ns) |
| `status_code`, `status_code_string`, `has_error` | 0 Unset, 1 Ok, 2 Error | `status:error` |
| `response_status_code`, `http_method`, `http_url`, `http_host`, `db_name`, `db_operation`, `external_http_*` | Derived columns | `@http.status_code`, `@http.method` … |
| `attributes_string/number/bool` | Span attributes, split by type | `@tag` |
| `resources_string`, `resource` (JSON) | Resource attributes | `service`, `env`, `version`, `host` |
| `resource_string_service$$name` and other `attribute_string_*$$*` | Materialized hot keys (with `_exists`) | |
| `events` | Span events as JSON strings (exceptions live here) | `error.message`, `error.stack` |

Other trace tables:

- `traces_v3_resource`: `(labels, fingerprint, seen_at_ts_bucket_start)`. A
  resource filter is resolved here first, then joined into the span table on
  `resource_fingerprint`.
- `signoz_error_index_v2`: one row per exception event, with `exceptionType`,
  `exceptionMessage`, `exceptionStacktrace` and `groupID`. This backs the
  Exceptions page. It is the equivalent of Datadog Error Tracking issues.
- `top_level_operations`: `(serviceName, name)` pairs that are entry points.
  This is the source of `isEntryPoint`. Datadog's `trace.<op>.hits` counts
  only service entry spans, so filter on `isEntryPoint = true OR isRoot = true`.
- `trace_summary`: start, end and span count per trace.
- `dependency_graph_minutes_v2`: service-to-service, db and messaging calls per
  minute. It backs the service map.

## Logs

`logs_v2` is the log table. One row per record.

| Column | Meaning | Datadog analogue |
|---|---|---|
| `timestamp`, `observed_timestamp` (ns) | Event and receive times | |
| `severity_text`, `severity_number` | Level | `status` |
| `body` (String) and `body_v2` (JSON) | Message | message, and `@` JSON fields |
| `attributes_string/number/bool` | Log attributes | `@attr` facets |
| `resources_string`, `resource` (JSON) | Resource attributes | `service`, `host`, `env`, `source` |
| `trace_id`, `span_id` | Correlation | `dd.trace_id` |
| `scope_name`, `event_name` | Scope and event name | |

`logs_v2_resource` plays the same role as `traces_v3_resource`.

Datadog's free-text search maps to `body CONTAINS '…'`. Datadog parses JSON logs
into facets at intake. SigNoz keeps the raw string in `body` unless a pipeline
parses it, so `@field` in Datadog may be `body.field` (JSON) or an attribute in
SigNoz. Check `signoz_get_field_keys` before choosing.

## Field metadata

`signoz_metadata.field_keys` holds `(signal, field_context, field_name,
field_data_type, last_seen)`. This is the ground truth for whether a key exists
and in which context. `signoz_get_field_keys` reads it. Use it, not this file,
to confirm a name. `attributes_metadata` holds the resource and attribute
fingerprints per data source.

## What this changes in a translation

1. **Percentiles.** Only a classic histogram (`X.bucket`) or a summary
   (quantile series) gives percentiles in SigNoz. A `X.bucket` p95 is
   interpolated from bucket bounds, so grade it approximate. An exponential
   histogram has no percentiles in SigNoz: grade `unsupported`, say why, and offer
   `X.sum / X.count` for the average.
2. **Entry-span scope.** `trace.*` metrics come from entry spans only. Without
   `isEntryPoint = true OR isRoot = true`, SigNoz counts every span.
3. **Long windows read rollups.** Small differences over 30 days are expected.
   Do not fail a check on them alone.
4. **Dropped labels.** A label dropped by a reduction rule is not in the series.
   Report the panel as blocked for that `by {}`. Do not drop the group-by
   silently.
5. **Exceptions.** Datadog error-tracking queries go to the Exceptions data
   (`signoz_error_index_v2`), not to span `status_code` alone.
