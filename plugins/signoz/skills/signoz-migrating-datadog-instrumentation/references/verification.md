# Prove the path works

## Contents

- [Check the diff](#1-check-the-diff-before-rollout)
- [Verify the rollout](#2-verify-the-rollout-with-real-authorized-reads)
- [Decide whether to continue](#3-decide-whether-to-continue)

## 1. Check the diff before rollout

- Inspect the effective change after environment, Helm, Operator or Terraform
  overrides. Use existing project tests, formatters, compile checks and
  offline rendering where available. For a Collector use the deployed
  distribution and version with the actual configuration.
  Some components contact external APIs or cloud metadata even on `validate`.
  For an offline check, replace those dependencies with local stand-ins
  and identify what remains untested. Avoid starting a live exporter to
  check syntax.

  ```sh
  "$COLLECTOR" --version
  "$COLLECTOR" components
  "$COLLECTOR" validate --config="$COLLECTOR_CONFIG"
  ```

- Exercise representative synthetic requests, errors, metric increments
  and log lines using isolated local sinks with fake credentials. Disable
  external destinations and bind test listeners to loopback. Check one copy
  on each intended route, unchanged control traffic and no unapproved signals.
  Send a distinct out-of-scope event. Wait for each signal and the full
  retry and flush allowance before judging loss or duplication. Prove the
  out-of-scope event reached the control and never entered the new path.
- If the workload already masks or excludes data, verify those rules on
  matching inputs, including parse failures. Otherwise preserve the original
  values. Test disconnect, retry, queue pressure, restart and shutdown.
  Verify the rollback with the same inputs. Stop test processes and remove
  temporary data. Report skipped checks and why.

## 2. Verify the rollout with real, authorized reads

After project checks and rollout approval use the owning deployment process.
Verify the active revision and routing including injected settings. Confirm
normal workload health and retention of the Datadog control. Check receiver
acceptance, drops, queues and OTLP partial-success responses. Any rejected
spans, data points or log records in scope hold that signal even when sent
counters rise and failures stay at zero. For suspected throttling, use
`signoz_list_ingestion_limits` if available with the known public key UUID
only. Compare usage and threshold for the same signal and window. Missing
usage is unknown. Never fetch the credential or change limits to pass a test.
Verify scoped records or aggregates independently in both backends.

1. If available, use `signoz_get_org_overview` once for the workspace's
   latest observations per signal. Reuse a current result. Treat an absent
   time as unknown. Other services can explain a recent timestamp.
   Select a closed post-deployment UTC window with known traffic, allowing
   for batch, flush and indexing delay. Use `signoz_get_field_keys` then
   `signoz_get_field_values` per signal and metric in the appropriate context.
   Narrow incomplete results. Metadata can outlive the rollout. Filter actual
   queries by verified workload, environment and canary identity. Use host
   and instance selectors for infrastructure. Record counts by required group.
   Check Datadog tags and attributes separately per signal. For example,
   test `version:r5` on logs, `@version:r5` on spans and the metric's actual
   version tag against `service.version`. Preserve all selectors and values.
   For missing recent spans try Datadog Live Search immediately if the same
   window fits in the last 15 minutes. Check the effective bounds. Keep live
   arrival separate from indexed coverage. Mark unavailable reads unverified.
2. For traces read `signoz://traces/query-builder-guide`. Use
   `signoz_aggregate_traces` for requests with the scope and
   `(isEntryPoint = true OR isRoot = true)`, errors and duration by operation.
   Check a permitted mixed trace for parentage and log correlation.
   After an SDK swap, compare the operation and resource names Datadog
   receives against the control. The Agent or Datadog exporter can remap them
   even when OTel span names match. Recheck monitors and dashboards that
   filter on them.
3. For metrics read `signoz://metrics-aggregation-guide`. Inspect type, unit,
   temporality and monotonicity with `signoz_list_metrics`. Use
   `signoz_query_metrics` for the selected series, interval and group values.
   Compare against the known input and units. For cumulative counters, check
   how the Agent or Datadog exporter handles the first point and compare
   increases over several intervals, including a reset.
   For infrastructure join host aliases via inventory, instance ID or node UID
   in the same environment. Find overlapping heartbeat buckets on both sides.
   If quiet, search bounded older windows and confirm overlap at the actual
   step. Keep unmatched groups and the original window in the result. Older
   activity alone cannot verify a rollout.
4. For logs read `signoz://logs/query-builder-guide`. Use `signoz_aggregate_logs`
   by source and severity. Check exclusions, scope and a bounded, authorized
   correlation example. Do not fetch raw events to prove a count.
5. If guides are unavailable, use tool descriptions and simple verified
   aggregates. Follow returned paging, narrow caps and mark partial results.
   Retry only the unsettled reads in the same closed window. Use the agreed
   delay budget or, by default, read now and at 30, 90, 210 and 300 seconds
   after close. Skip elapsed attempts and respect rate limits. Stop each
   read on settlement, rejection, denial or deadline. Never resend traffic.
   At timeout, pending indexing means delivery is unverified. Record a delay
   breach separately. Require a complete, settled backend read to declare a
   missing group or measured zero.
6. Check the producer, listener, protocol, processors, export response,
   destination and filters. After an approved fix, verify fresh traffic in
   a new post-fix window. The old window only tests the old revision.

## 3. Decide whether to continue

For a tracer swap compare the canary to the original replicas in Datadog
under comparable traffic, normalizing by independent request counts. Then
isolate the same canary on both backends and compare each exported signal.
Keep the two results separate. If the canary cannot be isolated, report
the missing selector and leave that comparison unverified.

Check against the agreed volume, cost, cardinality, delay, error and privacy
limits. On a breach isolate unsafe egress, restore the prior revision through
the approved rollback path and verify the control. Report any pending undo.
For cross-platform comparison and resource cutover use
`signoz-migrating-from-datadog`. Recheck every downstream dependency when
a bridge, sampler, destination or naming convention changes.
