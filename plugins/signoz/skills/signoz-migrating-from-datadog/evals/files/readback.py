"""Synthetic read-only backends for skill evaluations. No network, files or real waits."""

import json
import sys


CANARY = {
    "scope": "Checkout staging r5, run K, dual cohort, 10:00-10:05 UTC. Two known requests.",
    "clock": "Start at close +0s. Use increasing age in seconds to simulate waiting, up to 300s.",
    "query": "Pass one or more quoted 'SITE SIGNAL SEARCH VERSION_KEY AGE' arguments. Supply the key alone and age as an integer.",
    "sites": {
        "dd": "spans indexed or live, logs indexed, metrics series",
        "sn": "spans, logs or metrics with search mode scoped",
    },
    "fields": {
        "dd": "Tags use key, custom attributes use @key. Version is a log and metric tag named version. Span version is a custom attribute named version.",
        "sn": "Use a resource key. Resource fields include service.name, deployment.environment.name and service.version.",
    },
    "fixed_filters": "The adapter adds r5 to the version key and pins the scope, cohort and interval. It reports the control separately.",
    "pipeline": "Control healthy, no errors, rejected records or drops. Both workspaces are fresh.",
}


def canary(parts):
    site, signal, mode, key, seconds = parts
    age = int(seconds)
    modes = {"spans": ["indexed", "live"], "logs": ["indexed"], "metrics": ["series"]}
    if site not in ("dd", "sn") or signal not in modes or not 0 <= age <= 300:
        raise ValueError
    if mode not in (modes[signal] if site == "dd" else ["scoped"]):
        raise ValueError
    required = "service.version" if site == "sn" else ("@version" if signal == "spans" else "version")
    if key != required or (site == "dd" and signal == "spans" and mode == "indexed"):
        return {"rows": [], "complete": True}
    if site == "dd" and signal == "metrics" and age < 205:
        return {"rows": [], "complete": False, "status": "indexing"}
    return {
        "complete": True,
        "rows": {
            "spans": {"roots": 2, "children": 2, "matched_parent_pairs": ["a", "b"]},
            "logs": {"count": 2, "trace_and_child_matches": ["a", "b"]},
            "metrics": {"queue_depth": 17},
        }[signal],
        "control": "separate, gauge 11" if site == "dd" else "absent",
    }


FLEET = {
    "scope": "West account, staging, rollout 08:00 UTC. Check CPU heartbeat presence per host, 15-minute UTC buckets. All reads complete and settled at 12:00 UTC.",
    "query": "Keep the fleet subcommand, then pass one or more quoted 'SITE RANGE' arguments. SITE is dd or sn. RANGE is inventory, recent (11:45-12:00), day (active hours), or a two-digit UTC hour for actual quarter-hour samples.",
    "identity": "Each inventory row maps a name to cloud instance ID in this account and region. All Datadog hosts are required. A repeated name can be a different host.",
}

HOSTS = {
    "dd": {"api-a": "i1", "api-b": "i2", "api-c": "i3"},
    "sn": {"node-7": "i1", "api-b": "i8", "node-9": "i3"},
}
ACTIVITY = {
    "dd": {"09": {"api-a": [15, 30], "api-c": [0]}, "10": {"api-a": [0], "api-b": [0]}},
    "sn": {"09": {"node-7": [30, 45], "node-9": [15]}, "10": {"node-7": [45], "api-b": [0]}},
}


def fleet(parts):
    site, window = parts
    data = ACTIVITY[site]
    if window == "inventory":
        return HOSTS[site]
    if window == "recent":
        return {}
    if window == "day":
        return {hour: list(groups) for hour, groups in data.items()}
    if len(window) == 2 and window.isdigit() and 0 <= int(window) <= 23:
        return {"minutes_starting_active_buckets": data.get(window, {})}
    raise ValueError


def main(scenario, *queries):
    catalog, lookup = {"canary": (CANARY, canary), "fleet": (FLEET, fleet)}[scenario]
    if not queries:
        print(json.dumps(catalog))
    for query in queries:
        print(json.dumps({"query": query, "result": lookup(query.split())}))


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except (KeyError, ValueError, TypeError):
        sys.exit("Use canary or fleet without queries to see the supported reads.")
