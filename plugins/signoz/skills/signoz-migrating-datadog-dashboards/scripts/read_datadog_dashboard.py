#!/usr/bin/env python3
"""Inventory a Datadog dashboard export.

Reads a Datadog dashboard JSON file and prints a flat, machine-readable
inventory: every widget with its queries, the metric names and tag keys those
queries use, the template variables they reference, and which widgets have no
SigNoz equivalent.

This is a reading aid. It locates names with pattern matching; it does not
validate Datadog query syntax and it translates nothing.

Usage:
    python3 read_datadog_dashboard.py dashboard.json            # full inventory
    python3 read_datadog_dashboard.py dashboard.json --summary  # names only
    python3 read_datadog_dashboard.py -                         # JSON on stdin

Standard library only.
"""

import argparse
import json
import re
import sys
import time

SUPPORTED_SOURCES = {"metrics", "logs", "spans"}

# Widget types that carry no query and become a text panel.
STATIC_TYPES = {"note", "free_text", "image", "iframe"}

# Widget types with no SigNoz panel, whatever they query.
UNSUPPORTED_TYPES = {
    "alert_graph", "alert_value", "manage_status", "check_status",
    "slo", "slo_list", "hostmap", "servicemap", "topology_map",
    "trace_service", "event_stream", "event_timeline", "funnel", "sankey",
    "run_workflow", "wildcard", "powerpack", "flame_graph", "cloud_cost_summary",
}

LEGACY_QUERY_KEYS = {
    "log_query": "logs",
    "apm_query": "spans",
    "rum_query": "rum",
    "network_query": "network",
    "process_query": "process",
    "event_query": "events",
    "security_query": "security_signals",
    "profile_metrics_query": "profiles",
    "audit_query": "audit",
    "apm_stats_query": "apm_stats",
}

STREAM_SOURCES = {
    "logs_stream": "logs",
    "trace_stream": "spans",
}

SPACE_AGGS = r"avg|sum|min|max|count\(v:[^)]*\)|count|median|histogram|p\d{1,2}(?:\.\d+)?"  # count(v: v>=0): distribution value filter

# <agg>:<metric>{<scope>} [by {<tags>}] [.modifier(...)]*
METRIC_RE = re.compile(
    r"(?:(?P<agg>\b(?:" + SPACE_AGGS + r")):)?"   # optional: Datadog defaults to avg
    r"(?P<metric>[A-Za-z_][\w.]*)"
    r"\{(?P<scope>[^}]*)\}"
    r"(?:\s*by\s*\{(?P<by>[^}]*)\})?"
    r"(?P<mods>(?:\.\w+\([^)]*\))*)"
)
MOD_RE = re.compile(r"\.(\w+)\(([^)]*)\)")
FUNC_RE = re.compile(r"\b([a-z_][a-z0-9_]*)\s*\(")
VAR_RE = re.compile(r"\$([A-Za-z_][\w.\-]*)")
QUOTED_RE = re.compile(r'"(?:\\.|[^"\\])*"')
SEARCH_KEY_RE = re.compile(r"(?<![\w.@$:/\-])(-?)(@?[A-Za-z_][\w.\-]*):")

MODIFIER_NAMES = {"as_count", "as_rate", "rollup", "fill"}


def scope_tag_keys(scope):
    """Tag keys used in a metric scope such as `env:prod,!host:a*,$svc`."""
    keys = []
    if not scope or scope.strip() == "*":
        return keys
    # `key IN (a,b)` and `key NOT IN (a,b)`
    for m in re.finditer(r"([A-Za-z_][\w.\-/]*)\s+(?:NOT\s+)?IN\s*\(", scope, re.I):
        keys.append(m.group(1))
    cleaned = re.sub(r"\b(?:NOT\s+)?IN\s*\([^)]*\)", " ", scope, flags=re.I)  # IN value lists hold no keys
    cleaned = re.sub(r"[()]", " ", cleaned)  # keep the terms of a Boolean group
    for part in re.split(r",|\bAND\b|\bOR\b", cleaned, flags=re.I):
        part = re.sub(r"^\s*(?:NOT\s+|!)", "", part.strip(), flags=re.I)
        if not part or part.startswith("$") or ":" not in part:
            continue
        key = part.split(":", 1)[0].strip()
        if key and key not in keys:
            keys.append(key)
    return keys


