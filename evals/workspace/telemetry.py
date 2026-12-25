"""Synthetic telemetry for a demo shop, sent to a local SigNoz over OTLP/HTTP."""
import json
import math
import random
import time
import urllib.request
import uuid

from common import OTLP

R = random.Random(7)
NS = 1_000_000_000
SERVICES = ["frontend", "cartservice", "checkoutservice", "paymentservice", "shippingservice"]
MERCHANTS = ["acme-shoes", "blue-bottle", "cobalt-toys", "delta-books", "ember-grill"]
CARDS = ["visa", "mastercard", "amex", "discover"]
DECLINES = ["insufficient_funds", "expired_card", "fraud_suspected", "do_not_honor"]


def a(k, v):
    if isinstance(v, bool):
        return {"key": k, "value": {"boolValue": v}}
    if isinstance(v, int):
        return {"key": k, "value": {"intValue": str(v)}}
    if isinstance(v, float):
        return {"key": k, "value": {"doubleValue": v}}
    return {"key": k, "value": {"stringValue": str(v)}}


def res(service, **extra):
    base = {
        "service.name": service,
        "deployment.environment.name": "production",
        "deployment.environment": "production",
        "k8s.namespace.name": "shop",
        "k8s.cluster.name": "demo-1",
        "k8s.pod.name": f"{service}-7c9d-{'a' if R.random() < 0.6 else 'b'}",
        "service.version": "1.14.2",
    }
    base.update(extra)
    return {"attributes": [a(k, v) for k, v in base.items()]}


def post(kind, body):
    request = urllib.request.Request(f"{OTLP}/v1/{kind}", json.dumps(body).encode(), {"Content-Type": "application/json"})
    urllib.request.urlopen(request, timeout=60).close()


class Batch:
    def __init__(self):
        self.spans, self.logs, self.metrics = {}, {}, {}

    def span(self, service, name, kind, start, dur_ms, trace, parent="", attrs=None, error=None):
        sid = uuid.uuid4().hex[:16]
        self.spans.setdefault(service, []).append({
            "traceId": trace, "spanId": sid, "parentSpanId": parent, "name": name,
            "kind": {"internal": 1, "server": 2, "client": 3}[kind],
            "startTimeUnixNano": str(int(start)), "endTimeUnixNano": str(int(start + dur_ms * 1e6)),
            "attributes": [a(k, v) for k, v in (attrs or {}).items()],
            "status": {"code": 2, "message": error} if error else {"code": 0},
        })
        return sid

    def log(self, service, t, sev, body, trace="", span="", attrs=None, **resattrs):
        key = (service, tuple(sorted(resattrs.items())))
        self.logs.setdefault(key, []).append({
            "timeUnixNano": str(int(t)), "observedTimeUnixNano": str(int(t)), "severityText": sev,
            "severityNumber": {"DEBUG": 5, "INFO": 9, "WARN": 13, "ERROR": 17, "FATAL": 21}[sev],
            "body": {"stringValue": body}, "traceId": trace, "spanId": span,
            "attributes": [a(k, v) for k, v in (attrs or {}).items()],
        })

    def metric(self, service, name, unit, data, **resattrs):
        key = (service, tuple(sorted(resattrs.items())))
        self.metrics.setdefault(key, []).append({"name": name, "unit": unit, **data})

    def flush(self):
        if self.spans:
            post("traces", {"resourceSpans": [{"resource": res(s), "scopeSpans": [{"scope": {"name": "demo"}, "spans": v}]} for s, v in self.spans.items()]})
        if self.logs:
            post("logs", {"resourceLogs": [{"resource": res(s, **dict(x)), "scopeLogs": [{"scope": {"name": "demo"}, "logRecords": v}]} for (s, x), v in self.logs.items()]})
        if self.metrics:
            post("metrics", {"resourceMetrics": [{"resource": res(s, **{"k8s.pod.name": f"{s}-7c9d-a", **dict(x)}), "scopeMetrics": [{"scope": {"name": "demo"}, "metrics": v}]} for (s, x), v in self.metrics.items()]})
        self.__init__()


START = {}
COUNTERS = {}


def gauge(t, v, **at):
    return {"gauge": {"dataPoints": [{"asDouble": float(v), "timeUnixNano": str(int(t)), "attributes": [a(k, x) for k, x in at.items()]}]}}


