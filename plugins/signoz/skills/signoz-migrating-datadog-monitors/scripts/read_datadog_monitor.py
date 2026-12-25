#!/usr/bin/env python3
"""Print what each Datadog monitor in a JSON export means, as JSON.

Usage: python3 read_datadog_monitor.py <monitor.json|-> [--id N]

Use - to read JSON from standard input.
Accepts one monitor object, a list of monitors, or {"monitors": [...]}.
For each monitor prints: id, name, type, class (metric, change, anomaly,
logs, traces, exceptions, llm, unsupported), the window and time aggregator,
the inner query or search, op and thresholds, the SigNoz matchType that
the aggregator implies, every option with its SigNoz mapping status,
notification handles, template variables, and conditional blocks.
Includes the raw message, options, and other export fields for the report.
Parsing is best effort: anything it could not read is listed under
"unparsed" and must be read by hand.

Standard library only.
"""
import json
import re
import sys
import time

OPS = {">": "above", ">=": "above_or_equal", "<": "below", "<=": "below_or_equal",
       "==": "equal", "!=": "not_equal"}
# Clauses of a log, span or error monitor query that this reader understands.
EVENT_CLAUSES = {"index", "rollup", "by", "last", "new"}
UNSUPPORTED_TYPES = {"service check", "event alert", "event-v2 alert", "process alert", "composite",
                     "slo alert", "rum alert", "synthetics alert", "ci-pipelines alert", "audit alert",
                     "cost alert", "database-monitoring alert", "network-performance alert"}
EVENT_TYPES = {"log alert": "logs", "trace-analytics alert": "traces", "error-tracking alert": "exceptions",
               "llm-observability alert": "llm"}
QUOTED_STRING = r'"(?:[^"\\]|\\.)*"'
EVENT_INDEX_RE = re.compile(
    rf'{QUOTED_STRING}|\.index\s*\(\s*({QUOTED_STRING}(?:\s*,\s*{QUOTED_STRING})*)\s*\)|'
    r'(?P<unparsed>\.index\s*\()'
)


NO_MATCH_TYPE = "{aggr} with {op} has no matchType: no reduction of the points gives the same decision. Report it."


def match_type(aggr, op):
    if op in ("==", "!=") and aggr in ("max", "min"):
        return None  # the max and min rules below hold only for an ordered comparison
    up = op in (">", ">=")
    return {"avg": "on_average", "sum": "in_total", "last": "last",
            "max": "at_least_once" if up else "all_the_times",
            "min": "all_the_times" if up else "at_least_once"}.get(aggr)


def window_go(w):
    m = re.fullmatch(r"(?:last_|current_)?(\d+)([mhdw])", w or "")
    if not m:
        return None
    n, u = int(m.group(1)), m.group(2)
    if u == "d":
        return f"{24 * n}h"
    if u == "w":
        return f"{168 * n}h"
    return f"{n}{u}"


def split_comparison(q):
    m = re.search(r"\s*(>=|<=|==|!=|>|<)\s*(-?[\d.]+(?:[eE][+-]?\d+)?)\s*$", q)
    if not m:
        return q, None, None
    return q[:m.start()], m.group(1), float(m.group(2))