def parse_metric_string(text):
    """Find every `agg:metric{scope}` in a Datadog metric query string."""
    found = []
    for m in METRIC_RE.finditer(text):
        mods = {name: args.strip() for name, args in MOD_RE.findall(m.group("mods") or "")}
        by = [t.strip() for t in (m.group("by") or "").split(",") if t.strip()]
        entry = {
            "space_aggregator": m.group("agg") or "avg (implicit)",
            "metric": m.group("metric"),
            "scope": m.group("scope").strip(),
            "scope_tag_keys": scope_tag_keys(m.group("scope")),
            "group_by": by,
        }
        if "as_count" in mods:
            entry["as"] = "count"
        elif "as_rate" in mods:
            entry["as"] = "rate"
        if "rollup" in mods:
            entry["rollup"] = mods["rollup"]
        if "fill" in mods:
            entry["fill"] = mods["fill"]
        unread = sorted(set(mods) - MODIFIER_NAMES)
        if unread:
            entry["unread_modifiers"] = unread
        found.append(entry)

    stripped = METRIC_RE.sub("Q", text)
    functions = sorted(
        {f for f in FUNC_RE.findall(stripped) if f not in MODIFIER_NAMES}
    )
    # Anything left after removing queries, known function calls, numbers and
    # arithmetic is text this reader did not understand.
    leftover = FUNC_RE.sub("(", stripped)
    leftover = re.sub(r"'[^']*'|\"[^\"]*\"", "", leftover)  # quoted function arguments
    leftover = re.sub(r"[\sQ0-9.+\-*/(),]", "", leftover)
    unread = any("unread_modifiers" in entry for entry in found)
    return found, functions, ("full" if found and not leftover and not unread else "partial")


def template_vars(text):
    """Variable references as written, such as `host.value`; see declared_variable."""
    return sorted({m.group(1) for m in VAR_RE.finditer(text or "")})


def declared_variable(reference, declared):
    """The dashboard variable a reference names.

    Names can hold `-` and `.`, so `$Client-IP.value` is `Client-IP`, while
    `$env-web` is `env` followed by text unless `env-web` is declared.
    """
    names = [n for n in declared if re.match(re.escape(n) + r"(?![\w])", reference)]
    return max(names, key=len) if names else re.match(r"\w+", reference).group()


def search_keys(text):
    """Attribute and tag keys in a log or span search string."""
    keys = []
    unquoted = QUOTED_RE.sub('""', text or "")  # quoted text holds no keys
    for neg, key in SEARCH_KEY_RE.findall(unquoted):
        if key.lower() in {"http", "https"}:
            continue
        if key not in keys:
            keys.append(key)
    return keys


def event_query(source, body, name=None):
    """Normalise a logs/spans style query (current or legacy shape)."""
    search = body.get("search") or ""
    if isinstance(search, dict):  # the legacy heatmap event_query holds the search as plain text
        search = search.get("query", "")
    if not isinstance(search, str):
        search = ""
    compute = body.get("compute") or body.get("multi_compute") or {}
    computes = compute if isinstance(compute, list) else []
    if isinstance(compute, list):
        compute = compute[0] if compute else {}
    group_by = []
    gb = body.get("group_by") or []
    if isinstance(gb, dict):  # newest shape: {"fields": [...], "limit": N, "sort": {...}}
        gb = [{"facet": f, "limit": gb.get("limit"), "sort": gb.get("sort")} for f in gb.get("fields") or []]
    for g in gb:
        if isinstance(g, str):  # newer exports list bare facet names
            group_by.append({"facet": g, "limit": None, "sort": None})
            continue
        group_by.append({
            "facet": g.get("facet"),
            "limit": g.get("limit"),
            "sort": g.get("sort"),
        })
    return {
        "name": name or body.get("name"),
        "data_source": source,
        "supported": source in SUPPORTED_SOURCES,
        "search": search,
        "search_keys": search_keys(search),
        "compute": {
            "aggregation": compute.get("aggregation"),
            "measure": compute.get("metric") or compute.get("facet"),
            "interval": compute.get("interval"),
        },
        "group_by": group_by,
        "indexes": body.get("indexes") or ([body["index"]] if body.get("index") else []),
        "template_variables": template_vars(search),
        # Only the first aggregation is normalised above. With several, read the request by hand.
        "parse": "partial" if len(computes) > 1 else "full",
        **({"computes": computes} if len(computes) > 1 else {}),
    }


def metric_query(text, name=None, aggregator=None):
    parts, functions, status = parse_metric_string(text)
    return {
        "name": name,
        "data_source": "metrics",
        "supported": True,
        "raw": text,
        "metrics": parts,
        "functions": functions,
        "aggregator": aggregator,
        "template_variables": template_vars(text),
        "parse": status,
    }


