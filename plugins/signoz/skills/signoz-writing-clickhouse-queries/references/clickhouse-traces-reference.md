
# ClickHouse Traces Query Reference for SigNoz

## Contents

- Table Schemas (`distributed_signoz_index_v3`,
  `distributed_traces_v3_resource`, `distributed_signoz_error_index_v2`)
- Mandatory Optimization Patterns
  - Resource Filter CTE
  - Timestamp Bucketing
  - Use Indexed Columns Over Map Access
  - Use Pre-extracted Columns
  - Filtering `attributes_string`: Engaging Skip Indexes
- Attribute Access Syntax (resource attributes, existence checks)
- Dashboard Panel Query Templates (timeseries, table)
- Query Examples (error spans per service, average duration by method)
- Query Optimization Checklist

All tables live in the `signoz_traces` database.

---

## Table Schemas

### distributed_signoz_index_v3 (Primary Spans Table)

The main table for querying span data. 30+ columns following OpenTelemetry conventions.

```sql
(
    `ts_bucket_start` UInt64 CODEC(DoubleDelta, LZ4),
    `resource_fingerprint` String CODEC(ZSTD(1)),
    `timestamp` DateTime64(9) CODEC(DoubleDelta, LZ4),
    `trace_id` FixedString(32) CODEC(ZSTD(1)),
    `span_id` String CODEC(ZSTD(1)),
    `trace_state` String CODEC(ZSTD(1)),
    `parent_span_id` String CODEC(ZSTD(1)),
    `flags` UInt32 CODEC(T64, ZSTD(1)),
    `name` LowCardinality(String) CODEC(ZSTD(1)),
    `kind` Int8 CODEC(T64, ZSTD(1)),
    `kind_string` String CODEC(ZSTD(1)),
    `duration_nano` UInt64 CODEC(T64, ZSTD(1)),
    `status_code` Int16 CODEC(T64, ZSTD(1)),
    `status_message` String CODEC(ZSTD(1)),
    `status_code_string` String CODEC(ZSTD(1)),
    `attributes_string` Map(LowCardinality(String), String) CODEC(ZSTD(1)),
    `attributes_number` Map(LowCardinality(String), Float64) CODEC(ZSTD(1)),
    `attributes_bool` Map(LowCardinality(String), Bool) CODEC(ZSTD(1)),
    `resources_string` Map(LowCardinality(String), String) CODEC(ZSTD(1)),  -- deprecated
    `resource` JSON(max_dynamic_paths = 100) CODEC(ZSTD(1)),
    `events` Array(String) CODEC(ZSTD(2)),
    `links` String CODEC(ZSTD(1)),
    `response_status_code` LowCardinality(String) CODEC(ZSTD(1)),
    `external_http_url` LowCardinality(String) CODEC(ZSTD(1)),
    `http_url` LowCardinality(String) CODEC(ZSTD(1)),
    `external_http_method` LowCardinality(String) CODEC(ZSTD(1)),
    `http_method` LowCardinality(String) CODEC(ZSTD(1)),
    `http_host` LowCardinality(String) CODEC(ZSTD(1)),
    `db_name` LowCardinality(String) CODEC(ZSTD(1)),
    `db_operation` LowCardinality(String) CODEC(ZSTD(1)),
    `has_error` Bool CODEC(T64, ZSTD(1)),
    `is_remote` LowCardinality(String) CODEC(ZSTD(1)),
    -- Pre-indexed "selected" columns (use these instead of map access when available):
    `resource_string_service$$name` LowCardinality(String) DEFAULT resources_string['service.name'] CODEC(ZSTD(1)),
    `attribute_string_http$$route` LowCardinality(String) DEFAULT attributes_string['http.route'] CODEC(ZSTD(1)),
    `attribute_string_messaging$$system` LowCardinality(String) DEFAULT attributes_string['messaging.system'] CODEC(ZSTD(1)),
    `attribute_string_messaging$$operation` LowCardinality(String) DEFAULT attributes_string['messaging.operation'] CODEC(ZSTD(1)),
    `attribute_string_db$$system` LowCardinality(String) DEFAULT attributes_string['db.system'] CODEC(ZSTD(1)),
    `attribute_string_rpc$$system` LowCardinality(String) DEFAULT attributes_string['rpc.system'] CODEC(ZSTD(1)),
    `attribute_string_rpc$$service` LowCardinality(String) DEFAULT attributes_string['rpc.service'] CODEC(ZSTD(1)),
    `attribute_string_rpc$$method` LowCardinality(String) DEFAULT attributes_string['rpc.method'] CODEC(ZSTD(1)),
    `attribute_string_peer$$service` LowCardinality(String) DEFAULT attributes_string['peer.service'] CODEC(ZSTD(1))
)
-- Sort key of the local table `signoz_index_v3` that this distributed table reads:
-- ORDER BY (ts_bucket_start, resource_fingerprint, has_error, name, timestamp)
```

