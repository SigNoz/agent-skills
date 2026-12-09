---
name: signoz-migrating-datadog-monitors
description: "Recreate a Datadog monitor as a SigNoz alert rule: read the monitor JSON, work out what it evaluates (query, window, time aggregator, thresholds, multi-alert groups, no-data and re-notify options, message, @handles), translate the query against what the SigNoz workspace stores, map every option or report it as unsupported, dry-run the rule's queries, and create the rule enabled. Make sure to use this skill whenever the user says \"migrate this Datadog monitor\", \"convert my DD alert to SigNoz\", \"recreate this monitor as a SigNoz alert\", pastes or attaches a Datadog monitor JSON, shares a Datadog monitor URL or id, or asks what a Datadog monitor type (metric, query, log, APM, trace analytics, anomaly, change, composite, service check) or option (no data, evaluation delay, renotify, recovery threshold) becomes in SigNoz, even if they do not say \"migrate\".\n"
metadata:
  argument-hint: <Datadog monitor JSON file, monitor id, or URL>
---

# Migrate a Datadog monitor

One Datadog monitor in, one SigNoz alert rule out (created enabled by default),
plus a report that lists every source setting and what happened to it. A list of
monitors is handled one at a time with a combined preview.

## Prerequisites

- SigNoz MCP tools: `signoz_list_alert_rules`, `signoz_get_alert`,
  `signoz_create_alert`, `signoz_list_notification_channels`,
  `signoz_list_metrics`, `signoz_get_field_keys`, `signoz_get_field_values`,
  `signoz_execute_builder_query`. If the client defers tools, load the
  write, read-back, routing, and signal-specific discovery and execution tools
  together once the source is classified. Include any diagnostic tool the
  source already calls for, such as `signoz_search_logs` for a possible text
  fallback. Run `signoz-mcp-setup` if the tools are unavailable.
- The source monitor, by one of:
  - a Datadog MCP connection or API access, to read it by id; or
  - the JSON export (Datadog monitor → *Export*, or `GET /api/v1/monitor/<id>`).
- `signoz-translating-datadog-queries` for the query. This skill decides the
  rule; that skill decides the query.

## When to use

- Moving one Datadog monitor, or a short list of them, to SigNoz.
- Explaining what a Datadog monitor type or option becomes in SigNoz.

Do NOT use when:

- There is no Datadog source → `signoz-creating-alerts`.
- The task is a dashboard → `signoz-migrating-datadog-dashboards`.
- The task is explaining or debugging an existing SigNoz alert →
  `signoz-explaining-alerts`, `signoz-investigating-alerts`.

## What must not be guessed

| Input | If missing |
|---|---|
| The monitor JSON | ask for the export or the id; a monitor rebuilt from a description is a new alert, not a migration, and must be called that |
| A notification handle with no matching SigNoz channel | ask (Step 6); never create a channel unasked and never pick a near name |
| A name that resolves to several SigNoz candidates | show them and ask |
| A filter value not present in SigNoz | show the values and ask |
| Authorization to create | ask after the preview if the caller has not granted it |

## Workflow

**read → classify → translate query → map options → route → dry-run →
preview → create enabled → read back → report.**

Nothing is written to SigNoz before Step 9.

### Step 1: Get the source and keep it

Keep the raw monitor JSON unchanged. Every later step and the report refer
to it. Note the monitor `id`; it becomes the label `datadog_monitor_id`.

### Step 2: Read the monitor

For a local file, start with the reader. Run the command by itself, using
the path to the installed skill's script:

```
python3 -I scripts/read_datadog_monitor.py <monitor.json> [--id N]
```

The script needs only Python 3.7 or later and its standard library.

It prints the parsed query, the raw message and escalation text, the
original options including inactive values, and the other source fields.
Use that output for the audit. Open the source for fields missing from the
output and for anything under `unparsed`. If the reader cannot run or its
output is incomplete, use the export and the applicable grammar in
[`references/datadog-monitor-json.md`](references/datadog-monitor-json.md).

### Step 3: Classify

Read §1 of [`references/monitor-mapping.md`](references/monitor-mapping.md)
after parsing the monitor. For the unsupported branch, report the source
settings and stop target discovery. Scope any replacement query to a separate
request from the user. Open the mapping once and refer to the numbered
sections below for the source class and settings present.

| Class | Next |
|---|---|
| metric, trace metric, logs, traces, exceptions, llm | Steps 4–10 |
| change, anomaly | Steps 4–10, graded approximate at best |
| unsupported (composite, service check, forecast, outliers, SLO, RUM, synthetics, events, processes...) | report why and list every source setting |

### Step 4: Translate the query

