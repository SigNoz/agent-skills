# Datadog widget → SigNoz panel

## Contents

- [Choosing the panel](#choosing-the-panel)
- [Timeseries: line, area, bars](#timeseries-line-area-bars)
- [Query value → Number](#query-value--number)
- [Top list → Top List](#top-list--top-list)
- [Query table → Table](#query-table--table)
- [Sunburst, treemap, pie → Pie](#sunburst-treemap-pie--pie)
- [Distribution → Histogram, Heatmap → Heatmap](#distribution--histogram-heatmap--heatmap)
- [Change → Table](#change--table)
- [Log and trace lists → List](#log-and-trace-lists--list)
- [Notes, free text, images → Text](#notes-free-text-images--text)
- [Groups → sections](#groups--sections)
- [Layout](#layout)
- [Template variables](#template-variables)
- [Per-widget time](#per-widget-time)
- [Units](#units)
- [What counts against the grade](#what-counts-against-the-grade)
- [Not yet verified](#not-yet-verified)
- [Step interval for rates and counts of sparse events](#step-interval-for-rates-and-counts-of-sparse-events)

For every Datadog widget type: which SigNoz panel replaces it, which options
carry over, which change meaning, and which are lost.

The SigNoz option names below come from the `signoz_create_dashboard` JSON
Schema. That schema and `signoz://dashboard/widgets-examples` are
authoritative; if they disagree with this file, follow them.

## Choosing the panel

| Datadog widget `type` | SigNoz plugin `kind` | Query `kind` | Result |
|---|---|---|---|
| `timeseries`, all requests `display_type: line` | `signoz/TimeSeriesPanel` | `time_series` | translate |
| `timeseries`, `display_type: area` | `signoz/AreaChartPanel` | `time_series` | translate |
| `timeseries`, `display_type: bars` | `signoz/BarChartPanel` | `time_series` | translate |
| `query_value` without grouping | `signoz/NumberPanel` | `scalar` | translate |
| `query_value` with grouping | `signoz/TopListPanel` when supported | `scalar` | [approximate or hold](#query-value--number) |
| `toplist` | `signoz/TopListPanel` | `scalar` | translate |
| `bar_chart` (categorical bars, `response_format: scalar`) | `signoz/TopListPanel` | `scalar` | translate, approximate: horizontal bars per group; SigNoz `BarChartPanel` is over time, not by category |
| `query_table` | `signoz/TablePanel` | `scalar` | translate |
| `sunburst`, `treemap` (one group-by level) | `signoz/PieChartPanel` | `scalar` | translate, approximate |
| `distribution` | `signoz/HistogramPanel` | `time_series` | translate, approximate |
| `heatmap` | `signoz/HeatmapPanel` | `heatmap` | translate, metrics only |
| `scatterplot` | `signoz/ScatterPlotPanel` | `scalar` | translate |
| `geomap` | `signoz/GeoMapPanel` | `scalar` | translate if location keys exist |
| `change` | `signoz/TablePanel` | `scalar` | translate, approximate |
| `list_stream`, `log_stream` (logs or spans) | `signoz/ListPanel` | `raw` | translate |
| `note`, `free_text` | `signoz/TextPanel` | none (`queries: []`) | convert |
| `image`, `iframe` | `signoz/TextPanel` with a Markdown link | none | convert, embed lost |
| `group` | a layout section (one `Grid`) | | structure |
| `powerpack` | expand its widgets if the export includes them | | else unsupported |
| `split_group` | one panel per source graph, filtered by a variable | | approximate |
| `alert_graph`, `alert_value`, `manage_status`, `check_status` | none | | unsupported; point at the migrated alert rule |
| `slo`, `slo_list` | none | | unsupported |
| `hostmap`, `servicemap`, `topology_map`, `trace_service` | none | | unsupported as panels; covered by Infrastructure Monitoring, Service Map, and Services pages |
| `event_stream`, `event_timeline` | none | | unsupported (no events signal) |
| `funnel`, `sankey`, `run_workflow`, `wildcard`, `list_stream` over RUM / events / audit | none | | unsupported |
| `flame_graph` (profiling), `cloud_cost_summary` | none | | unsupported (no profiling or cloud cost data) |

A widget is also unsupported, whatever its type, when every request uses a
data source SigNoz does not store (`rum`, `events`, `process`, `network`,
`ci_pipelines`, `security_signals`, `profiles`, `cloud_cost`, `slo`).

## Timeseries: line, area, bars

Datadog keeps all three under one widget type and sets `display_type` per
request. SigNoz has three separate panel kinds with different options. This is
where most visual differences come from.

### Stacking

| Datadog | What Datadog draws | SigNoz | Setting |
|---|---|---|---|
| `display_type: line` | overlaid lines, never stacked | TimeSeriesPanel | no stacking option exists |
| `display_type: area` | areas stacked on top of each other | AreaChartPanel | `visualization.stack: "normal"` |
| `display_type: bars` | bars stacked on top of each other | BarChartPanel | `visualization.stackedBarChart: true` |

Details:

- A SigNoz area chart defaults to `stack: "none"` (overlapping). A SigNoz bar
  chart defaults to unstacked. Set the stacking explicitly or a Datadog
  stacked chart turns into an overlapping one and the top edge no longer
  reads as the total.
- Only the area chart supports percent stacking (`stack: "percent"`). The bar
  chart is stacked or not. Datadog has no percent-stack switch on timeseries;
  authors build it with a formula (`a / (a + b) * 100`). Keep the formula.
- Stack only quantities that add up: counts, bytes, rates of events. If the
  Datadog widget stacks a percentile, an average, or a ratio (it happens
  whenever someone picks bars for latency), translate it but tell the user the
  stacked total is meaningless and offer a TimeSeriesPanel.
- Stacking is across the series of the whole panel. Datadog stacks the series
  of one request and overlays separate requests. A Datadog widget with two
  area requests therefore shows two stacks; SigNoz shows one. Note it.
- The TimeSeriesPanel can fill under a line
  (`chartAppearance.fillMode: "solid" | "gradient"`) but that is not
  stacking. Do not use it to imitate a stacked area.

### Mixed display types and two y-axes

Datadog allows a different `display_type` per request, and
`on_right_yaxis: true` to put a request on a second axis. A SigNoz panel has
one kind and one y-axis.

| Source | Translation |
|---|---|
| Bars plus an overlaid line (count plus rate, volume plus latency) | two panels side by side, or one panel using the type of the primary request; state which |
| `on_right_yaxis` because the units differ | two panels; one panel would flatten the smaller series |
| `on_right_yaxis` with the same unit | one panel |

Grade the widget approximate when it is split or a request is dropped.

### Options

| Datadog | SigNoz | Notes |
|---|---|---|
| `title` | `spec.display.name` | |
| widget description / note text | `spec.display.description` | |
| `yaxis.min`, `yaxis.max` | `axes.softMin`, `axes.softMax` | Soft bounds: data outside still extends the axis. Datadog bounds are hard. `"auto"` → omit. Apply any unit scaling to the bounds. |
| `yaxis.scale: log` | `axes.isLogScale: true` | `sqrt` and `pow` scales have no equivalent → linear |
| `yaxis.include_zero: true` | `axes.softMin: 0` | |
| `yaxis.label` | none | put it in the title or description |
| `markers[]` (`"y = 500"`, `display_type: "error dashed"`, `label`) | `thresholds[]` `{value, color, label, unit}` | Range markers (`"100 < y < 200"`) become two thresholds. Marker colour names map to a hex colour: error → red, warning → yellow, ok → green, info → blue. The schema describes thresholds as reference lines; the widget guide says SigNoz colours the label or tints the background rather than drawing a line. Check how the saved panel renders before promising a line. |
| `style.line_type: dashed` | `chartAppearance.lineStyle: "dashed"` | `dotted` → `dashed` |
| `style.line_width` | none | cosmetic loss |
| `style.palette`, per-series colour overrides | `legend.customColors` keyed by series label | Only for explicit per-series colours and a small, fixed set of series. Named palettes have no equivalent. |
| `show_legend`, `legend_layout` | `legend.position: "bottom" \| "right"` | A legend cannot be hidden; `vertical` → `right`, otherwise `bottom` |
| `legend_columns` (avg, min, max, value, sum) | none | cosmetic loss |
| formula or query `alias` | query or formula `legend` | With a group-by, use `{{key}}` placeholders that match the resolved group-by keys |
| `.fill(zero)`, `default_zero()` | `visualization.fillSpans: true` or the `fillzero` function | |
| `.fill(linear)`, `.fill(last)` | `chartAppearance.spanGaps` | display-only: lines connect across gaps |
| `.fill(null)` | `spanGaps: {fillOnlyBelow: true, fillLessThan: "<step>"}` | keeps gaps visible |
| unit: `custom_unit`, `number_format.unit` | `formatting.unit` | see Units below |
| `precision` | `formatting.decimalPrecision` (`"0"`–`"4"`, `"full"`) | |
| `time.live_span` | `visualization.timePreference` | see Per-widget time below |
| `custom_links[]` | panel `spec.links[]` `{name, url, targetBlank, renderVariables}` | Datadog template syntax in the URL (`{{host}}`, `{{$var}}`) does not carry over; rewrite or drop |
| `events[]` (event overlay) | none | unsupported; note it |
| line interpolation | `chartAppearance.lineInterpolation` | SigNoz default is `spline`; Datadog draws straight segments. Set `"linear"` for a like-for-like look. |

Bar charts take `axes`, `formatting`, `legend`, `thresholds`, and
`visualization` only. They have no `chartAppearance`, so line style and
interpolation do not apply.

## Query value → Number

| Datadog | SigNoz | Notes |
|---|---|---|
| `requests[0]` query + `aggregator` | scalar query with `reduceTo` | `avg`, `last`, `max`, `min`, `sum` map by name. `sum` is a total only with `timeAggregation: increase`. |
| `conditional_formats[]` `{comparator, value, palette}` | `thresholds[]` `{operator, value, color, format}` | `>` → `above`, `>=` → `above_or_equal`, `<` → `below`, `<=` → `below_or_equal`. `white_on_red` → red with `format: "background"`; `red_on_white` → red with `format: "text"`; likewise yellow and green. `custom_bg` / `custom_text` carry their hex colour. |
| overlapping conditional formats | keep the source order | check which rule wins in the rendered panel |
| `precision` | `formatting.decimalPrecision` | |
| `custom_unit`, `autoscale` | `formatting.unit` | SigNoz scales automatically for known units |
| `timeseries_background` (sparkline) | none | cosmetic loss |
| `text_align` | none | cosmetic loss |
| a query with a group-by | Top List when supported | Keep the grouping and report the display change as approximate. Hold the widget if no supported panel preserves the required groups. |

## Top list → Top List

| Datadog | SigNoz | Notes |
|---|---|---|
| query with `by {tag}` | scalar query with `groupBy` | at least one group-by is required |
| formula `limit: {count, order}`, request `sort: {count, order_by[].order}`, or `top(q, N, …)` | `limit: N`, `order` by the value, or by the group key when `order_by[].type` is `group` | `order: asc` gives the bottom N |
| `aggregator` | `reduceTo` | |
| `style.display.type: stacked` | none | The panel ranks one value column; extra queries are ignored. Use a Table for several values. |
| `style.scaling: relative \| absolute` | `appearance.showShare` | `showShare` only for values that add up, never avg / min / max / percentiles |
| `conditional_formats` | `thresholds` | as for Number |
| | `appearance.barColor` | required field; choose a neutral hex colour |
| | `appearance.showRank` | optional |

PromQL queries are rejected by this panel.

## Query table → Table

| Datadog | SigNoz | Notes |
|---|---|---|
| each query / formula | one value column | Several aggregations in one builder query, or several queries in a CompositeQuery. Every query must use the same group-by keys; SigNoz joins rows on them. |
| formula `alias` | aggregation `alias` | The alias is the display label. |
| `conditional_formats` per formula | `thresholds[]` with `columnName` | `columnName` is the query name (`A`), or `A.count()` when a query has several aggregations |
| `cell_display_mode: bar` | none | cosmetic loss |
| per-column unit | `formatting.columnUnits` | check the key format against `widgets-examples` before saving |
| `sort`, `limit` | `order`, `limit` | |
| `has_search_bar` | none | |
| different group-bys per query | none | unsupported in one table; split into tables |

PromQL queries are rejected by this panel.

## Sunburst, treemap, pie → Pie

A Pie panel shows one group-by level and has no configuration beyond legend
and unit. A two-level sunburst (`by {service, resource}`) becomes a pie with
combined labels (`{{service.name}} - {{name}}`) or a table. A treemap's
size-and-colour encoding is reduced to size only. Grade approximate.
`hide_total` and the centre total have no equivalent.

## Distribution → Histogram, Heatmap → Heatmap

| Datadog | SigNoz | Notes |
|---|---|---|
| `distribution` of a metric | HistogramPanel, `time_series` query, `histogramBuckets.bucketCount` / `bucketWidth` | SigNoz buckets the returned series values. Datadog draws the distribution of the underlying points. Shapes are comparable, not identical. |
| `distribution` with `request_type: "histogram"` and query `histogram:<metric>{...}` (the current Datadog form) | as above; `histogram:` is not a space aggregator, it means "all points of the metric". For a SigNoz histogram metric, query its buckets or `.sum`/`.count` as the translation skill decides | Datadog draws the metric's own value distribution |
| `distribution` over several series | `histogramBuckets.mergeAllActiveQueries: true` | one combined histogram |
| `distribution` percentile markers | none | |
| `heatmap` of a distribution or histogram metric | HeatmapPanel on the `<name>.bucket` histogram; the UI saves `spaceAggregation: count` | A histogram metric draws its own buckets; do not set `bucketOptions`. |
| `heatmap` of a gauge across hosts | HeatmapPanel with `bucketOptions` (linear needs `maxValue`) | counts series per value band |
| `heatmap` of logs or spans | none | the panel is metrics-only → unsupported, or use a percentile timeseries |
| `yaxis.scale` | `axes.y.scale`: `auto`, `linear`, `log`, `symlog` | |
| exponential histogram source | none | unsupported |

Heatmap queries reject `functions` and `having`, and draw one enabled query.

## Change → Table

Datadog's change widget compares a value with the same value an hour, day,
week, or month earlier. Build a table from one CompositeQuery:

- `A`: the query, `reduceTo` matching the widget.
- `B`: the same query with the `timeshift` function (3600, 86400, 604800).
- `F1`: `A - B` for `change_type: absolute`, or `(A - B) / B * 100` for
  `relative`.

`order_by: change` → order by `F1`. `increase_good` colouring → thresholds on
the `F1` column (above 0 green or red). Grade approximate.

## Log and trace lists → List

| Datadog | SigNoz | Notes |
|---|---|---|
| `list_stream` with `data_source: logs_stream`, or `log_stream` | ListPanel, `raw` query, `signal: logs` | filter from `query_string` / `query` |
| `list_stream` with `trace_stream` / spans | ListPanel, `raw` query, `signal: traces` | |
| `columns[]` | `selectFields` on both the panel and the query | resolve each column; drop unknown columns and note them |
| `sort` | `order` | logs: timestamp desc, then id desc |
| `indexes` | none | drop |
| `message_display`, `show_date_column` | none | |
| pattern or transaction views, RUM / event / audit streams | none | unsupported |

List panels accept only builder queries.

## Notes, free text, images → Text

| Datadog | SigNoz | Notes |
|---|---|---|
| `note.content` (Markdown) | `text`, `mode: "markdown"` | Datadog template variables in the text (`{{var.value}}`) are not rendered; replace with plain text |
| `background_color` | `presentation.background` (hex) | named colours → hex |
| `text_align`, `vertical_align` | `presentation.textAlign`, `presentation.verticalAlign` | |
| `font_size`, `show_tick`, `tick_pos`, `has_padding` | none | |
| `free_text.text` | `text` as a Markdown heading | |
| `image.url` | `text: "![title](url)"` | renders only if the workspace allows external images; otherwise a link |
| `iframe.url` | `text: "[Open](url)"` | embed lost |

Text panels take `queries: []`. Do not dry-run them.

## Groups → sections

Each Datadog `group` widget becomes one `Grid` entry in `spec.layouts` with
`display.title` set to the group title. Its child widgets become that grid's
items. Top-level widgets outside any group go into a first, untitled grid, or
into the grid they sit closest to.

- `display.collapse.open: false` reproduces a collapsed group.
- Group `background_color` and banner images have no equivalent.
- Nested groups are flattened into the parent section.
- A `Grid` has a `repeatVariable` field. It may reproduce Datadog's
  `split_group` (one copy per tag value); this has not been tried. Verify
  before relying on it.

## Layout

Both products use a 12-column grid, so `x` and `width` carry over for
`layout_type: ordered`.

- Do not copy `y` and `height`. Datadog rows are shorter than SigNoz rows and
  group children use coordinates relative to the group. Sort widgets by
  `(y, x)`, pack them into rows, and give each a height from the SigNoz
  guide: Number 2–3, Timeseries / Area / Bar 6–8, Pie 5–6, Table 6–10,
  List 8–12, Text sized to its content.
- Widgets in one Datadog row get the same height.
- `reflow_type: auto` dashboards may carry no `layout` on widgets. Place them
  in source order, two per row (`width: 6`), full width for tables and lists.
- `layout_type: free` (legacy screenboards) uses pixel-like units that do not
  map to a grid. Sort by `(y, x)` and repack; do not scale.
- Each panel id appears in exactly one grid item, and no two items overlap.

## Template variables

| Datadog `template_variables[]` | SigNoz variable | Notes |
|---|---|---|
| `name` | `spec.name` | queries reference `$name` |
| `prefix` (the tag key) | `signoz/DynamicVariable` `{name: <resolved key>, signal}` | Resolve the prefix like any tag. Set `signal` to the signal most panels use, or `all`. |
| `available_values` | `signoz/CustomVariable` `customValue: "a,b,c"` | when the author restricted the list |
| `default: "*"`, `defaults: ["*"]` | `allowMultiple: true`, `allowAllValue: true` | ALL means no filter |
| `defaults: ["prod"]` | `defaultValue` | translate the value to the SigNoz spelling |
| absent or null `prefix` (free `key:value` variable) | no direct fixed-key equivalent | Check actual keys and saved selections. Verify a replacement with the owner or hold the affected panels. |
| `template_variable_presets` (saved views) | none | unsupported; list them in the report |

Wire a variable into exactly the panels whose Datadog queries referenced it,
with `<resolved key> IN $name`. One Datadog variable can need different keys
on different signals (`service.name` on traces, `service_name` on a
Prometheus metric). Check each panel separately. If a required variable key
cannot be resolved for its metric, block that panel and report the missing
mapping. Never omit the variable to make the panel return unfiltered data.

**Different keys, different values.** If the panels use different keys and
those keys hold different values, a `DynamicVariable` can't list them all,
because it reads one key. For example, statsd metrics might use `service =
cart` while OTLP metrics use `service.name = cart-svc`. Datadog's
`$service` lists the union, because the exporter writes both under one tag.
Keep that behavior:

- Keep **one** variable and wire every panel the source wired, each with its
  own key (`service IN $service` on one, `service.name IN $service` on the
  other). Don't drop the filter from a panel because the value sets differ.
  Dropping it changes what the dashboard shows when someone picks a value.
- Source the values with a `signoz/QueryVariable` that returns the union of
  distinct values from each key:

  ```sql
  SELECT DISTINCT v FROM (
    SELECT JSONExtractString(labels, 'service') AS v
    FROM signoz_metrics.distributed_time_series_v4_1day
    WHERE metric_name IN ('<statsd metric 1>', '<statsd metric 2>')
    UNION ALL
    SELECT JSONExtractString(labels, 'service.name') AS v
    FROM signoz_metrics.distributed_time_series_v4_1day
    WHERE metric_name = '<OTLP metric>'
  ) WHERE v != '' ORDER BY v
  ```

  Run it once (`signoz_execute_builder_query`, ClickHouse SQL) and check that
  it returns both value sets before saving.
- For a wildcard default, allow multiple values and the All option with no
  fixed selection. The dashboard expands All on a query variable to the
  current list of values. A fixed list would omit new services. Test the
  panel filters with the full array, then with one value from each key.
  For example, All sends `["cart", "cart-svc"]` for the two values above.
  Verify the expected groups appear and the other group disappears on
  each narrow selection. The special `__all__` value in a builder filter
  applies only to dynamic variables.
- Only if the user prefers, use two variables instead (one per key). Say in
  the preview which option you chose.

## Per-widget time

Datadog `time.live_span` pins a widget to its own window.

| `live_span` | `visualization.timePreference` |
|---|---|
| absent, or `global` | `global_time` |
| `5m` | `last_5_min` |
| `15m` | `last_15_min` |
| `30m` | `last_30_min` |
| `1h` | `last_1_hr` |
| `4h` | `last_6_hr` (nearest; note it) |
| `1d` | `last_1_day` |
| `2d` | `last_3_days` (nearest; note it) |
| `1w` | `last_1_week` |
| `1mo` | `last_1_month` |
| `1m`, `10m`, `3mo`, `6mo`, `1y`, `week_to_date`, `month_to_date`, fixed ranges | nearest value, or `global_time`; note it |

The dashboard's own default time range and refresh interval are stored by
SigNoz but not applied by the UI. Mention the Datadog default in the handoff.

## Units

| Datadog unit | SigNoz `formatting.unit` |
|---|---|
| `byte` | `By` |
| `millisecond` | `ms` |
| `second` | `s` |
| `nanosecond` | `ns` |
| `percent` (0–100) | `percent` |
| fraction shown as percent (0–1) | `percentunit` |
| count, or none | leave empty |

For any other unit, look up the SigNoz unit id in an existing dashboard
(`signoz_get_dashboard`) or leave the unit empty and name the Datadog unit in
the report. When the translation rescaled the values (`A * 100`,
nanoseconds), choose the unit for the SigNoz values, not the Datadog ones.

## What counts against the grade

A widget's grade is the worst grade among its queries, then lowered once more
to `approximate` if the panel type changed what the picture means (stacking
lost, widget split in two, dual axis flattened, sunburst level merged).

Cosmetic losses (palette, line width, legend columns, sparkline, text
alignment) are listed in the report but do not lower the grade.

## Not yet verified

These rows are best knowledge, not confirmed against a live Datadog account
or a rendered SigNoz panel. Confirm before treating them as rules:

- Whether Datadog stacks separate `area` / `bars` requests into one stack or
  keeps one stack per request.
- How SigNoz renders timeseries thresholds (line vs label and tint).
- The `formatting.columnUnits` key when an aggregation has an alias.
- Whether `Grid.repeatVariable` reproduces `split_group`.
- SigNoz unit ids beyond the six listed.

## Step interval for rates and counts of sparse events

SigNoz picks the step from the time range (5 s for 15 minutes). When events
arrive less often than the step (spans or logs every 10 s), every other step
is empty and the rest show double the rate: the chart spikes and its average
over the visible points is wrong. Datadog's trace and log metrics are rolled
up at 10 s or more, so they look smooth. For `rate()` / `count()` panels on
spans and logs, set `stepInterval: 60` (or the Datadog `.rollup()` interval
when the widget has one) and say so in the report.