### distributed_traces_v3_resource (Resource Lookup Table)

Used in the resource filter CTE pattern for efficient filtering by resource attributes.

```sql
(
    `labels` String CODEC(ZSTD(5)),
    `fingerprint` String CODEC(ZSTD(1)),
    `seen_at_ts_bucket_start` Int64 CODEC(Delta(8), ZSTD(1))
)
```

### distributed_signoz_error_index_v2 (Error Events)

```sql
(
    `timestamp` DateTime64(9) CODEC(DoubleDelta, LZ4),
    `errorID` FixedString(32) CODEC(ZSTD(1)),
    `groupID` FixedString(32) CODEC(ZSTD(1)),
    `traceID` FixedString(32) CODEC(ZSTD(1)),
    `spanID` String CODEC(ZSTD(1)),
    `serviceName` LowCardinality(String) CODEC(ZSTD(1)),
    `exceptionType` LowCardinality(String) CODEC(ZSTD(1)),
    `exceptionMessage` String CODEC(ZSTD(1)),
    `exceptionStacktrace` String CODEC(ZSTD(1)),
    `exceptionEscaped` Bool CODEC(T64, ZSTD(1)),
    `resourceTagsMap` Map(LowCardinality(String), String) CODEC(ZSTD(1)),
    -- Skip indexes of the local table `signoz_error_index_v2` that this distributed table reads:
    INDEX idx_error_id errorID TYPE bloom_filter GRANULARITY 4,
    INDEX idx_resourceTagsMapKeys mapKeys(resourceTagsMap) TYPE bloom_filter(0.01) GRANULARITY 64,
    INDEX idx_resourceTagsMapValues mapValues(resourceTagsMap) TYPE bloom_filter(0.01) GRANULARITY 64
)
```

---

## Mandatory Optimization Patterns

### 1. Resource Filter CTE

**Always** use a CTE to pre-filter resource fingerprints when filtering by resource attributes (service.name, environment, etc.). This is the single most impactful optimization but do not add this if there is no resource attribute filter required.

```sql
WITH __resource_filter AS (
    SELECT fingerprint
    FROM signoz_traces.distributed_traces_v3_resource
    WHERE (simpleJSONExtractString(labels, 'service.name') = 'myservice')
    AND seen_at_ts_bucket_start BETWEEN $start_timestamp - 1800 AND $end_timestamp
)
SELECT ...
FROM signoz_traces.distributed_signoz_index_v3
WHERE resource_fingerprint GLOBAL IN __resource_filter
    AND ...
```

- Multiple resource filters: chain with AND in the CTE WHERE clause.
- Use `simpleJSONExtractString(labels, '<key>')` to extract resource attribute values.
- Examples of resources attributes are service.name, host.name, cloud.provider, k8s.deployment.name, k8s.*, os.* etc

### 2. Timestamp Bucketing

**Always** include `ts_bucket_start` filter alongside `timestamp` filter. Data is bucketed in 30-minute (1800-second) intervals.

