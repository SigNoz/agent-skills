# Verify a Datadog migration with backend reads

Use the existing approved connections. Run independent checks while others
are pending. Use aggregates for counts and actual records for correlation.
Skip live calls for offline tasks. Never deploy, resend traffic, change
retention or ask the user to run a query you can run.

## 1. Find comparable infrastructure

1. Start with every required host or node from the deployment, source
   groups and inventory. Use `search_datadog_hosts` if available. Inspect
   source metric tags and use `signoz_list_metrics`, `signoz_get_field_keys`
   and `signoz_get_field_values` on the target. Look for Agent and OTel
   names for the same producer. An empty current host list can hide older
   or OTLP-only series.
2. Query an expected heartbeat such as CPU utilization on each side, grouped
   by host or node and time. Use Datadog time series and `signoz_query_metrics`.
   Check for real samples before fill or interpolation. Paginate or partition
   capped sets. An inaccessible or partial listing leaves coverage unknown.
3. Join within the same environment and deployment using a stable identity
   such as cloud account, region and instance ID, or cluster and node UID.
   Resolve `host` to `host.name` through inventory or confirmed aliases valid
   at that time. Reject collisions, recycled names and conflicting IDs. Use
   the workload-to-node inventory when host data has no service tag.
4. Check the requested window first. Without one, start with a recent
   settled 15 minutes. For hosts without overlap, use a bounded coarse scan
   within permitted retention and query cost, for example hourly over the
   last day, then daily over a week. Intersect active buckets for each
   matched identity. Check shared buckets from newest to oldest at the
   actual comparison step. If the samples fall in different quarters of
   the same hour, keep looking for a common 15-minute bucket.
5. Keep the agreed window and required groups intact. Use an older match
   for discovery only. Without a fixed window, choose the latest common,
   representative post-rollout interval before comparing values. Requery
   both sides there. Keep unmatched, ambiguous and inactive hosts visible.
   Never pool different windows into a fleet result or trim the plan to
   the intersection. No overlap leaves the affected comparison unverified.

## 2. Query the right population

1. Pin the site, org, workspace, route revision, UTC start and end, step,
   service, environment, version and any run and cohort selectors. Keep
   control traffic separate. Record the effective predicates on each side.
2. Check recent spans immediately. If the indexed search is empty or short,
   try [Datadog Live Search](https://docs.datadoghq.com/tracing/trace_explorer/)
   over the same interval while it fits in the last 15 minutes. Use a
   supported read or the authorized Trace Explorer UI if needed. Verify
   the actual bounds, span type, sampling and completeness. If unavailable
   or clipped, keep the missing evidence open. Live spans can prove arrival.
   Never add them to historical counts or use them to prove that a retained
   query, dashboard or monitor works. If asked to verify a saved query,
   retrieve its definition with existing access before requesting an export.
3. Inspect keys and values separately for [spans](https://docs.datadoghq.com/tracing/trace_explorer/query_syntax/),
   [logs](https://docs.datadoghq.com/logs/explorer/search_syntax/) and each
   metric. Try the observed tag or attribute form, changing one key at a
   time. For example, a log tag may need `version:r5`, a span attribute
   `@version:r5` and a metric a `version:r5` tag inside its selector.
   Check `service.version` in the actual SigNoz field context. Match service,
   environment and custom run tags the same way. Keep the values and all
   other filters fixed. Confirm an included group and an excluded neighbor.
   A match after dropping a filter cannot establish equivalence.

## 3. Retry and confirm each signal

1. Read each required signal from both backends over the pinned interval.
   Check the [signal-specific queries](comparison.md) against known traffic.
   Compare entry requests separately from child spans, link allowed logs
   to the same trace and span, and compare the gauge value or counter
   increment per group. A pooled gauge can hide different cohorts. Check
   for duplicates and verify the control appears only where intended.
2. Check receiver and exporter errors, including OTLP partial success and
   rejected span, data point and log record counts. Any confirmed rejection
   in scope holds that signal even on HTTP 200 or gRPC OK with zero failed
   sends. Investigate it immediately. Collector counters, a successful
   write and workspace freshness alone cannot verify delivery.
   For suspected throttling use `signoz_list_ingestion_limits` if available
   with the public `keyId` from deployment metadata or the owner. Compare
   `metric` to `config` per signal and window (day or second). Logs and
   traces use bytes, metrics use data points. Missing usage or unavailable
   limits leave throttling unverified. A shared key's usage cannot identify
   the rejected workload. Never fetch secrets or adjust caps for a comparison.
3. Retry only reads still awaiting data. For a recent empty or short
   result check indexing and batch delay. Use the owner's delay budget.
   Otherwise read now, then at 30, 90, 210 and 300 seconds after the
   window closes. Skip elapsed attempts and honor Retry-After. Stop each
   read as soon as it settles, fails definitively, loses access or reaches
   its deadline. Keep the window and predicates fixed. Replace the prior
   result on retry. Never sum attempts or rerun settled checks just because
   another query is pending.
4. Record query mode, attempt times, first observation and completeness.
   At the deadline, report an indexing delay as unverified. Exceeding a
   latency budget can block handover without proving data loss. Only a
   settled, complete read can establish a missing group or measured zero.
   Leave capped or denied checks unverified with the next read and reason.
   After an approved fix, open a new batch and a fresh window containing
   traffic from the corrected revision. Keep the original failure as evidence.
