# Hand over one wave

## Contents

- [Verify evaluation and delivery](#verify-evaluation-and-delivery)
- [Promote and switch paging](#promote-and-switch-paging)
- [Checkpoint](#checkpoint)

## Verify evaluation and delivery

1. Set the rollback point. Identify who can restore the original deployment,
   exporter list, rules, routing and exact source mute state. Verify access to
   that revision and the inverse change. Keep Datadog paging during testing.
   Agree stop conditions for lost groups, duplicate delivery, leaked data,
   lag, rejected telemetry, workload failures and budget overruns.

2. Prove the test route before creating even a disabled rule. Confirm every
   tier has only direct, owner-verified non-paging destinations and policy
   routing is off (`usePolicy: false`). Check inherited routes, fallback,
   no-data, repeats and recovery, including downstream forwarding and live
   mentions. `signoz_list_notification_channels` identifies channel names.
   It cannot establish non-paging behavior. If uncertain, stay in preview.
   Use `signoz-creating-alerts` for separately requested safe channel setup.

3. Test evaluation and delivery. A disabled rule never evaluates. With
   authorization, enable the matching non-draft rule on the verified test
   route only. Use existing transitions or approved isolated staging replay
   for rare events. Keep the same logic, thresholds, windows and groups.
   Never change a live condition to force a trigger or inject test events
   into production. Check the following for each critical rule.

   - Compare the original evaluation and target cohorts, thresholds, delay,
     pending duration, firing, no-data, recovery and repeat behavior by
     group. For SigNoz maintenance, page `signoz_list_downtime_schedules`
     across all statuses. Match the test and cutover times against the
     timezone, recurrence, rule IDs and label scope. Empty `alertIds` covers
     all rules subject to scope. Use `signoz_get_downtime_schedule` for
     details or get the effective schedule from the owner. Rules still
     evaluate during downtime. Test delivery outside applicable windows.
   - Page through `signoz_get_alert_history` for the fixed interval and
     rule ID or use equivalent owner evidence. Match transitions to
     timestamped receipts from the approved destination or delivery log,
     including recovery when configured. Confirm the expected recipient.
     History, a successful query and an uneventful week cannot prove receipt.
   - If replay is unavailable and evidence is missing, keep Datadog coverage.
     Verify cleanup of temporary test data, routes and rules with the owner.

## Promote and switch paging

4. Hold promotion if any matched window changes a firing or recovery
   decision. Repair the query and repeat the comparison before proceeding.
   Promote only after the on-call owner accepts the comparison, exceptions,
   delivery tests, rollback, overlap and deduplication plan. Confirm the
   approved production route and notification test. For policy routing use
   `signoz_list_notification_policies` or current admin or IaC evidence.
   Check every match, including `true`, against each firing tier and actual
   group labels. Use `signoz-explaining-alerts` for the label rules. Check
   no-data separately with `nodata="true"` and no tier or group labels.
   There is no implicit fallback to direct channels. Hold for missing,
   unexpected or unverified destinations. A match cannot prove delivery.

   Use the owning IaC for managed rules. For an approved MCP change of state
   or routing, including step 3, read `signoz://alert/instructions` and
   `signoz://alert/examples` and, for PromQL, `signoz://promql/instructions`.
   If unavailable hold the update. Refresh the complete channel list and
   `signoz_get_alert`, compare with the approved revision and stop on drift.
   Use `signoz_update_alert` with the full writable definition per the live
   schema. Omit read-only fields and preserve every unrelated setting.
   Read back immediately. Reconcile timeouts before retrying. Verify the
   deployed logic and actual route, delivery and acknowledgement with the
   owner before touching Datadog. Avoid surprise notifications.

5. Only with separate authority use an available authorized source tool or
   owning IaC for a reversible, expiring Datadog mute on the exact selected
   monitor ID and group. Record prior state, expiration and undo. Reject
   empty scopes, wildcards and account-wide downtime. Verify the effective
   mute and unaffected groups. Without write access give the owner the exact
   action and await evidence. Track expiry so duplicate paging cannot resume
   unnoticed. A SigNoz downtime cannot mute Datadog. Keep one accountable
   paging owner throughout.

6. Observe for the agreed period. On failure restore and verify the original
   paging path first if affected, restore the known-good telemetry route,
   reverse the changed target routing and check fresh traffic and delivery.
   For an unsafe export isolate that destination immediately and follow the
   owner's incident process. Preserve unrelated changes. Report any rollback
   step that still needs approval or verification.

   Use the [receipts](resources.md) in reverse dependency order after
   restoring paging. Re-read each target and compare it to the recorded
   post-write state. On drift, unknown ownership or an ambiguous outcome,
   stop that inverse and reconcile with the owner. Restore changed items
   from their known prior versions through the owning path. Leave reused
   items alone. Isolate newly created items only with authority for those
   exact IDs. Never bulk-remove by name or migration tag.

7. Retire only separately approved, reversible components through their owner.
   Recheck Agent clients, DogStatsD sockets, log tails, integration checks,
   shared hosts, bridges, credentials, incident workflows and retained history.
   Keep anything with consumers or unknown ownership. Revalidate downstream
   queries, cost and paging on the final path before the next wave.

## Checkpoint

Return a compact handoff in the conversation. Use the actual resource IDs,
names and query filters needed to resume. Save it to the requested location
only when the user asks for a file, outside audit or preview. A checkpoint
does not authorize a change.

```text
Scope     source site/org → workspace, workload/env, repo and deployed revisions
Route     previous revision and path → deployed revision and path, rollback owner
Expired   mappings and checks tied to the previous path, replacement queries
Checks    UTC window, cohort, agreed limits, observed differences, missing groups
Items     source identity/revision → target ID or view UUID/name, decision and evidence
Receipt   action, prior → observed revision, definition, live comparison, delivery, gaps
Paging    active owner, rule state, route, transition/receipt times, mute expiry
Verify    last verdict and round, open defects, feedback off, unattempted, queued, failed or unknown
Resume    last confirmed step, uncertain writes, residuals, undo and next owner action
```