def parse_query(t, q):
    out = {"unparsed": []}
    body, op, thr = split_comparison(q.strip())
    out.update(op=op, threshold=thr, signoz_op=OPS.get(op))
    if t in UNSUPPORTED_TYPES:
        out["class"] = "unsupported"
        if t == "composite":
            out["components"] = re.findall(r"\d+", q)
        if t == "service check":
            m = re.match(r'"([^"]+)"', q)
            out["check"] = m.group(1) if m else None
        return out
    if t in EVENT_TYPES:
        out["class"] = EVENT_TYPES[t]
        m = re.match(r'[\w-]+\("((?:[^"\\]|\\.)*)"\)', body)
        if body.startswith("formula("):
            # The text in formula("...") is arithmetic over the queries named in options.variables.
            out["formula"] = True
            out["formula_text"] = m.group(1) if m else body
            out["search"] = None
            out["unparsed"].append("formula over the named queries in options.variables: translate each "
                                   "query's search, indexes, compute and group-by, then the formula")
            m = None
        else:
            out["search"] = m.group(1) if m else None
        if m and "\\" in m.group(1):
            try:
                out["search"] = json.loads('"' + m.group(1) + '"')
            except ValueError:
                out["unparsed"].append("search escaping: " + m.group(1))
        if t in ("log alert", "trace-analytics alert"):
            out["indexes"] = []
            for index in EVENT_INDEX_RE.finditer(body[m.end():] if m else ""):
                if index.group("unparsed"):
                    out["unparsed"].append("index clause: " + body)
                elif index.group(1) is not None:
                    try:
                        out["indexes"].extend(json.loads("[" + index.group(1) + "]"))
                    except ValueError:
                        out["unparsed"].append("index clause: " + index.group(0))
        r = re.search(r'\.rollup\("(\w+)"(?:\s*,\s*"([^"]+)")?\)', body)
        out["rollup"] = r.group(1) if r else None
        out["rollup_attr"] = r.group(2) if r and r.group(2) else None
        b = re.search(r"\.by\(([^)]*)\)", body)
        out["group_by"] = re.findall(r'"([^"]+)"', b.group(1)) if b else []
        w = re.search(r'\.last\("([^"]+)"\)', body)
        out["window"] = w.group(1) if w else None
        out["evalWindow"] = window_go(w.group(1)) if w else None
        out["new_issue_only"] = ".new()" in body
        clauses = re.findall(r"\.(\w+)\s*\(", re.sub(QUOTED_STRING, '""', body))
        for clause in sorted(set(clauses) - EVENT_CLAUSES):
            out["unparsed"].append(f"clause not read: .{clause}(...)")
        if out["rollup"] in ("count", "sum"):
            out["matchType"] = "in_total"
        elif "formula" in out:
            out["matchType"] = None
        else:
            out["matchType"] = None
            out["note"] = (
                "Not a count or a sum over the window. Choose the reducer for this statistic and keep "
                "the step shorter than the window, as the mapping reference describes for other rollups."
            )
        if (not m or not w) and "formula" not in out:
            out["unparsed"].append(body)
        return out
    # metric / query alerts
    m = re.match(r"(change|pct_change)\((\w+)\((last_\w+)\),\s*(last_\w+|\d+[mhdw]_ago)\):(.*)$", body, re.S)
    if m:
        out.update({"class": "change", "function": m.group(1), "aggregator": m.group(2),
                    "window": m.group(3), "evalWindow": window_go(m.group(3)),
                    "shift": m.group(4), "shift_seconds": seconds(m.group(4)), "query": m.group(5).strip()})
        out["matchType"] = match_type(m.group(2), op) if op else None
        if op in ("==", "!=") and m.group(2) in ("max", "min"):
            out["note"] = NO_MATCH_TYPE.format(aggr=m.group(2), op=op)
        out["group_by"] = sorted(set(k.strip() for g in re.findall(r"\}\s*by\s*\{([^}]*)\}", m.group(5)) for k in g.split(",")))
        return out
    m = re.match(r"(\w+)(?:\((p\d+)\))?\((last_\w+|current_\w+|next_\w+)\):(.*)$", body, re.S)
    if not m:
        out["class"] = "metric"
        out["unparsed"].append(body)
        return out
    aggr, pct, window, inner = m.group(1), m.group(2), m.group(3), m.group(4).strip()
    out.update(aggregator=aggr if not pct else f"percentile({pct})", window=window,
               evalWindow=window_go(window), query=inner)
    out["cumulative"] = window.startswith("current_")
    out["group_by"] = sorted(set(k.strip() for g in re.findall(r"\}\s*by\s*\{([^}]*)\}", inner) for k in g.split(",")))
    out["matchType"] = match_type(aggr, op) if op and not pct else None
    if op in ("==", "!=") and aggr in ("max", "min"):
        out["note"] = NO_MATCH_TYPE.format(aggr=aggr, op=op)
    for fn in ("anomalies", "forecast", "outliers"):
        if inner.startswith(fn + "("):
            out["class"] = {"anomalies": "anomaly", "forecast": "unsupported", "outliers": "unsupported"}[fn]
            out["function"] = fn
            a = re.match(fn + r"\((.*)\)\s*$", inner, re.S)
            if a:
                parts = split_args(a.group(1))
                out["query"] = parts[0] if parts else inner
                out["function_args"] = parts[1:]
            return out
    out["class"] = "trace_metric" if re.search(r"(^|:)trace\.", inner) else "metric"
    out["formula"] = bool(re.search(r"\}\s*[-+*/]|\)\s*[-+*/]", inner))
    out["as_count"] = ".as_count()" in inner
    if out["formula"] and aggr == "sum":
        out["matchType"] = None
        out["note"] = (
            "Check the formula's evaluation order before choosing matchType. For a ratio of "
            "window totals, validate the reducer against totals with steps shorter than the window."
        )
    elif aggr == "sum" and op and out["as_count"]:
        out["note"] = "count over the window: timeAggregation increase per step, matchType in_total"
    elif aggr == "sum" and op:
        out["note"] = ("sum of the points in the window, matchType in_total. The query has no .as_count(): "
                       "take the time aggregation from the query translation, not increase by default.")
    return out