def read_request(req):
    """Return (queries, formulas, display) for one widget request."""
    queries, formulas = [], []

    for q in req.get("queries") or []:
        source = q.get("data_source", "metrics")
        if source == "metrics":
            queries.append(metric_query(q.get("query", ""), q.get("name"), q.get("aggregator")))
        elif "search" in q or "compute" in q:
            queries.append(event_query(source, q, q.get("name")))
        else:
            queries.append({
                "name": q.get("name"), "data_source": source,
                "supported": source in SUPPORTED_SOURCES,
                "raw": q.get("query") or q.get("query_string"), "parse": "partial",
            })

    for f in req.get("formulas") or []:
        formulas.append({
            "formula": f.get("formula"),
            "alias": f.get("alias"),
            "limit": f.get("limit"),
            "conditional_formats": f.get("conditional_formats"),
            "cell_display_mode": f.get("cell_display_mode"),
            "number_format": f.get("number_format"),
        })

    if isinstance(req.get("q"), str):
        queries.append(metric_query(req["q"], aggregator=req.get("aggregator")))

    for key, source in LEGACY_QUERY_KEYS.items():
        if isinstance(req.get(key), dict):
            queries.append(event_query(source, req[key]))

    # distribution (and other singular forms): {"query": {"data_source": "metrics", "query": "..."}}
    # or an event query {"query": {"data_source": "spans", "search": ..., "compute": ...}}
    single = req.get("query")
    if isinstance(single, dict) and single.get("data_source") == "metrics" and "query" in single:
        queries.append(metric_query(single.get("query", ""), single.get("name"), single.get("aggregator")))
        single = None
    elif isinstance(single, dict) and ("search" in single or "compute" in single):
        queries.append(event_query(single.get("data_source", "logs"), single, single.get("name")))
        single = None

    # list_stream: {"query": {"data_source": "logs_stream", "query_string": ...}}
    stream = single
    if isinstance(stream, dict) and "data_source" in stream:
        source = STREAM_SOURCES.get(stream["data_source"], stream["data_source"])
        text = stream.get("query_string", "")
        queries.append({
            "name": None, "data_source": source,
            "supported": source in SUPPORTED_SOURCES,
            "search": text, "search_keys": search_keys(text),
            "sort": stream.get("sort"), "indexes": stream.get("indexes") or [],
            "columns": [c.get("field") for c in req.get("columns") or []],
            "stream": True, "template_variables": template_vars(text), "parse": "full",
        })

    display = {k: req[k] for k in (
        "display_type", "style", "on_right_yaxis", "response_format",
        "conditional_formats", "limit", "order_by", "aggregator", "sort", "order", "comparison",
        "change_type", "compare_to", "increase_good", "order_dir",
    ) if k in req}
    return queries, formulas, display


def widget_requests(definition):
    """Yield (slot, request) pairs, covering the array and keyed-object forms."""
    reqs = definition.get("requests")
    if isinstance(reqs, list):
        for i, r in enumerate(reqs):
            if isinstance(r, dict):
                yield str(i), r
    elif isinstance(reqs, dict):
        for slot, r in reqs.items():
            if isinstance(r, dict):
                yield slot, r
            elif isinstance(r, list):
                for i, item in enumerate(r):
                    if isinstance(item, dict):
                        yield "%s.%d" % (slot, i), item


WIDGET_DISPLAY_KEYS = (
    "yaxis", "right_yaxis", "markers", "events", "show_legend", "legend_layout",
    "legend_columns", "legend_size", "time", "custom_links", "precision",
    "custom_unit", "autoscale", "text_align", "timeseries_background",
    "has_search_bar", "style", "xaxis", "background_color", "font_size",
    "vertical_align", "hide_total", "show_tick", "tick_pos", "has_padding",
    "show_date_column", "show_message_column", "message_display",
)


def classify(wtype, queries):
    if wtype in STATIC_TYPES:
        return "static", None
    if wtype in UNSUPPORTED_TYPES:
        return "unsupported", "widget type '%s' has no SigNoz panel" % wtype
    if not queries:
        return "unsupported", "no readable query"
    bad = sorted({q["data_source"] for q in queries if not q.get("supported")})
    if bad and len(bad) == len({q["data_source"] for q in queries}):
        return "unsupported", "data source not stored in SigNoz: " + ", ".join(bad)
    if bad:
        return "partial", "some queries use unsupported data sources: " + ", ".join(bad)
    return "query", None


