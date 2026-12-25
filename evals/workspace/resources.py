"""The channels, policy, alert rules, dashboards, and views that the evals refer to."""


def create_all(mcp):
    """Create everything through the MCP server, and stop at the first failure."""

    def do(tool, **args):
        error, _, text = mcp.call(tool, **args)
        if error:
            raise RuntimeError(f"{tool} failed: {text[:600]}")

    PD = lambda d, n: do("signoz_create_notification_channel", name=n, displayName=d, test=False, config={"kind": "pagerduty", "spec": {"url": f"https://example.invalid/{n}", "routingKey": "R0000000000000000000000000000000", "severity": "critical", "sendResolved": True}})
    WH = lambda d, n: do("signoz_create_notification_channel", name=n, displayName=d, test=False, config={"kind": "webhook", "spec": {"url": f"https://example.invalid/{n}", "sendResolved": True}})
    SL = lambda d, n: do("signoz_create_notification_channel", name=n, displayName=d, test=False, config={"kind": "slack", "spec": {"apiUrl": f"https://example.invalid/{n}", "channel": f"#{n}", "sendResolved": True}})
    SL("staging-alerts", "staging-alerts")
    PD("test pager send resolved", "test-pager-send-resolved")
    PD("Primary On-call", "primary-on-call")
    WH("checkout-pager", "checkout-pager")
    WH("ops-audit", "ops-audit")
    do("signoz_create_notification_policy", name="Checkout critical", expression='team == "checkout" && severity == "critical"', channels=["checkout-pager"], description="Checkout team pages", tags=["checkout"])

    def tq(name, expr, agg="count()", group=None, disabled=False):
        s = {"name": name, "signal": "traces", "stepInterval": 60, "aggregations": [{"expression": agg}], "filter": {"expression": expr}, "disabled": disabled}
        if group:
            s["groupBy"] = [{"name": group, "fieldContext": "resource", "fieldDataType": "string"}]
        return {"type": "builder_query", "spec": s}

    def rule(alert, atype, queries, sel, tiers, unit="", labels=None, ann=None, window="5m0s", **cond):
        do("signoz_create_alert", alert=alert, alertType=atype, ruleType=cond.pop("ruleType", "threshold_rule"), schemaVersion="v2alpha1",
           evaluation={"kind": "rolling", "spec": {"evalWindow": window, "frequency": "1m0s"}}, notificationSettings={"usePolicy": False},
           condition={"thresholds": {"kind": "basic", "spec": tiers}, "compositeQuery": {"queryType": "builder", "panelType": "graph", "unit": unit, "queries": queries}, "selectedQueryName": sel, **cond},
           labels=labels or {}, annotations=ann or {"summary": alert, "description": "{{$value}} crossed {{$threshold}}"})

    entry = "(isEntryPoint = true OR isRoot = true)"
    rule("High Error Rate - Checkout", "TRACES_BASED_ALERT",
         [tq("A", f"service.name = 'checkoutservice' AND has_error = true AND {entry}", disabled=True), tq("B", f"service.name = 'checkoutservice' AND {entry}", disabled=True),
          {"type": "builder_formula", "spec": {"name": "F1", "expression": "A * 100 / B", "legend": "error %"}}], "F1",
         [{"name": "critical", "target": 5, "op": "above", "matchType": "at_least_once", "channels": ["test pager send resolved"]}], "percent", {"team": "checkout"})
    rule("RED - p99 Latency > 2s by Service", "TRACES_BASED_ALERT",
         [tq("A", entry, "p99(duration_nano)", "service.name")], "A",
         [{"name": "warning", "target": 2, "targetUnit": "s", "op": "above", "matchType": "on_average", "channels": ["staging-alerts"]}], "ns")
    rule("CPU High - prod-api-3", "METRIC_BASED_ALERT",
         [{"type": "builder_query", "spec": {"name": "A", "signal": "metrics", "stepInterval": 60, "aggregations": [{"metricName": "system.cpu.utilization", "timeAggregation": "avg", "spaceAggregation": "avg"}], "filter": {"expression": "host.name = 'prod-api-3'"}}}], "A",
         [{"name": "warning", "target": 80, "targetUnit": "percent", "op": "above", "matchType": "at_least_once", "channels": ["staging-alerts"]}], "percentunit", window="1m0s")
    rule("Error Log Volume Spike", "LOGS_BASED_ALERT",
         [{"type": "builder_query", "spec": {"name": "A", "signal": "logs", "stepInterval": 60, "aggregations": [{"expression": "count()"}], "filter": {"expression": "severity_text = 'ERROR' AND service.name = 'paymentservice'"}, "groupBy": [{"name": "service.name", "fieldContext": "resource", "fieldDataType": "string"}]}}], "A",
         [{"name": "warning", "target": 5, "op": "above", "matchType": "at_least_once", "channels": ["staging-alerts"]}])
    rule("Guarded p99 - paymentservice", "TRACES_BASED_ALERT",
         [{"type": "builder_query", "spec": {"name": "A", "signal": "traces", "stepInterval": 60, "aggregations": [{"expression": "p99(duration_nano)"}, {"expression": "count()"}], "filter": {"expression": "service.name = 'paymentservice'"}, "having": {"expression": "count() > 50"}}}], "A",
         [{"name": "critical", "target": 1, "targetUnit": "s", "op": "above", "matchType": "at_least_once", "channels": ["staging-alerts", "test pager send resolved"]}], "ns")
    rule("Frontend request rate anomaly", "METRIC_BASED_ALERT",
         [{"type": "builder_query", "spec": {"name": "A", "signal": "metrics", "stepInterval": 60, "aggregations": [{"metricName": "http.server.request.duration.count", "timeAggregation": "rate", "spaceAggregation": "sum"}], "filter": {"expression": "service.name = 'frontend'"}, "functions": [{"name": "anomaly", "args": [{"name": "z_score_threshold", "value": 3}]}]}}], "A",
         [{"name": "warning", "target": 3, "op": "outside_bounds", "matchType": "at_least_once", "channels": ["staging-alerts"]}], ruleType="anomaly_rule", seasonality="daily")
    rule("Shipping p99 latency", "TRACES_BASED_ALERT",
         [tq("A", f"service.name = 'shippingservice' AND {entry}", "p99(duration_nano)")], "A",
         [{"name": "warning", "target": 3, "targetUnit": "s", "op": "above", "matchType": "at_least_once", "channels": ["staging-alerts"]}], "ns")

    def panel(name, kind, signal, agg, filt, group=None, unit="", limit=None):
        spec = {"name": "A", "signal": signal, "aggregations": [agg], "filter": {"expression": filt}, "disabled": False}
        if group:
            spec["groupBy"] = [{"name": group, "fieldContext": "resource", "fieldDataType": "string", "signal": signal}]
            spec["limit"] = 100
            spec["order"] = [{"key": {"name": "__result" if signal == "metrics" else agg.get("expression")}, "direction": "desc"}]
            spec["legend"] = "{{" + group + "}}"
        fmt = {"formatting": {"unit": unit}} if unit else {}
        return {"kind": "Panel", "spec": {"display": {"name": name, "description": ""}, "plugin": {"kind": kind, "spec": fmt},
                "queries": [{"kind": "time_series" if kind != "signoz/NumberPanel" else "scalar", "spec": {"plugin": {"kind": "signoz/BuilderQuery", "spec": spec}}}]}}

    def grid(title, items):
        return {"kind": "Grid", "spec": {"display": {"title": title, "collapse": {"open": True}}, "items": [{"x": x, "y": y, "width": w, "height": h, "content": {"$ref": f"#/spec/panels/{p}"}} for p, x, y, w, h in items]}}

    def dash(name, desc, panels, layouts):
        do("signoz_create_dashboard", schemaVersion="v6", tags=[{"key": "team", "value": "platform"}], spec={"display": {"name": name, "description": desc}, "panels": panels, "layouts": layouts, "variables": [], "duration": "1h"})

    T = "signoz/TimeSeriesPanel"
    met = lambda n, ta, sa: {"metricName": n, "timeAggregation": ta, "spaceAggregation": sa}
    dash("API Monitoring", "Traffic and latency for the shop API", {
        "req": panel("Request Rate", T, "traces", {"expression": "rate()"}, entry, "service.name", "reqps"),
        "lat": panel("Request Latency", T, "traces", {"expression": "p99(duration_nano)"}, entry, "service.name", "ns")},
        [grid("Overview", [("req", 0, 0, 12, 6)]), grid("Latency", [("lat", 0, 0, 12, 6)])])
    dash("Service Health", "Service health for the shop namespace", {
        "cpu": panel("CPU Usage", T, "metrics", met("k8s.pod.cpu.usage", "avg", "sum"), "k8s.namespace.name = 'shop'", "service.name"),
        "err": panel("Errored Spans", T, "traces", {"expression": "count()"}, "has_error = true", "service.name")},
        [grid("Overview", [("cpu", 0, 0, 6, 6), ("err", 6, 0, 6, 6)])])
    dash("Host Overview", "Hosts behind the shop API", {
        "cpu": panel("CPU", T, "metrics", met("system.cpu.utilization", "avg", "avg"), "host.name EXISTS", "host.name", "percentunit"),
        "disk": panel("Disk IO", T, "metrics", met("system.disk.io", "rate", "sum"), "host.name EXISTS", "host.name", "By"),
        "mem": panel("Memory", T, "metrics", met("system.memory.utilization", "avg", "avg"), "host.name EXISTS", "host.name", "percentunit")},
        [grid("Hosts", [("cpu", 0, 0, 12, 6), ("disk", 0, 6, 12, 6), ("mem", 0, 12, 12, 6)])])
    dash("Kafka Consumers", "Consumer lag and throughput", {
        "lag": panel("Consumer Lag", T, "metrics", met("kafka.consumer.records_lag_max", "max", "max"), "service.name = 'fraudservice'", "service.name"),
        "fetch": panel("Throughput", T, "metrics", met("kafka.consumer.fetch_rate", "avg", "sum"), "service.name = 'fraudservice'", "service.name")},
        [grid("Consumers", [("lag", 0, 0, 6, 6), ("fetch", 6, 0, 6, 6)])])

    do("signoz_import_dashboard", path="redis/redis-overview.json")

    def view(name, display, source, spec):
        do("signoz_create_view", name=name, source=source, schemaVersion="v2", spec={"displayName": display, **spec})

    lst = lambda sig, f: {"panelType": "list", "requestType": "raw", "queries": [{"type": "builder_query", "spec": {"name": "A", "signal": sig, "filter": {"expression": f}, "limit": 100, "order": [{"key": {"name": "timestamp"}, "direction": "desc"}]}}],
                          "selectedFields": [{"name": "service.name", "fieldContext": "resource", "fieldDataType": "string", "signal": sig}, {"name": "name", "fieldContext": "span", "fieldDataType": "string", "signal": sig}] if sig == "traces" else []}
    view("checkout-errors", "checkout-errors", "traces", lst("traces", "service.name = 'checkoutservice' AND has_error = true"))
    view("slow-checkout", "slow-checkout", "traces", lst("traces", "service.name = 'checkoutservice' AND duration_nano > 500000000"))
    view("payment-error-logs", "Payment error logs", "logs", lst("logs", "service.name = 'paymentservice' AND severity_text = 'ERROR'"))
    view("wallet-withdrawals", "Wallet withdrawals", "traces", lst("traces", "service.name = 'walletservice'"))
