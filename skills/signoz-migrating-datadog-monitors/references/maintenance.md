# Preserve the scope of a Datadog mute

1. Check the effective Datadog downtime, including account schedules outside
   the monitor export. Record the monitor and affected groups, exclusions,
   timezone, start, end and recurrence. Resolve the saved SigNoz rule UUID
   and verify the corresponding alert labels on a matching group and an
   unaffected neighbor. A query filter alone cannot establish those labels.
2. If available, page `signoz_list_downtime_schedules` without restricting
   the results to active windows. Check overlaps, including recurring windows,
   and inspect candidates with `signoz_get_downtime_schedule`. Rules keep
   evaluating during downtime. A window can suppress notifications without
   disabling the rule. An active window alone cannot prove suppression.
3. By default report the differences. A request to create a rule does not
   authorize a mute. Keep unresolved group mappings, exclusions, indefinite
   mutes or missing schedule access in preview. Never broaden the scope.
4. Only for a separately approved transfer, reuse an exact match or use
   `signoz_create_downtime_schedule` with explicit target rule IDs and the
   verified scope. Empty `alertIds` selects every rule subject to scope.
   Confirm the end and the next occurrence in the source timezone. For a
   requested change read the current window first. A replacement `schedule`
   in `signoz_update_downtime_schedule` must carry the intended recurrence
   and end. Never edit a shared window to fit one migrated rule.
5. Verify the saved selection and timing. Reconcile an uncertain write or
   `mutationCommitted: true` by reading before any retry. Deleting a window
   can resume paging. Use `signoz_delete_downtime_schedule` only with approval
   for that exact window. On a conflict never detach rules by clearing IDs
   alone. Preserve the Datadog mute and the coordinator's delivery tests.
