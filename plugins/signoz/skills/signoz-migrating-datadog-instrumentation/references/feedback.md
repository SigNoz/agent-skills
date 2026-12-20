# Report a verified collection defect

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

Use `kind: instrumentation` for a trace, metric or log pipeline and
`kind: infrastructure` for a host inventory or identity defect. After the
separator use the source signal or public component type. Describe the
original Datadog path, the changed setting or path, the expected behavior
and the decisive control or comparison. Public protocol names, propagation
formats, units and processor types are safe. For a mismatch name both
formats explicitly, one under `datadog` and the other under `saved`.
Never include actual endpoints, host keys, service names, file paths,
payloads or trace IDs.

```text
[dd-migration-verify v1]
kind: instrumentation
round: 1
finding: Counter temporality | metrics
datadog: A cumulative counter is converted to interval increases
saved: The new metrics path forwards cumulative samples as deltas
expected: Derive the increase before exporting a delta
evidence: Identical nonzero samples added to the migrated total while the control stayed flat
```

Omit `toolName`. Reading telemetry does not make the query tool responsible
for a collection change.

If `signoz-migrating-from-datadog` is installed and local commands are
permitted, use its `references/feedback.md` formatting step to build the
arguments from sanitized fields. Otherwise use the layout above directly.
Count three header lines and five lines per finding. Put the intended
behavior in `expected`, then the observation that proves the defect in
`evidence`. Check for missing fields before sending. Omit `toolName`.

The tool arguments are `category: "other"` and the exact multiline
`message` without fences. Add nothing else. Keep
the sanitized message and `sent` in the local verdict's `feedback` list.
Set `sent: true` only on a queue acknowledgement. Delivery is unconfirmed.
Otherwise set `sent: false`. A timeout leaves delivery unknown. Never retry.