```sql
WHERE timestamp BETWEEN $start_datetime AND $end_datetime
  AND ts_bucket_start BETWEEN $start_timestamp - 1800 AND $end_timestamp
```

Since the ts_bucket_start is rounded down to 30m, the `- 1800` is required to avoid filtering out the bucket with start timestamp.

### 3. Use Indexed Columns Over Map Access

When a pre-indexed ("selected") column exists, use it instead of map access:

| Instead of | Use |
|---|---|
| `attributes_string['http.route']` | `attribute_string_http$$route` |
| `attributes_string['db.system']` | `attribute_string_db$$system` |
| `attributes_string['rpc.method']` | `attribute_string_rpc$$method` |
| `attributes_string['peer.service']` | `attribute_string_peer$$service` |
| `resources_string['service.name']` | `resource_string_service$$name` |

The naming convention: replace `.` with `$$` in the attribute name and prefix with `attribute_string_`, `attribute_number_`, or `attribute_bool_`.

### 4. Use Pre-extracted Columns

These top-level columns are faster than map access and are derived from multiple similar attributes, 
**always** prefer these if any of similar attributes are required:
- `http_method`, `http_url`, `http_host`
- `db_name`, `db_operation`
- `has_error`, `duration_nano`, `name`, `kind`
- `response_status_code`

### 5. Filtering `attributes_string`: Engaging Skip Indexes

The `signoz_index_v3` schema defines two skip indexes on `attributes_string` (verify on the tenant with `EXPLAIN indexes=1`):

```sql
INDEX attributes_string_idx_key mapKeys(attributes_string)   TYPE tokenbf_v1(1024, 2, 0)    GRANULARITY 1,
INDEX attributes_string_idx_val mapValues(attributes_string) TYPE ngrambf_v1(4, 5000, 2, 0) GRANULARITY 1
```

Wrapping `attributes_string['key']` in `match(...)`, `position(...)`, `positionCaseInsensitive(...)`, or `lower(...)` prevents ClickHouse from pruning granules with these skip indexes.

- Prefer pre-extracted columns (`http_method`, `http_url`, `db_name`) or promoted columns (`attribute_string_http$$route`) first.
- On unpromoted keys, filter directly with `attributes_string['key'] = 'value'`, `attributes_string['key'] IN (...)`, or `attributes_string['key'] LIKE '%substr%'` (with a substring of at least 4 characters for `ngrambf_v1(4, ...)`).
- Use `mapContains(attributes_string, 'key')` for existence checks.
- Do not replace direct equality or `LIKE` with `position(attributes_string['key'], 'x') > 0`, `positionCaseInsensitive(...)`, or `match(attributes_string['key'], '...')`. If you genuinely need regex or case-insensitive matching, pair it with an index-eligible `AND` predicate first so the map index can prune before the per-row function runs.
- Check the `Skip` blocks for `attributes_string_idx_key` and `attributes_string_idx_val` under `EXPLAIN indexes=1` to confirm `Granules: kept/total` drops.

---

## Attribute Access Syntax

### Resource attributes in SELECT / GROUP BY
```sql
resource.service.name::String
resource.namespace::String
```

### Resource attributes in WHERE (via CTE)
```sql
simpleJSONExtractString(labels, 'service.name') = 'myservice'
```

### Checking attribute existence
```sql
mapContains(attributes_string, 'http.route')
```

---

## Dashboard Panel Query Templates

### Timeseries Panel

This panel counts spans per minute for a single selected `service`. For a
dry run, bind the selection as described in Dashboard variables in SKILL.md.