def walk(widgets, group_path, out):
    for w in widgets or []:
        definition = w.get("definition") or {}
        wtype = definition.get("type", "unknown")
        if wtype == "group":
            title = definition.get("title") or "(untitled group)"
            out["groups"].append({
                "id": w.get("id"),
                "title": title,
                "path": group_path,
                "layout": w.get("layout"),
                "layout_type": definition.get("layout_type"),
                "widget_count": len(definition.get("widgets") or []),
            })
            walk(definition.get("widgets"), group_path + [title], out)
            continue

        # A split graph keeps its graph, and so its requests, one level down.
        source = definition.get("source_widget_definition")
        if wtype != "split_group" or not isinstance(source, dict):
            source = definition
        queries, formulas, request_display = [], [], []
        for slot, req in widget_requests(source):
            q, f, d = read_request(req)
            for item in q:
                item["request"] = slot
            for item in f:
                item["request"] = slot
            queries += q
            formulas += f
            if d:
                d["request"] = slot
                request_display.append(d)

        # Several requests can each name their query "query1" (one series per
        # request). Make names unique so each becomes its own SigNoz query;
        # "original_name" keeps the Datadog name formulas refer to.
        names = [q.get("name") for q in queries if q.get("name")]
        if len(names) != len(set(names)):
            for q in queries:
                if q.get("name"):
                    q["original_name"] = q["name"]
                    q["name"] = "r%s_%s" % (q.get("request"), q["name"])
            for f in formulas:
                if f.get("formula"):
                    f["original_formula"] = f["formula"]
                    f["formula"] = re.sub(r"\b([A-Za-z_]\w*)\b",
                                          lambda m: "r%s_%s" % (f.get("request"), m.group(1))
                                          if m.group(1) in names else m.group(1), f["formula"])

        if wtype == "log_stream" and definition.get("query") is not None:
            text = definition.get("query", "")
            queries.append({
                "name": None, "data_source": "logs", "supported": True,
                "search": text, "search_keys": search_keys(text),
                "columns": definition.get("columns") or [],
                "sort": definition.get("sort"),
                "indexes": definition.get("indexes") or [], "stream": True,
                "template_variables": template_vars(text), "parse": "full",
            })

        status, reason = classify(wtype, queries)
        display_types = sorted({d["display_type"] for d in request_display if "display_type" in d})
        entry = {
            "id": w.get("id"),
            "type": wtype,
            "title": definition.get("title") or "",
            "group": group_path,
            "layout": w.get("layout"),
            "status": status,
            "queries": queries,
            "formulas": formulas,
            "request_display": request_display,
            "display": {k: (definition if k in definition else source)[k]
                        for k in WIDGET_DISPLAY_KEYS if k in definition or k in source},
        }
        if reason:
            entry["reason"] = reason
        notes = []
        if source is not definition:
            entry["split_config"] = definition.get("split_config")
            notes.append("split graph: one copy of the %s graph per value in split_config" % source.get("type", "source"))
        if len(display_types) > 1:
            notes.append("mixed display types: " + ", ".join(display_types))
        if any(d.get("on_right_yaxis") for d in request_display):
            notes.append("uses a right-hand y-axis")
        if definition.get("events") or source.get("events"):
            notes.append("has an event overlay")
        live_span = (definition.get("time") or source.get("time") or {}).get("live_span")
        if live_span:
            notes.append("pinned time span: " + live_span)
        if any(q.get("parse") == "partial" for q in queries):
            notes.append("at least one query was only partly parsed; read it by hand")
        if wtype in STATIC_TYPES:
            entry["content"] = definition.get("content") or definition.get("text") or definition.get("url")
        if notes:
            entry["notes"] = notes
        out["widgets"].append(entry)


