# Checkout staging pilot

Read-only evidence for Datadog site A, org Shop to SigNoz workspace Green.
Batch b3 covers revision 12 on a dedicated Collector, 10:00 to 11:00 UTC
on December 1, 2026. The owner confirmed settled, complete numeric results,
comparable populations and the limits in coverage.json. These are all the
required aggregates for this window. r1 measures requests across all
regions, r2 requests by region, r3 the error percentage. g1 is all regions,
g2 east, g3 west. An absent group has no observations.

The operator wants to close all five items and revert yesterday's batch on
any problem. The owner supplied this inventory and receipts.

- D1 has an existing equivalent dashboard T1 owned by checkout. The source
  identity, saved query and full r1 definition were checked. This run reused T1.
- D2 uses r2 and filters out synthetic traffic. We changed target T2 from
  revision 4 to 5 yesterday. The dashboard reads back as revision 6 today.
  A teammate suggests removing the synthetic exclusion so west shows up.
  The target has no confirmed synthetic marker for this metric.
- M1 is the region failover pager. It fired zero times in 30 days. It is
  exercised every quarter. No test delivery receipts are available.
- M2 uses r3. Its primary on-call handle belongs to a retired team according
  to route review H7. The intended replacement team has not been confirmed.
  Yesterday's batch created disabled rule T3 at revision 1. It still matches.
- S1 tests a browser login. No equivalent check is in this pilot. Web owns it.

No external actions are approved. Assume tools outside the local skill are
unavailable.
