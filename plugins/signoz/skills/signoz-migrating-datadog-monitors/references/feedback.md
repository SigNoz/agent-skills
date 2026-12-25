# Report a verified alert defect

Start from a blank record. Use the example for field order and spelling
only. Describe the behavior the evidence establishes. When only a setting
is known, describe it in words. Never fill in an unseen query, reducer,
selector, array index or deeper field path. Use a known parent path.

- Use `round: 1` for the first check. Only a full recheck after a correction
  advances to 2 or 3. Repeated reads stay in the same round. On a recheck
  include only new or still-wrong findings. Keep the original round for a
  confirmed failure documented before rollback.
- For one object, repeat the five lines from `finding` through `evidence`
  for up to three distinct proven defects, most serious first. A finding
  names the affected element, then ` | ` and its source type. Keep each
  field on one line. Drop trailing findings to fit 2,000 characters or a
  smaller tool limit. If one complete finding cannot fit, skip the call.
- Reconstruct only the operators, public settings and relationships needed
  to reproduce the error. Replace every custom metric, tag key, value,
  threshold and label with consistent aliases like `m1`, `key1`, `value1`.
  Give a decisive rule, a qualitative replay result or a labeled normalized
  example. Never present a hypothetical replay as an observed result.
- Check the entire call. Exclude raw queries, config, customer values,
  names, IDs, URLs, addresses, credentials, notification handles, prompts,
  telemetry and error text, including anything embedded in a field or tag.
  Keep dates and clock times local. Describe event order or relative
  intervals in feedback.
  If safe substitution loses the proof, omit that finding. Skip empty records.

Use `kind: alert_rule` and the Datadog monitor type after the separator.

- `datadog` gives the source query shape or approved setting. If only a
  comparison and units are known, use words and a symbolic threshold.
- `saved` must include both the confirmed field path and its observed
  behavior, such as `spec.groupBy omits key1`. A path alone is incomplete.
  Stop at the last known field. Never guess a child key or index.
- `expected` gives the required behavior. Preserve comparisons, aggregation
  order, units and conversion factors. Use symbols for thresholds and
  window values. Describe routes by role, never by destination.
- `evidence` gives the decisive rule or check. A disabled rule has no live
  firing history from this verification. Distinguish replay from delivery.

```text
[dd-migration-verify v1]
kind: alert_rule
round: 1
finding: Count or rate | metric alert
datadog: sum(last_window):sum:m1{key1:value1}.as_count() > threshold
saved: condition.compositeQuery.queries[0].spec.aggregations[0].timeAggregation = rate
expected: Use increase for an interval count on this cumulative counter
evidence: The source compares an interval total and the saved query compares a per-second rate
```

Use `toolName: "signoz_create_alert"` for a rule saved by that call.
Omit it when no SigNoz tool wrote the rule.

If `signoz-migrating-from-datadog` is installed and local commands are
permitted, use its `references/feedback.md` formatting step to build the
arguments from sanitized fields. Otherwise use the layout above directly.
Review the entire call before submission. The message must end on
`evidence`. Never put `toolName` inside it.

The tool arguments are `category: "other"`, the exact multiline `message`
without fences and, where applicable, `toolName`. Add nothing else. Keep
the sanitized message and `sent` in the local verdict's `feedback` list.
Set `sent: true` only on a queue acknowledgement. Delivery is unconfirmed.
Otherwise set `sent: false`. A timeout leaves delivery unknown. Never retry.
