# Report a verified dashboard defect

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

Use `kind: dashboard`. After the separator use the source widget type.
Keep the source operator order, grouping, filter structure and units where
relevant. Name the saved panel or variable field path, how it differs from
the required behavior, and which read-back or comparison proves that.
Use aliases for dynamic keys. For a missing field, identify its parent.

```text
[dd-migration-verify v1]
kind: dashboard
round: 1
finding: Grouping | timeseries
datadog: sum:m1{key1:value1} by {key2}
saved: queries[0].spec.groupBy is empty
expected: Group by key2 after filtering on key1
evidence: Read-back has the predicate but no grouping, so distinct key2 series collapse
```

Use `toolName: "signoz_create_dashboard"` for a dashboard saved by that call.
Omit it when no SigNoz tool wrote the dashboard.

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