def split_args(s):
    parts, depth, cur, quote = [], 0, "", None
    for ch in s:
        if quote:
            cur += ch
            if ch == quote:
                quote = None
            continue
        if ch in "'\"":
            quote = ch
        elif ch in "({[":
            depth += 1
        elif ch in ")}]":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(cur.strip())
            cur = ""
            continue
        cur += ch
    if cur.strip():
        parts.append(cur.strip())
    return parts


def seconds(w):
    m = re.fullmatch(r"last_(\d+)([mhdw])", w or "") or re.fullmatch(r"(\d+)([mhdw])_ago", w or "")
    if not m:
        return None
    return int(m.group(1)) * {"m": 60, "h": 3600, "d": 86400, "w": 604800}[m.group(2)]


def read_message(msg):
    msg = msg or ""
    # A handle can end a sentence, so a trailing full stop is not part of it.
    handles = sorted(set(h.rstrip(".") for h in re.findall(r"(?<![\w{])@([\w.+-]+(?:@[\w.-]+)?)", msg)))
    blocks = sorted(set(re.findall(r"\{\{[#^](\w+)", msg)))
    variables = sorted(set(v.strip() for v in re.findall(r"\{\{\s*([\w.@-]+)\s*\}\}", msg)))
    return {"handles": handles, "conditional_blocks": blocks, "variables": variables}


OPTION_MAP = {
    "thresholds": "condition.thresholds tiers",
    "notify_no_data": "condition.alertOnAbsent",
    "no_data_timeframe": "condition.absentFor (minutes)",
    "on_missing_data": "alertOnAbsent (resolve: unsupported)",
    "require_full_window": "requireMinPoints (approximate)",
    "evaluation_delay": "UNSUPPORTED (no evaluation delay)",
    "new_group_delay": "notificationSettings.newGroupEvalDelay (metric rules only)",
    "new_host_delay": "notificationSettings.newGroupEvalDelay (metric rules only)",
    "renotify_interval": "notificationSettings.renotify.interval",
    "renotify_statuses": "notificationSettings.renotify.alertStates",
    "renotify_occurrences": "UNSUPPORTED",
    "escalation_message": "UNSUPPORTED (append to description)",
    "timeout_h": "UNSUPPORTED (no auto-resolve)",
    "notify_by": "notificationSettings.groupBy",
    "threshold_windows": "anomaly evalWindow",
    "scheduling_options": "evaluation.kind cumulative (check)",
    "include_tags": "cosmetic, none",
    "notify_audit": "none",
    "groupby_simple_monitor": "none",
    "silenced": "separate downtime schedule (verify rule IDs, label scope and expiry)",
}