def counter(key, t, inc, monotonic=True, absolute=None, **at):
    k = (key, tuple(sorted(at.items())))
    START.setdefault(k, t - NS)
    COUNTERS[k] = absolute if absolute is not None else COUNTERS.get(k, 0) + inc
    return {"dataPoints": [{"asDouble": float(COUNTERS[k]), "startTimeUnixNano": str(int(START[k])), "timeUnixNano": str(int(t)), "attributes": [a(kk, x) for kk, x in at.items()]}], "aggregationTemporality": 2, "isMonotonic": monotonic}


def hist(t, values, bounds, width_s, **at):
    counts = [0] * (len(bounds) + 1)
    for v in values:
        counts[next((i for i, b in enumerate(bounds) if v <= b), len(bounds))] += 1
    return {"histogram": {"aggregationTemporality": 1, "dataPoints": [{"startTimeUnixNano": str(int(t - width_s * NS)), "timeUnixNano": str(int(t)), "count": str(len(values)), "sum": float(sum(values)), "bucketCounts": [str(c) for c in counts], "explicitBounds": bounds, "attributes": [a(k, x) for k, x in at.items()]}]}}


BOUNDS = [0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]


def journey(b, t, incident):
    tr = uuid.uuid4().hex
    pay = R.lognormvariate(4.3, 0.4)  # ~75ms
    pay_err = R.random() < 0.012
    ship = R.lognormvariate(3.6, 0.3)
    cart = R.lognormvariate(3.0, 0.3)
    msg = "card declined by issuer"
    if incident:
        pay = R.uniform(2500, 5200)
        pay_err = R.random() < 0.45
        msg = "context deadline exceeded calling paymentservice"
    total = 40 + cart + pay + ship
    code = 500 if pay_err else 200
    amount = round(R.lognormvariate(3.9, 0.6), 2)
    card = R.choices(CARDS, [5, 3, 1.5, 0.5])[0]
    root = b.span("frontend", "HTTP POST /checkout", "server", t, total + 15, tr, attrs={"http.request.method": "POST", "http.route": "/checkout", "http.response.status_code": code, "url.path": "/checkout"}, error="checkout failed" if pay_err else None)
    c0 = b.span("frontend", "grpc oteldemo.CheckoutService/PlaceOrder", "client", t + 5e6, total + 5, tr, root, {"rpc.system": "grpc", "server.address": "checkoutservice"}, "checkout failed" if pay_err else None)
    co = b.span("checkoutservice", "oteldemo.CheckoutService/PlaceOrder", "server", t + 7e6, total, tr, c0, {"rpc.system": "grpc", "rpc.service": "oteldemo.CheckoutService", "app.order.amount": amount, "app.order.items.count": R.randint(1, 6), "app.payment.card_type": card}, msg if pay_err else None)
    c1 = b.span("checkoutservice", "oteldemo.CartService/GetCart", "client", t + 10e6, cart + 2, tr, co, {"rpc.system": "grpc", "server.address": "cartservice"})
    b.span("cartservice", "oteldemo.CartService/GetCart", "server", t + 11e6, cart, tr, c1, {"rpc.system": "grpc", "db.system": "redis"})
    t2 = t + (14 + cart) * 1e6
    c2 = b.span("checkoutservice", "oteldemo.PaymentService/Charge", "client", t2, pay + 2, tr, co, {"rpc.system": "grpc", "server.address": "paymentservice"}, msg if pay_err else None)
    ps = b.span("paymentservice", "oteldemo.PaymentService/Charge", "server", t2 + 1e6, pay, tr, c2, {"rpc.system": "grpc", "app.payment.card_type": card, "app.payment.amount": amount}, msg if pay_err else None)
    if not pay_err:
        t3 = t2 + (pay + 4) * 1e6
        c3 = b.span("checkoutservice", "oteldemo.ShippingService/ShipOrder", "client", t3, ship + 2, tr, co, {"rpc.system": "grpc", "server.address": "shippingservice"})
        b.span("shippingservice", "oteldemo.ShippingService/ShipOrder", "server", t3 + 1e6, ship, tr, c3, {"rpc.system": "grpc"})
        b.log("checkoutservice", t + total * 1e6, "INFO", f"order placed amount={amount}", tr, co)
    else:
        b.log("checkoutservice", t + total * 1e6, "ERROR", f"PlaceOrder failed: {msg}", tr, co, {"exception.type": "RpcError"})
        if incident:
            b.log("paymentservice", t2 + pay * 1e6, "ERROR", "upstream timeout: connection pool exhausted waiting for db connection", tr, ps, {"exception.type": "PoolTimeout"})
        else:
            b.log("paymentservice", t2 + pay * 1e6, "WARN", json.dumps({"message": "payment declined", "error": {"decline_reason": R.choices(DECLINES, [6, 3, 2, 1])[0], "code": 402}, "amount": amount}), tr, ps)
    return total / 1000, pay_err


