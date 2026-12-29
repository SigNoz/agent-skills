# Reading a Datadog dashboard

## Contents

- [Top level](#top-level)
- [A widget](#a-widget)
- [A request](#a-request)
- [Display options worth reading](#display-options-worth-reading)
- [Reading order](#reading-order)
- [Shapes seen in Datadog's prebuilt dashboards](#shapes-seen-in-datadogs-prebuilt-dashboards)

How a Datadog dashboard export is laid out, and where each fact needed for
migration lives. The shape is the same whether the JSON came from the
dashboard's *Export dashboard JSON* menu, the `GET /api/v1/dashboard/{id}`
API, or a Datadog MCP tool.

## Top level

```json
{
  "id": "abc-123-xyz",
  "title": "Checkout service",
  "description": "RED metrics and infra for checkout",
  "layout_type": "ordered",
  "reflow_type": "fixed",
  "tags": ["team:checkout"],
  "template_variables": [
    {"name": "env", "prefix": "env", "available_values": [], "defaults": ["prod"]},
    {"name": "service", "prefix": "service", "defaults": ["*"]}
  ],
  "template_variable_presets": [],
  "notify_list": [],
  "widgets": [ … ]
}
```

| Field | Use |
|---|---|
| `id` | Record it. Tag the SigNoz dashboard with it so a rerun finds the earlier copy. An export from the UI may omit it; then use the title. |
| `title`, `description` | `spec.display.name`, `spec.display.description` |
| `layout_type` | `ordered` (12-column grid) or `free` (legacy screenboard) |
| `reflow_type` | `fixed` (widgets carry `layout`) or `auto` (they may not) |
| `tags` | `team:checkout` → SigNoz tag `{key: "team", value: "checkout"}` |
| `template_variables` | dashboard variables; `default` (string) is the legacy form of `defaults` (array) |
| `template_variable_presets` | saved variable combinations; no SigNoz equivalent |
| `notify_list`, `restricted_roles`, `is_read_only` | not migrated |

## A widget

```json
{
  "id": 4321,
  "definition": {
    "type": "timeseries",
    "title": "Requests by status",
    "requests": [ … ],
    …display options…
  },
  "layout": {"x": 0, "y": 0, "width": 6, "height": 3}
}
```

`definition.type` decides everything else. A `group` widget holds more
widgets in `definition.widgets`, each with a `layout` relative to the group.
Walk the tree and remember each widget's group title.

## A request

A widget has zero or more requests. Three shapes exist; a dashboard can mix
them.

**1. Formulas and functions (current).**

```json
{
  "response_format": "timeseries",
  "queries": [
    {"data_source": "metrics", "name": "query1", "query": "sum:trace.http.request.errors{$env,$service}.as_count()"},
    {"data_source": "metrics", "name": "query2", "query": "sum:trace.http.request.hits{$env,$service}.as_count()"}
  ],
  "formulas": [{"formula": "query1 / query2 * 100", "alias": "Error %"}],
  "display_type": "line",
  "style": {"palette": "warm", "line_type": "solid", "line_width": "normal"}
}
```

- `queries[].data_source`: `metrics`, `logs`, `spans`, or one SigNoz cannot
  serve (`rum`, `events`, `process`, `network`, `ci_pipelines`,
  `security_signals`, `profiles`, `cloud_cost`, `slo`).
- Metric queries carry a `query` string. Log and span queries carry
  `search.query`, `compute`, and `group_by` instead.
- `formulas` lists what is drawn. A query not named in any formula is still
  drawn only when `formulas` is absent.
- `response_format`: `timeseries`, `scalar`, or `event_list`.

**2. Legacy metric string.**

```json
{"q": "avg:system.cpu.user{$env} by {host}", "display_type": "area"}
```

Arithmetic inside `q` means several queries and an implicit formula.

**3. Legacy typed queries.**

```json
{"log_query": {"index": "*", "search": {"query": "status:error"}, "compute": {"aggregation": "count"}, "group_by": []}}
```

Also `apm_query`, `rum_query`, `network_query`, `process_query`,
`event_query`, `security_query`, `profile_metrics_query`. Same inner fields
as the current log and span shape.

Some widgets nest requests differently:

| Widget | Where the requests are |
|---|---|
| most widgets | `definition.requests` (array) |
| `scatterplot` | `definition.requests.x`, `.y` (objects), or `.table` |
| `hostmap` | `definition.requests.fill`, `.size` |
| `list_stream` | `definition.requests[].query` `{data_source, query_string, indexes, sort}` plus `columns` |
| `log_stream` | no requests: `definition.query`, `columns`, `indexes` |
| `note`, `free_text`, `image`, `iframe` | none |
| `slo`, `alert_graph`, `alert_value`, `manage_status` | none; they reference an `slo_id`, `alert_id`, or monitor search |

## Display options worth reading

Per request: `display_type`, `style`, `on_right_yaxis`, `aggregator`,
`conditional_formats`, `limit`, `order_by`, `cell_display_mode`.

Per widget: `yaxis`, `right_yaxis`, `markers`, `events`, `show_legend`,
`legend_layout`, `legend_columns`, `time.live_span`, `custom_links`,
`precision`, `custom_unit`, `autoscale`, `text_align`,
`timeseries_background`, `has_search_bar`, `change_type`, `compare_to`,
`increase_good`, `order_by`, `order_dir`.

What each becomes is in [`widget-mapping.md`](widget-mapping.md).

## Reading order

1. Top level: title, id, layout type, tags, template variables.
2. Flatten the widget tree, keeping group titles and source order.
3. Per widget: type, title, layout, time override, and its requests in
   whichever of the three shapes they use.
4. Per query: data source, raw query, metric names, tag keys in the scope and
   group-by, template variables referenced, functions, rollup,
   `as_count` / `as_rate`.
5. Dashboard-wide: the distinct metric names, distinct tag keys per data
   source, and which widgets use each template variable. These are resolved
   once, not once per widget.

[`../scripts/read_datadog_dashboard.py`](../scripts/read_datadog_dashboard.py)
does steps 1–5 and prints the result as JSON. It is an inventory aid: it finds
names with pattern matching and does not validate the query. Read any query
it marks `parse: "partial"` by hand.

## Shapes seen in Datadog's prebuilt dashboards

Found by scanning the 528 dashboards in `DataDog/integrations-core`
(2026-12-07). The reader script handles each one.

| Shape | Example | Meaning |
|---|---|---|
| metric query with no aggregator | `system.cpu.idle{$host}` | Datadog applies `avg` |
| several queries in one legacy `q` | `a{$scope}, b{$scope}, c{$scope}` | one series per query, same panel |
| value-filtered distribution count | `count(v: v>=0):data_streams.latency{…}` | count of points matching the filter; no SigNoz equivalent (unsupported unless the filter is always true, then a plain count) |
| calendar rollup | `.rollup(sum, daily)`, `.rollup(sum, monthly)` | one point per calendar day or month: SigNoz `stepInterval` 86400 is a fixed 24 h, not a calendar month (approximate) |
| boolean scope | `{(a IN ("x y","z")) AND NOT b:c AND $team}` | translate as a filter expression; quoted values with spaces stay quoted |
| `group_by` as a list of strings | `"group_by": ["@reason"]` | bare facet names |
| `group_by` as an object | `"group_by": {"fields": ["@reason"], "limit": 10, "sort": {…}}` | newest export shape |
| free template variable (no `prefix`) | `{"name": "scope"}` used as `{$scope}` | Inspect saved selections and actual uses. If the scope is unknown, keep the dashboard in preview. |