# option values that mean "not set"
UNSET = (None, False, {}, [], "", 0)


def read_monitor(mon):
    t = mon.get("type", "")
    q = mon.get("query", "")
    opts = mon.get("options") or {}
    info = {"id": mon.get("id"), "name": mon.get("name"), "type": t, "raw_query": q}
    info.update(parse_query(t, q))
    info["thresholds"] = opts.get("thresholds")
    set_opts = {}
    for k, v in opts.items():
        if v in UNSET or k == "thresholds":
            continue
        if k == "silenced" and not v:
            continue
        if k == "on_missing_data" and v == "default":
            continue
        set_opts[k] = {"value": v, "signoz": OPTION_MAP.get(k, "check by hand")}
    info["options_set"] = set_opts
    info["raw_message"] = mon.get("message")
    info["options"] = mon.get("options")
    info["message"] = read_message((info["raw_message"] or "") + "\n" + (opts.get("escalation_message") or ""))
    info["tags"] = mon.get("tags", [])
    info["priority"] = mon.get("priority")
    if info.get("formula") is True and "formula_text" in info:
        # A formula monitor keeps the index and group-by of each named query in options.variables.
        def items(value):
            return value if isinstance(value, list) else []
        named = [v for v in items(opts.get("variables")) if isinstance(v, dict)]
        groups = [g for v in named for g in items(v.get("group_by")) if isinstance(g, dict)]
        info["group_by"] = sorted({g["facet"] for g in groups if isinstance(g.get("facet"), str)})
        info["indexes"] = sorted({i for v in named for i in items(v.get("indexes")) if isinstance(i, str)})
    info["multi_alert"] = bool(info.get("group_by")) or bool(mon.get("multi"))
    parsed_fields = {"id", "name", "type", "query", "message", "tags", "priority", "options"}
    info["source_fields"] = {k: v for k, v in mon.items() if k not in parsed_fields}
    if not info["unparsed"]:
        del info["unparsed"]
    return info


def fail(message):
    print(f"error: {message}", file=sys.stderr)
    return 2


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    try:
        if sys.argv[1] == "-":
            data = json.load(sys.stdin.buffer)
        else:
            with open(sys.argv[1], encoding="utf-8") as source:
                data = json.load(source)
    except (OSError, ValueError) as exc:
        return fail(f"could not read monitor JSON: {exc}")
    mons = data.get("monitors", data) if isinstance(data, dict) and "monitors" in data else data
    if isinstance(mons, dict):
        mons = [mons]
    # A monitor always has a text type and query. Anything else is some other file.
    if not isinstance(mons, list) or not all(
        isinstance(m, dict)
        and isinstance(m.get("type"), str)
        and isinstance(m.get("query"), str)
        and isinstance(m.get("options") or {}, dict)
        for m in mons
    ):
        return fail("not a Datadog monitor export (expected a monitor, a list of monitors, "
                    'or {"monitors": [...]}, each with a text "type" and "query")')
    if "--id" in sys.argv:
        position = sys.argv.index("--id") + 1
        if position >= len(sys.argv):
            return fail("--id needs a monitor id")
        want = sys.argv[position]
        ids = [str(m.get("id")) for m in mons]
        mons = [m for m in mons if str(m.get("id")) == want]
        if not mons:
            return fail(f"no monitor with id {want}. Ids in this file: {', '.join(ids)}")
    out = [read_monitor(m) for m in mons]
    summary = {}
    for o in out:
        summary[o["class"]] = summary.get(o["class"], 0) + 1
    print(json.dumps({
        "source_read_at_ms": time.time_ns() // 1_000_000,
        "monitors": out,
        "summary_by_class": summary,
    }, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
