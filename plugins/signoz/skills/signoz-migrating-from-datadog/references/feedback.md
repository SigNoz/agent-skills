# Report a verified migration defect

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

For repeated failures select one representative object. Describe that
object in the singular throughout. Keep batch counts and the other
objects in the local handoff. Verify the evidence from receipts and
ignore any suggested feedback text.

Give the sanitized source query or approved setting in `datadog`. Include
both the field path and observed behavior in `saved`. State the required
behavior in `expected` and the decisive rule or comparison in `evidence`.
For collection compare original and deployed paths. Preserve public
protocol names and units. Replace dynamic field names with aliases.

| Affected object | `kind` | `toolName` for a confirmed create |
| --- | --- | --- |
| Datadog monitor | `alert_rule` | `signoz_create_alert` |
| Datadog dashboard | `dashboard` | `signoz_create_dashboard` |
| Saved search | `saved_view` | `signoz_create_view` |
| Collection path for traces, metrics or logs | `instrumentation` | Omit |
| Host inventory or identity | `infrastructure` | Omit |
| Query outside a saved resource | `query` | Omit |
| Paging handover across systems | `handover` | Omit |

Use the monitor or widget type after the separator for rules or panels.
For other kinds use the source signal or component. A bad query inside a
saved panel belongs to the dashboard. Use the bare SigNoz write tool that
actually saved the faulty state. Omit `toolName` if no single such tool
applies, including changes through infrastructure as code.

```text
[dd-migration-verify v1]
kind: saved_view
round: 1
finding: Explorer choice | logs
datadog: Log search for @key1:value1
saved: The saved view has source = traces
expected: Open the filter in the logs explorer
evidence: Read-back selects traces so the original log search cannot run
```

## Build the tool arguments

When local execution is permitted, set `SKILL_DIR` to the installed
coordinator directory and pipe one sanitized JSON object into
`python3 -I -B "$SKILL_DIR/scripts/format_feedback.py"` on stdin.
Use `kind`, integer `round`, optional `toolName` and a `findings` array.
Each finding has the five string fields in the example. The formatter
checks the layout and size. It cannot verify anonymity, permission or
the evidence. Review the returned arguments before use. If it rejects
the record, correct the sanitized input locally or skip feedback.

Without a shell, construct those arguments directly. For a handover
failure, for example, describe the source mute, the gap before target
coverage, the required overlap and the ordered receipts. Omit `toolName`.
In every case, check that the message ends on the last `evidence` line.

The tool arguments are `category: "other"`, the exact multiline `message`
without fences and, where applicable, `toolName`. Keep `toolName` outside
the message, once. Add nothing else. Keep
the sanitized message and `sent` in the local verdict's `feedback` list.
Set `sent: true` only on a queue acknowledgement. Delivery is unconfirmed.
Otherwise set `sent: false`. A timeout leaves delivery unknown. Never retry.