def summarise(out):
    metrics, tags, sources, functions, var_use = {}, {}, {}, {}, {}
    for w in out["widgets"]:
        label = w["title"] or "%s #%s" % (w["type"], w["id"])
        for q in w["queries"]:
            src = q["data_source"]
            sources[src] = sources.get(src, 0) + 1
            for v in q.get("template_variables") or []:
                var_use.setdefault(v, [])
                if label not in var_use[v]:
                    var_use[v].append(label)
            for fn in q.get("functions") or []:
                functions[fn] = functions.get(fn, 0) + 1
            for m in q.get("metrics") or []:
                metrics.setdefault(m["metric"], set()).add(label)
                for key in m["scope_tag_keys"] + m["group_by"]:
                    tags.setdefault("metrics", set()).add(key)
            for key in q.get("search_keys") or []:
                tags.setdefault(src, set()).add(key)
            for g in q.get("group_by") or []:
                if isinstance(g, dict) and g.get("facet"):
                    tags.setdefault(src, set()).add(g["facet"])
            measure = (q.get("compute") or {}).get("measure")
            if measure:
                tags.setdefault(src, set()).add(measure)

    by_status = {}
    for w in out["widgets"]:
        by_status[w["status"]] = by_status.get(w["status"], 0) + 1

    return {
        "widget_count": len(out["widgets"]),
        "widgets_by_status": by_status,
        "widgets_by_type": _count(w["type"] for w in out["widgets"]),
        "queries_by_data_source": sources,
        "metrics": {name: sorted(used) for name, used in sorted(metrics.items())},
        "tag_keys_by_data_source": {src: sorted(keys) for src, keys in sorted(tags.items())},
        "functions": functions,
        "template_variable_usage": var_use,
        "unsupported_widgets": [
            {"title": w["title"], "type": w["type"], "reason": w.get("reason")}
            for w in out["widgets"] if w["status"] in ("unsupported", "partial")
        ],
    }


def _count(items):
    counts = {}
    for item in items:
        counts[item] = counts.get(item, 0) + 1
    return counts


def read_dashboard(doc):
    variables = []
    for v in doc.get("template_variables") or []:
        defaults = v.get("defaults")
        if defaults is None and v.get("default") is not None:
            defaults = [v["default"]]
        variables.append({
            "name": v.get("name"),
            "prefix": v.get("prefix"),
            "defaults": defaults or [],
            "available_values": v.get("available_values") or [],
        })
    out = {
        "dashboard": {
            "id": doc.get("id"),
            "title": doc.get("title"),
            "description": doc.get("description"),
            "layout_type": doc.get("layout_type"),
            "reflow_type": doc.get("reflow_type"),
            "tags": doc.get("tags") or [],
            "template_variables": variables,
            "template_variable_presets": [p.get("name") for p in doc.get("template_variable_presets") or []],
        },
        "groups": [],
        "widgets": [],
    }
    walk(doc.get("widgets"), [], out)
    declared = [v["name"] for v in variables if v["name"]]
    for w in out["widgets"]:
        for q in w["queries"]:
            if q.get("template_variables"):
                q["template_variables"] = sorted(
                    {declared_variable(r, declared) for r in q["template_variables"]})
    out["summary"] = summarise(out)
    # Put scope risks before the large widget list. The summary groups by
    # title, which can hide distinct panels with the same display name.
    unprefixed = {v["name"]: [] for v in variables if not v["prefix"] and v["name"]}
    if unprefixed:
        query_widgets = [w for w in out["widgets"] if w["queries"]]
        for widget in query_widgets:
            used = {v for q in widget["queries"] for v in q.get("template_variables") or []}
            for name in used.intersection(unprefixed):
                unprefixed[name].append(widget["id"])
        affected = {name: ids for name, ids in unprefixed.items() if ids}
        if affected:
            out["dashboard"]["selector_review"] = {
                "query_widgets": len(query_widgets),
                "unprefixed": affected,
            }
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("path", help="Datadog dashboard JSON file, or - for stdin")
    parser.add_argument("--summary", action="store_true", help="print only the dashboard header and summary")
    args = parser.parse_args(argv)

    try:
        raw = sys.stdin.read() if args.path == "-" else open(args.path, encoding="utf-8").read()
        doc = json.loads(raw)
    except (OSError, ValueError) as exc:
        print("error: could not read dashboard JSON: %s" % exc, file=sys.stderr)
        return 2
    if not isinstance(doc, dict) or "widgets" not in doc:
        print("error: not a Datadog dashboard export (no top-level 'widgets')", file=sys.stderr)
        return 2
    variables = doc.get("template_variables")
    if variables is not None and (
        not isinstance(variables, list)
        or not all(isinstance(v, dict) and isinstance(v.get("name"), str) for v in variables)
    ):
        print("error: expected template_variables to be a list of named definitions", file=sys.stderr)
        return 2

    out = read_dashboard(doc)
    if args.summary:
        out = {"dashboard": out["dashboard"], "groups": out["groups"], "summary": out["summary"]}
    out = {"source_read_at_ms": time.time_ns() // 1_000_000, **out}
    json.dump(out, sys.stdout, indent=2, default=list)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
