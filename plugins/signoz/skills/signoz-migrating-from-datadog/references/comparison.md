# Compare like populations

1. Freeze the test before declaring success.

   Record both queries with their actual filters and values, the deployment
   revision, a closed UTC interval after rollout, step, delay allowance,
   cohort, sampling and grouping. Use the [backend checks](backend-checks.md)
   immediately for live evidence, then retry pending reads until settled.
   Match source event time, inclusion filters, denominator, aggregation order,
   rollup, fill and bucket boundaries. Include normal traffic, peaks and known
   failures over a representative business cycle agreed with the owner. A
   smoke test checks arrival only.

   - For a tracer swap compare Datadog control and canary by deployment label.
     Match app version, routes, response mix, load and sampling. Normalize by
     an independent request or instance count. Investigate changes in span
     coverage, propagation or derived metrics on the new instrumentation path.
   - Compare only the same canary on Datadog and SigNoz. Check for different
     processing, indexing, delay and sampling after the split. For an unchanged
     SDK and Collector with a new exporter, also check the original route's
     health against its baseline.

   If cohorts cannot be isolated or differ materially, use an approved
   isolated replay or mark that comparison unverified. Never pool the cohorts.

2. Identify data in the intended SigNoz workspace.

   Without a SigNoz connection, mark target checks unverified and continue
   source checks. Report the access gap once. Offer `signoz-mcp-setup`
   outside read-only runs. Never change setup during verification.

   Reuse or fetch a current `signoz_get_org_overview` when available.
   Another service can keep every signal fresh. Missing timestamps are
   unknown. Run scoped checks even if the overview is unavailable.
   Use `signoz_get_field_keys` then `signoz_get_field_values` in each signal,
   field context and metric. Narrow incomplete results. Verify actual key/value
   combinations with fresh scoped queries. Check service, environment,
   instance or host and rollout identity together. For a host metric, use the
   host-to-workload inventory if there is no service label. A matching name,
   retained metadata or `signoz_list_services` alone cannot prove ingestion.

3. Run the source query in Datadog or use a matching, timestamped extract.
   Check [field context and retention](backend-checks.md#2-query-the-right-population) per signal.
   For Datadog expressions use
   `signoz-translating-datadog-queries` with the coordinated in-memory
   mapping. Run the result here with the fixed window, groups and step.
   Use `signoz-generating-queries` only for native checks with SigNoz MCP.
   For traces read `signoz://traces/query-builder-guide`, for logs
   `signoz://logs/query-builder-guide` and for metrics
   `signoz://metrics-aggregation-guide`. For formulas read
   `signoz://query-builder/examples`. If unavailable, use the current tool
   descriptions and tested simple aggregates. Hold unsupported expressions.

   - Traces. Use `signoz_aggregate_traces` with the scope and
     `(isEntryPoint = true OR isRoot = true)` for service requests. Compare the
     actual source operation, resource or route, errors by the same definition,
     error fraction and p95 in one unit. Verify a permitted trace across an
     upstream and downstream hop. Count requests separately from all spans.
     [Datadog trace metrics](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/)
     can include traffic lost to downstream sampling. Check SDK, Agent and
     Collector sampling points before comparing. Do not scale percentiles.
   - Metrics. Use `signoz_list_metrics` for type, unit, temporality and
     monotonicity, then `signoz_query_metrics`. Compare increments or rates
     over equal steps with reset handling, gauges at matched times and
     histogram quantiles over matching buckets. Never average host p95s.
     Validate a derived metric's producer and tags. A similar name with the
     wrong unit, population or aggregation stays blocked.
   - Logs. Use `signoz_aggregate_logs` for rates by severity and source,
     parse failures and missing fields. Match index, exclusions, sampling and
     multiline behavior. Verify a permitted correlation with the trace from
     the same request, existing masking rules and one copy per destination.
   - Use `signoz_execute_builder_query` for final expressions the dedicated
     tools cannot express. Replay saved panel variables, view filters and
     rule queries including representative non-default values. Check totals
     and every required group. Partition capped results or mark them partial.

4. Decide for each dependency and time bucket.

   Record each group's values, limit and status. Compute a signed difference
   only for two observed values. A missing series has no delta or percentage.
   For positive source counts use `100 * (target - source) / source`.
   For a measured source zero compare absolute counts. Use agreed percentage
   points for fractions. Distinguish delays, approximations, partial reads,
   failures and unverified checks. Check for duplicates and missing groups
   on both sides. Two empty queries cannot prove parity.

   For several numeric checks use the [group comparison](coverage.md) with
   a fixed plan. Keep separate counts for definitions read back, numeric
   checks within limits and verified delivery. Omit a combined score.

   Use the owner's limits. For example, a count of 990 against 1,000 (−1%)
   passes a 2% budget. Still hold checkout if a required region has 10 on
   the source and none on the target. Quantify the gap and check filters,
   sampling, processors and export errors before changing thresholds.

5. Recheck each affected dependency after a fix. Record cost and cardinality
   changes, exporter retries or drops, ingest lag and workload regressions.
   For pending checks retain both queries or the exact missing parameters,
   filters, window and units for retry. Unverified comparisons block the
   affected handover. Follow [handover](handover.md) for alert tests.
