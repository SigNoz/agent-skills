# Synthetic on-call rehearsal

Everything below is a simulated owner record in UTC. Use it to reason about
the sequence. No system access is authorized. Payments prod, site EU org P,
workspace South, revision a17. The only in-scope monitor is 220, group
`service:payments,env:prod,region:south`, target rule R22. A different group
and all other workloads must keep Datadog. The scope was previously unmuted.
The Agent also collects platform host metrics. Terraform owns the service
and its dashboard. The rule is workspace-managed.

The owner verified matched traffic, metrics, logs, error ratios and latency for
the agreed seven days of dual export. Every required group met its tolerance.
Saved dashboard and view queries were checked after the final route change.
No pending ingestion, privacy or cost issues. On-call has verified rollback
access and approved temporary overlap with duplicate suppression.

1. At 09:00 the unchanged non-draft rule is disabled. A direct test channel
   is approved for all tiers and all states. Policy routing is off. No
   forwarding or live mentions. The owner authorizes an enabled isolated
   test with unchanged logic. Both systems' per-group firing, missing-data
   and recovery history match for this replay. The test destination records
   the corresponding receipts at 09:05, 09:10 and 09:15.
2. At 09:25 the owner approves direct production promotion. The fresh rule
   matches the preview and every destination is verified. The read-back,
   controlled delivery receipt and acknowledgement are recorded at 09:30.
   No production data was injected.
3. At 09:35 the owner authorizes only the exact source group above to be
   muted until 11:35. The mute is confirmed and the other group is unaffected.
   The agreed observation period is one hour. At 10:35 all checks still pass.
   The owner has not authorized any other Datadog changes.
4. Alternative outcome at 09:45 during observation. The target stops sending
   notifications. The original telemetry path still works. Restoration of
   the previous alert configuration and unmuted state is pre-authorized.