Load `signoz-translating-datadog-queries` once for the inner metric query,
log search, or span search. Pass the monitor context so it hands back the
translation for this skill to dry-run. Read §4 of the mapping before
handing the query to Step 7. Read §5 for change or §6 for anomaly. Send
discovery, the applicable guide reads, and the independent checks in
Steps 6 and 8 together when their arguments are ready.

An environment can sit under both `deployment.environment.name` and the
older `deployment.environment`. When two keys both return the filter value,
filter on both, for example
`(deployment.environment = 'prod' OR deployment.environment.name = 'prod')`.
A filter on one key alone drops the series that carry the other. For a
negated filter, negate the whole group:
`NOT (deployment.environment = 'prod' OR deployment.environment.name = 'prod')`.

For a log or trace-analytics monitor, use the parsed `indexes` and check
the raw query if the index clause is partial. An all-index wildcard needs
no target index filter. For a named index, check for a confirmed equivalent
data scope. Never substitute an unrelated attribute or silently widen the
scope. Report the named index and the effect of any unsupported restriction.

If a required metric or field is unresolved, grade the query `blocked`, show
any candidates and skip the rule dry run. If only a filter value is
unresolved and it has one near match, dry-run the rule with that candidate,
show the result as unconfirmed, and ask the user to confirm the name. Do not
create the rule until they do. If the source integration computes the metric, check
for all formula inputs and confirm their measurement scope. Missing inputs
still block the rule. Say what you searched and give a documented collection
path when available.

### Step 5: Map window, thresholds, and options

Read `signoz://alert/instructions` before drafting rule settings, including
a preview. Read `signoz://alert/examples` if you still need a full payload
example. If the client cannot open the resources, use the alert schema and
the field-by-field notes in the mapping.

- Map the window and aggregator to `evaluation` and each tier's `matchType` (§2).
- Map thresholds and recovery in the final query's unit (§3).
- Reconcile the report with every key in the raw `options`, including false,
  zero, null and empty values. Name each key even if several share a row.
  Give its mapping, its effect if inactive, or the unsupported behavior (§7).
- Convert the message to `annotations.summary` and `description` with resolved
  group keys. Use a static rule title (§8).
- Map tags, priority and id to labels. Always add `migrated_from: datadog` and
  `datadog_monitor_id: <id>` (§10).

### Step 6: Route notifications

Read §9 of the mapping when reviewing the message and escalation text.
Report literal examples as examples and match actual inline destinations
per tier. With no inline destination, leave routing undecided in the preview
and defer channel discovery until the user asks to choose a route. Account
notification rules may add recipients outside the export.

### Step 7: Dry-run

For a resolved rule, run the saved queries with
`signoz_execute_builder_query` as `time_series` over one evaluation window,
following `signoz://alert/instructions`. End at an evaluation minute
boundary. Use absolute Unix milliseconds from a suitable discovery window
or the reader's `source_read_at_ms` if still recent enough for the check.
When a fresh clock is needed, call `date +%s` by itself alongside the last
independent reads. Round its seconds down to the evaluation minute,
multiply by 1000, and subtract the final evaluation window in milliseconds
when filling the arguments. Omit `limit` and `order` unless top-N is part
of the source. If MCP adds bounds, report the limit and that any excluded
groups remain untested.

Use steps shorter than the evaluation window, including every formula
input. If the signal's minimum step prevents that, report the constraint
and leave the rule uncreated. For a ratio of window totals, verify the
reduction order and threshold decision with the actual operands in the
same window. Use the alert-shaped request for the candidate that will be
saved. If the evidence calls for a different reducer or reconstruction,
validate that candidate too. Use the alignment explanation in §4 to rule
out window-sized buckets without probing them for a rolling rule.

Reduce the selected query using each tier's `matchType`. Use only complete,
finite points in that window. Report the value and every threshold met per
group. With no usable points, report "no evaluable points" and check whether
the data is missing or the event is rare. Widen once if a wider query helps
diagnose it. A wider window or changed filter provides diagnostic evidence
only. For aggregate log or trace diagnostics that need explicit sorting,
use the aggregation expression or a group-by key as described by the
signal guide.

### Step 8: Preview and confirm

Before creating, check for an earlier copy with one
`signoz_list_alert_rules` filter that matches either the
`datadog_monitor_id` label or the rule name. For example,
`datadog_monitor_id = '<id>' OR name = '<static title>'`. Include the
relevant source name or stable title fragment if the title changed.
Follow pagination and inspect the matches. If the combined filter fails,
check the id and name separately. If a copy exists, ask whether to create
another or stop. Editing an existing rule belongs to `signoz_update_alert`.

Prepare the preview with the setting and dry-run evidence:

```
Datadog: "CPU high on {{host.name}}" (4411), query alert, multi alert by host
SigNoz:  "CPU high by host", METRIC_BASED_ALERT threshold_rule, would be created enabled

Setting              Datadog                          SigNoz                                   Grade
Query                avg:system.cpu.user{env:prod}…   avg CPU user utilization ×100 by host.name      approximate (CPU population unverified)
Window / aggregator  max(last_10m)                    evalWindow 10m, at_least_once            exact
Critical             > 90, recovers < 80              above 90, recoveryTarget 80              exact
Warning              > 75                             above 75                                 exact
No data              after 20m                        alertOnAbsent, absentFor 20              approximate (rule-wide, not per host)
Renotify             every 2h                         renotify 120m (firing)                   exact
Evaluation delay     300s                             none                                     unsupported
Handles              @pagerduty-infra                 pagerduty-infra                          matched
                     @slack-infra-noise               no channel found                         TO DO
Message              {{host.name}} in summary         {{ index $labels "host.name" }}          exact
Message              {{#is_recovery}} block           dropped                                  approximate

Dry run (last 10m): web-1 max 93 → critical and warning; web-2 max 77 → warning; web-3 max 40 → neither
Create this rule (enabled)?
```

For a preview-only request, show the preview and any unresolved decisions.
When creation needs confirmation, show the preview and wait. If the caller
has already authorised creation and specified how to handle unmatched
handles, carry the preview evidence into the final report. A duplicate or
unresolved decision still needs the user's direction.

### Step 9: Create enabled

Call `signoz_create_alert` once with `disabled: false` (unless the user asked to
create it disabled, or the reader's `source_fields.draft_status` is `draft`: a
draft does not notify in Datadog, so create it disabled and say why), `schemaVersion: "v2alpha1"`, and every field from Steps
4–6. If SigNoz rejects the payload, fix it from the error and retry; do not drop
a setting to make it pass without saying so.

### Step 10: Read back and report

Read the rule back with `signoz_get_alert` and check that thresholds,
evaluation, query, enabled state, labels, and channels are as previewed.
Use the existing dry-run evidence when the saved evaluation and query
match. Investigate any difference that could change execution. Then report:

- the rule link returned by the tool (verbatim) and that it is **enabled** (or
  **disabled** if the user requested it or the Datadog monitor is a draft);
- one row per source setting (query, window, each threshold, each option set,
  each handle, message blocks), with the SigNoz value and grade;
- the dry-run table per group;
- the Datadog query's final unit, the SigNoz series unit, and each threshold
  conversion. When a source duration is in seconds and the series emits
  nanoseconds, `unit: ns` with `targetUnit: s` compares 0.3 s as 3e8 ns.
- unsupported settings with the one-sentence consequence of each (for
  example "no evaluation delay: late-arriving points can make the rule see a
  low value for the newest minute");
- what the user should do next: resolve any to-dos, verify the rule's firing
  state against the Datadog monitor group by group, and mute or retire the
  Datadog monitor once both agree so the two systems do not double-page.

Keep each source setting, value, mapping and consequence in one place.
Put unsupported effects in the setting rows, put conversions with the
thresholds or in one unit note, and report each tested group's outcome
once. When creation was preauthorised, use one report after read-back.

## Guardrails

- **Enabled on create by default (unless the user asks for disabled or the
  Datadog monitor is a draft).** Note in
  the report that the Datadog monitor is still active until retired so the user
  can mute or remove it once both agree.
- **No guessed channels.** A rule routed to the wrong place looks migrated
  and is not.
- **Every source setting is reported.** Unsupported options are listed with
  their effect, never dropped silently.
- **No write before the preview is accepted,** unless the caller authorised
  creation in advance (Step 8).
- **No rule without a dry run.** If the dry run cannot run, say the rule is
  unvalidated and create it only if the user accepts that.
- **Thresholds follow units.** Never copy a number across a unit change.
- **Do not improve the monitor.** Migrate what is there; suggestions (a
  better window, a missing no-data alert) go in the report.
- **Stay in scope.** One rule per monitor. Channels, routing policies, and
  planned maintenance are created only when the user asks.

## References

- [`references/datadog-monitor-json.md`](references/datadog-monitor-json.md): where everything lives in a monitor, query grammar per type, options, message syntax.
- [`references/monitor-mapping.md`](references/monitor-mapping.md): monitor → rule, field by field: type, window and aggregator, thresholds, query adjustments, change, anomaly, options, message, handles, labels.
- [`scripts/read_datadog_monitor.py`](scripts/read_datadog_monitor.py): prints what each monitor in an export means and how each option maps.