```sql
WITH __resource_filter AS (
    SELECT fingerprint
    FROM signoz_traces.distributed_traces_v3_resource
    WHERE simpleJSONExtractString(labels, 'service.name') = $service
    AND seen_at_ts_bucket_start BETWEEN $start_timestamp - 1800 AND $end_timestamp
)
SELECT
    toStartOfInterval(timestamp, INTERVAL 1 MINUTE) AS ts,
    toFloat64(count()) AS value
FROM signoz_traces.distributed_signoz_index_v3
WHERE
    resource_fingerprint GLOBAL IN __resource_filter AND
    timestamp BETWEEN $start_datetime AND $end_datetime AND
    ts_bucket_start BETWEEN $start_timestamp - 1800 AND $end_timestamp
GROUP BY ts
ORDER BY ts ASC;
```

### Table Panel

```sql
SELECT
    resource.service.name::String as `service.name`,
    toFloat64(count()) AS value
FROM signoz_traces.distributed_signoz_index_v3
WHERE
    timestamp BETWEEN $start_datetime AND $end_datetime AND
    ts_bucket_start BETWEEN $start_timestamp - 1800 AND $end_timestamp AND
    `service.name` IS NOT NULL
GROUP BY `service.name`
ORDER BY value DESC;
```

---

## Query Examples

### Timeseries: Error spans per service per minute

Shows `has_error` filtering, resource attribute in SELECT, and multi-series grouping.

```sql
SELECT
    toStartOfInterval(timestamp, INTERVAL 1 MINUTE) AS ts,
    resource.service.name::String as `service.name`,
    toFloat64(count()) AS value
FROM signoz_traces.distributed_signoz_index_v3
WHERE
    timestamp BETWEEN $start_datetime AND $end_datetime AND
    has_error = true AND
    `service.name` IS NOT NULL AND
    ts_bucket_start BETWEEN $start_timestamp - 1800 AND $end_timestamp
GROUP BY `service.name`, ts
ORDER BY ts ASC;
```

### Table: Average duration by HTTP method

```sql
WITH __resource_filter AS (
    SELECT fingerprint
    FROM signoz_traces.distributed_traces_v3_resource
    WHERE (simpleJSONExtractString(labels, 'service.name') = 'api-gateway')
    AND seen_at_ts_bucket_start BETWEEN $start_timestamp - 1800 AND $end_timestamp
)
SELECT
    http_method,
    toFloat64(avg(duration_nano)) AS avg_duration_nano
FROM signoz_traces.distributed_signoz_index_v3
WHERE
    resource_fingerprint GLOBAL IN __resource_filter AND
    timestamp BETWEEN $start_datetime AND $end_datetime AND
    ts_bucket_start BETWEEN $start_timestamp - 1800 AND $end_timestamp AND
    http_method IS NOT NULL AND http_method != ''
GROUP BY http_method
ORDER BY avg_duration_nano DESC;
```

---

## Query Optimization Checklist

Before finalizing any query, verify:

- [ ] **Resource filter CTE** is present when filtering by resource attributes (service.name, deployment.environment, etc.)
- [ ] Do not add the resource filter CTE if filtering is not required on resource attributes
- [ ] **`ts_bucket_start`** filter is included alongside `timestamp` filter, with `- 1800` on start
- [ ] **`GLOBAL IN`** is used (not just `IN`) for the resource fingerprint subquery
- [ ] **Indexed columns** are used over map access where available (e.g., `attribute_string_http$$route']` over `attributes_string['http.route']`)
- [ ] **Pre-extracted columns** are used where available (`has_error`, `duration_nano`, `http_method`, `db_name`, `http_host`, etc.)
- [ ] **`attributes_string` filters** avoid `match`, `position`, `positionCaseInsensitive`, and `lower` as the sole predicate; use direct `=`, `IN`, `LIKE` (>= 4-char substring), or `mapContains` so `attributes_string_idx_key` / `attributes_string_idx_val` can prune
- [ ] **`seen_at_ts_bucket_start`** filter is included in the resource CTE
- [ ] For timeseries: results are ordered by time column ASC
- [ ] **Table Name**: For distributed tables, always use table name with `distributed_` prefix to avoid running query in a local table of clickhouse node.
- [ ] If multiple tables are joined, ensure all tables have timestamp and bucket filter applied if applicable.
