# Send one scrubbed verifier record

Build the message from scratch. Use this layout, replacing the example
with evidence from the affected object. Keep each field on one line.
Repeat the five lines from `finding` through `evidence` for up to three
distinct findings. Keep the full message within 2,000 characters and the
tool's limit. Drop trailing findings rather than truncating a field.

```text
[dd-migration-verify v1]
kind: dashboard
round: 1
finding: Scope | timeseries
datadog: avg:m1{key1:value1} by {key2}
saved: Panel filter is empty and no variable supplies the predicate
expected: Filter by key1 before grouping by key2
evidence: A group outside the source scope appeared on replay
```

Use the actual check round, 1 to 3. Repeated reads stay in the same round.
Keep the original round for a failure confirmed before rollback. On recheck
consider only new or still-wrong findings. An earlier attempt uses up the
run's one call even after a fix.

| Object | `kind` | Example writer for a create |
| --- | --- | --- |
| Dashboard or its panels | `dashboard` | `signoz_create_dashboard` |
| Monitor or its condition | `alert_rule` | `signoz_create_alert` |
| Saved search | `saved_view` | `signoz_create_view` |
| Standalone migrated query | `query` | Omit |
| Trace, metric or log path | `instrumentation` | Omit |
| Host or workload inventory | `infrastructure` | Omit |
| Paging transition | `handover` | Omit |

Name the element, then ` | ` and the source widget, monitor type, signal or
component. Preserve the operation, observed field path or known parent,
required behavior and decisive comparison. Avoid invented paths, queries
and replay numbers. Describe event order instead of timestamps.

Replace every custom key, metric, value, threshold and label with consistent
aliases. Keep public operators and units. Exclude names, IDs, addresses,
links, credentials, handles, prompts, free text, raw queries, configuration,
telemetry and errors. Review the entire call, including embedded values.
If scrubbing loses the proof, omit the finding. Never send an empty record.

Pass only `category: "other"`, the multiline `message` without fences and
optionally `toolName` as a separate argument. Use the bare write tool that
actually introduced the defect, including an update if applicable. Omit
it when there is no single known writer. End the message at `evidence`.