def slot(b, t, width_s, scale, incident=False, flap=False):
    """One slot of telemetry covering [t-width, t] (seconds)."""
    tn = t * NS
    spread = lambda: tn - R.random() * width_s * NS
    requests = {}  # (service, method, status): durations in seconds
    fails = 0
    for _ in range(max(1, int(scale))):
        d, e = journey(b, spread() - 6 * NS, incident)
        status = 500 if e else 200
        requests.setdefault(("checkoutservice", "POST", status), []).append(d)
        requests.setdefault(("frontend", "POST", status), []).append(d + 0.015)
        fails += e
    for _ in range(max(1, int(scale * 2))):
        tr = uuid.uuid4().hex
        s0 = spread()
        d = R.lognormvariate(3.4, 0.5)
        bad = R.random() < 0.005
        r = b.span("frontend", "HTTP GET /cart", "server", s0, d + 10, tr, attrs={"http.request.method": "GET", "http.route": "/cart", "http.response.status_code": 503 if bad else 200}, error="cart unavailable" if bad else None)
        b.span("cartservice", "oteldemo.CartService/GetCart", "server", s0 + 2e6, d, tr, r, {"rpc.system": "grpc", "db.system": "redis"}, "redis timeout" if bad else None)
        status = 503 if bad else 200
        requests.setdefault(("frontend", "GET", status), []).append((d + 10) / 1000)
        requests.setdefault(("cartservice", "GET", status), []).append(d / 1000)
        if bad:
            b.log("cartservice", s0, "ERROR", "redis timeout after 500ms while reading cart", tr, "", {"exception.type": "RedisTimeout"})
    # withdrawals: merchant id only on the span
    for _ in range(max(1, int(scale / 4))):
        tr = uuid.uuid4().hex
        s0 = spread()
        m = R.choices(MERCHANTS, [6, 3, 2, 1, 1])[0]
        bad = R.random() < {"acme-shoes": 0.4, "blue-bottle": 0.25}.get(m, 0.08)
        sp = b.span("walletservice", "HTTP POST /withdraw", "server", s0, R.uniform(30, 200), tr, attrs={"http.request.method": "POST", "http.route": "/withdraw", "merchant.id": m, "http.response.status_code": 422 if bad else 200}, error="withdrawal rejected" if bad else None)
        if bad:
            b.log("walletservice", s0 + 5e7, "ERROR", "withdrawal failed: ledger rejected transfer", tr, sp)
            if R.random() < 0.3:
                b.log("walletservice", s0 + 6e7, "ERROR", "withdrawal failed: retry also rejected", tr, sp)
    # quoteservice answers HTTP and gRPC, and also starts traces of its own
    for _ in range(max(1, int(scale / 2))):
        bad = R.random() < 0.03
        b.span("quoteservice", "GET /quotes", "server", spread(), R.uniform(10, 60), uuid.uuid4().hex, attrs={"http.request.method": "GET", "http.route": "/quotes", "http.response.status_code": 500 if bad else 200}, error="quote store unavailable" if bad else None)
        bad = R.random() < 0.3
        b.span("quoteservice", "oteldemo.QuoteService/GetQuote", "server", spread(), R.uniform(200, 400), uuid.uuid4().hex, attrs={"rpc.system": "grpc", "rpc.service": "oteldemo.QuoteService"}, error="quote expired" if bad else None)
        b.span("quoteservice", "refresh-rates", "internal", spread(), R.uniform(900, 1500), uuid.uuid4().hex)
    for s in SERVICES:
        for _ in range(max(1, int(scale / 2))):
            b.log(s, spread(), "INFO", f"handled request in {R.randint(3, 90)}ms", "", "", {"http.route": "/healthz"})
        if R.random() < 0.3:
            b.log(s, spread(), "WARN", "slow downstream call, retrying")
        if R.random() < 0.5:
            b.log(s, spread(), "DEBUG", "cache refresh complete")
    if R.random() < 0.5:
        b.log("paymentservice", spread(), "ERROR", "timeout calling card processor after 3000ms", "", "", {"exception.type": "TimeoutError"})
    # metrics
    phase = t / 600.0
    for i, pod in enumerate(["cartservice-7c9d-a", "cartservice-7c9d-b"]):
        kw = {"k8s.pod.name": pod, "k8s.container.name": "cart"}
        b.metric("cartservice", "k8s.container.cpu_limit_utilization", "1", gauge(tn, 0.42 + 0.08 * math.sin(phase + i)), **kw)
        b.metric("cartservice", "k8s.container.memory_limit_utilization", "1", gauge(tn, 0.61 + 0.05 * math.sin(phase + i)), **kw)
    for s in SERVICES:
        kw = {"k8s.pod.name": f"{s}-7c9d-a"}
        b.metric(s, "k8s.pod.cpu.usage", "{cpu}", gauge(tn, 0.25 + 0.1 * math.sin(phase)), **kw)
        b.metric(s, "k8s.pod.memory.working_set", "By", gauge(tn, 2.6e8 + 2e7 * math.sin(phase)), **kw)
        b.metric(s, "k8s.container.restarts", "{restart}", gauge(tn, 1 if s == "shippingservice" else 0), **kw)
    for (s, method, status), seconds in requests.items():
        b.metric(s, "http.server.request.duration", "s", hist(tn, seconds, BOUNDS, width_s, **{"http.request.method": method, "http.response.status_code": status}))
    # searchservice serves more requests than any other service and reports them only as a metric
    b.metric("searchservice", "http.server.request.duration", "s", hist(tn, [R.uniform(0.01, 0.09) for _ in range(int(scale * 10))], BOUNDS, width_s, **{"http.request.method": "GET", "http.response.status_code": 200}))
    for i, h in enumerate(["prod-api-1", "prod-api-2", "prod-api-3"]):
        cpu = 0.38 + 0.05 * math.sin(phase + i)
        if h == "prod-api-3":
            cpu = 0.73 + 0.01 * math.sin(phase)
            if flap and int(t // 150) % 2 == 0:
                cpu = 0.83
        kw = {"host.name": h}
        b.metric("hostagent", "system.cpu.utilization", "1", gauge(tn, cpu), **kw)
        b.metric("hostagent", "system.memory.utilization", "1", gauge(tn, 0.55 + 0.03 * i), **kw)
        b.metric("hostagent", "system.disk.io", "By", {"sum": counter(f"disk{h}", tn, 5e6 * R.random(), direction="read")}, **kw)
    n = max(1, int(scale))
    b.metric("paymentservice", "payment.attempts", "{attempt}", {"sum": {"aggregationTemporality": 2, "isMonotonic": True, "dataPoints": counter("pay", tn, max(0, n - fails), outcome="success")["dataPoints"] + counter("pay", tn, fails + (1 if R.random() < 0.1 else 0), outcome="failed")["dataPoints"]}})
    for s in ["cartservice", "checkoutservice"]:
        for pod in (f"{s}-7c9d-a", f"{s}-7c9d-b"):
            b.metric(s, "app.cart.value", "USD", {"sum": counter("cart" + pod, tn, 0, monotonic=False, absolute=60 + 12 * math.sin(phase) + R.random() * 5)}, **{"k8s.pod.name": pod})
    b.metric("adservice", "jvm.memory.used", "By", gauge(tn, 3.1e8 + 6e7 * math.sin(phase * 3), **{"jvm.memory.type": "heap", "jvm.memory.pool.name": "G1 Old Gen"}))
    b.metric("adservice", "jvm.memory.limit", "By", gauge(tn, 5.4e8, **{"jvm.memory.type": "heap", "jvm.memory.pool.name": "G1 Old Gen"}))
    b.metric("adservice", "jvm.thread.count", "{thread}", gauge(tn, 41 + int(3 * math.sin(phase))))
    b.metric("adservice", "jvm.cpu.recent_utilization", "1", gauge(tn, 0.12 + 0.03 * math.sin(phase)))
    b.metric("adservice", "jvm.gc.duration", "s", hist(tn, [R.uniform(0.004, 0.06) for _ in range(3)], BOUNDS, width_s, **{"jvm.gc.name": "G1 Young Generation"}))
    b.metric("redis", "redis.memory.used", "By", gauge(tn, 7.2e7 + 4e6 * math.sin(phase)))
    b.metric("redis", "redis.memory.fragmentation_ratio", "1", gauge(tn, 1.34))
    b.metric("redis", "redis.clients.connected", "{client}", gauge(tn, 23))
    b.metric("redis", "redis.commands.processed", "{command}", {"sum": counter("rcmd", tn, 900 * width_s)})
    b.metric("redis", "redis.keyspace.hits", "{hit}", {"sum": counter("rhit", tn, 700 * width_s)})
    b.metric("redis", "redis.keyspace.misses", "{miss}", {"sum": counter("rmiss", tn, 60 * width_s)})
    for c in ["orders-consumer-1", "orders-consumer-2"]:
        b.metric("fraudservice", "kafka.consumer.fetch_rate", "1/s", gauge(tn, 4.2 + R.random(), **{"client-id": c}))
        b.metric("fraudservice", "kafka.consumer.commit_latency_avg", "ms", gauge(tn, 11 + 4 * R.random(), **{"client-id": c}))
        b.metric("fraudservice", "kafka.consumer.records_lag_max", "{record}", gauge(tn, 120 + 40 * R.random(), **{"client-id": c}))
    b.metric("frontend", "debug_request_id_total", "1", {"sum": {"aggregationTemporality": 2, "isMonotonic": True, "dataPoints": [counter("dbg", tn, 1, request_id=uuid.uuid4().hex[:12])["dataPoints"][0] for _ in range(4)]}})


def ai(b, t, model, llm, tools):
    tr = uuid.uuid4().hex
    tn = t * NS
    svc = "support-agent"
    root = b.span(svc, "invoke_agent support-triage", "internal", tn, 900 * llm + 120 * tools, tr, attrs={"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": "support-triage"})
    for i in range(llm):
        b.span(svc, f"chat {model}", "client", tn + i * 9e8, 700, tr, root, {"gen_ai.operation.name": "chat", "gen_ai.provider.name": "openai", "gen_ai.request.model": model, "gen_ai.response.model": model, "gen_ai.usage.input_tokens": R.randint(800, 9000), "gen_ai.usage.output_tokens": R.randint(100, 900)})
    for i in range(tools):
        b.span(svc, "execute_tool search_docs", "internal", tn + (llm * 9e8) + i * 1.2e8, 90, tr, root, {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": "search_docs"}, "tool timeout" if i == 7 else None)


def maybe_ai(b, t):
    ai(b, t, R.choice(["gpt-4o", "gpt-4o-mini"]), R.randint(2, 7), R.randint(1, 14))


def backfill():
    """Fill the last 6 hours, and the same hours one week ago: from 90 minutes before now to 7 hours after."""
    now = int(time.time())
    b = Batch()
    for m in range(-90, 7 * 60):
        slot(b, now - 7 * 86400 + m * 60, 60, 6)
        if m % 10 == 0:
            b.flush()
    b.flush()
    START.clear()
    COUNTERS.clear()
    for m in range(6 * 60, 0, -1):
        slot(b, now - m * 60, 60, 12 + 4 * math.sin(m / 57))
        if m % 23 == 0:
            maybe_ai(b, now - m * 60)
        if m % 5 == 0:
            b.flush()
    b.flush()


def emit_live(incident_start, incident_end, flap_end, stop_at=None):
    """Send one slot every 20 seconds until stop_at, or until interrupted."""
    n = 0
    while stop_at is None or time.time() < stop_at:
        t = int(time.time())
        b = Batch()
        try:
            slot(b, t, 20, 6, incident=incident_start <= t < incident_end, flap=t < flap_end)
            if n % 60 == 0:
                maybe_ai(b, t - 15)
            b.flush()
        except OSError as e:  # keep sending through a collector restart
            print("send failed:", repr(e)[:200], flush=True)
        n += 1
        time.sleep(max(1, 20 - (time.time() - t)))
