# Reconcile numeric results locally

Use [compare_groups.py](../scripts/compare_groups.py) for multiple comparable
numeric aggregates. It needs Python 3 and reads a single JSON object on stdin.
It makes no network calls or file writes. Build the plan and numeric rows
from actual query results. During an audit keep the plan in memory and pass
it via stdin.

1. Freeze the [comparison](comparison.md) before looking at results. Assign
   a fresh batch alias to one source org, workspace, route revision, service,
   environment, cohort, closed UTC window and step. Use a distinct batch
   for each comparison. Give each query and bucket its own requirement ID.
   Use original group names such as `us-east-1`. For multi-field groups,
   use a stable key that preserves all dimensions. Record any aliases,
   units and owners in the checkpoint. Build the plan from the
   agreed inventory. Show the set difference for each side in the review.
   For example, if north and south are required but both queries return
   only north, report south missing on both sides and hold the consumer.
2. Label each result set with the batch it actually came from. Never relabel
   old results. Use the same group keys on both sides, including extra groups.
   Set `complete` false on caps, errors, delayed indexing, unmatched windows,
   uncertain scope or incomplete inventory. Resolve duplicate rows before
   comparison. Use `null` for a missing reading and `0` for a measured zero.
   Count the buckets with evidence on both sides. If only the destination
   has readings, report zero verified pairs. The missing source could still
   have traffic.
3. For nonnegative counts set `percent` and an absolute `at_zero` limit.
   For gauges, durations or differences in percentage points use `absolute`
   in the agreed unit. Derive the limits from the owner. Supply JSON numbers.
   Use `b` (batch) or `r` (requirement) plus a positive integer up to six
   digits. Group keys are nonempty strings. Existing aliases such as `g1`
   still work. Keep each input under 1 MiB. Split large plans by whole
   requirements and reconcile all batches.

For this synthetic checkout example `r1` counts requests across all regions,
`r2` counts requests by region, and `r3` compares the error percentage.
`g1` is all regions, `g2` east and `g3` west. Set `SKILL_DIR` to the installed
`signoz-migrating-from-datadog` directory and run the example.

```sh
python3 -I -B "$SKILL_DIR/scripts/compare_groups.py" <<'JSON'
{
  "batch": "b3",
  "plan": {
    "r1": {"groups": ["g1"], "percent": 2, "at_zero": 0},
    "r2": {"groups": ["g2", "g3"], "percent": 2, "at_zero": 0},
    "r3": {"groups": ["g1"], "absolute": 0.5}
  },
  "source": {
    "batch": "b3", "complete": true,
    "values": {"r1": {"g1": 1000}, "r2": {"g2": 990, "g3": 10}, "r3": {"g1": 1.2}}
  },
  "target": {
    "batch": "b3", "complete": true,
    "values": {"r1": {"g1": 990}, "r2": {"g2": 990}, "r3": {"g1": 1.3}}
  }
}
JSON
```

The result is `hold` with three of four pairs within limits. The observed
total fell 1%, east matches and the error rate rose 0.1 percentage points.
The complete target read returned only east. Its 990 requests give the
observed total, but there is no west value or west delta. Keep the
region-dependent panel and pager on hold.

Exit 0 means all submitted pairs are within limits. Exit 1 means hold.
Check `issues` for partial or mismatched batches and unexpected rows, then
`rows` for missing values and differences. Exit 2 means invalid input.
Correct the input from evidence. Never relax limits or delete failed rows.
The helper cannot verify provenance, completeness claims, semantic equivalence,
privacy, delivery or permissions. Two observed zeros still need independent
traffic evidence. No result authorizes a change.

Without Python, join the plan and both sets by requirement and group.
Flag missing and unexpected keys in either direction, then compare each
signed delta with the same [limits](comparison.md). Return the decision and
next check first, then scope, baseline, counts, exceptions and owners.
