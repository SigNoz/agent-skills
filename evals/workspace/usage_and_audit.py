"""Cost Meter usage and audit events, inserted into ClickHouse because no public API accepts them."""
import hashlib
import json
import random
import time
import uuid

from common import insert

# service: (share of volume, ingestion key id). paymentservice has 6.5 of 14 parts.
USAGE = {
    "frontend": (3.0, "k-web"), "cartservice": (1.2, "k-web"), "checkoutservice": (2.1, "k-web"),
    "paymentservice": (6.5, "k-pay"), "shippingservice": (0.7, "k-web"), "walletservice": (0.5, "k-pay"),
}
METERS = [
    ("signoz.meter.log.size", "By", 9e8), ("signoz.meter.log.count", "{log}", 9e5),
    ("signoz.meter.span.size", "By", 5e8), ("signoz.meter.span.count", "{span}", 7e5),
    ("signoz.meter.metric.datapoint.count", "{datapoint}", 2.2e6), ("signoz.meter.metric.datapoint.size", "By", 3e8),
]


def seed_usage():
    """Hourly usage for the last 7 days, up to the last complete hour."""
    r = random.Random(3)
    end = int(time.time()) // 3600 * 3600
    rows = []
    for hour in range(end - 7 * 86400, end, 3600):
        for service, (weight, key) in USAGE.items():
            for metric, unit, base in METERS:
                labels = json.dumps({"__name__": metric, "service.name": service, "deployment.environment": "production", "signoz.workspace.key.id": key}, separators=(",", ":"))
                rows.append({
                    "temporality": "Delta", "metric_name": metric, "description": "", "unit": unit, "type": "Sum", "is_monotonic": True, "labels": labels,
                    "fingerprint": int(hashlib.sha256(labels.encode()).hexdigest()[:15], 16), "unix_milli": (hour + 1800) * 1000, "value": round(base * weight * (0.8 + 0.4 * r.random())),
                })
    insert("signoz_meter.distributed_samples", rows)


CHECKOUT_DASHBOARD = "019f0000-0000-7000-8000-00000000c4ec"  # deleted, so no tool can name it
# hours ago, who, verb, outcome, kind, id
AUDIT = [
    (70, "dana@demo.test", "create", "success", "dashboard", CHECKOUT_DASHBOARD),
    (20, "dana@demo.test", "delete", "success", "dashboard", CHECKOUT_DASHBOARD),
    (44, "lee@demo.test", "update", "success", "rule", "r-1"),
    (43, "lee@demo.test", "update", "success", "rule", "r-1"),
    (30, "dana@demo.test", "create", "success", "rule", "r-2"),
    (6, "sam@demo.test", "delete", "failure", "rule", "r-1"),
]
PAST = {"create": "created", "update": "updated", "delete": "deleted"}


def seed_audit():
    logs, resources = [], []
    for hours, who, verb, outcome, kind, object_id in AUDIT:
        t = time.time_ns() - hours * 3600 * 10**9
        bucket = t // 10**9 // 1800 * 1800
        resource = {"service.name": "signoz", "signoz.resource.kind": kind, "signoz.resource.id": object_id}
        fingerprint = ";".join(f"{k}={resource[k]}" for k in sorted(resource))
        failed = outcome == "failure"
        message = f"{who} failed to {verb} {kind} ({object_id}): forbidden" if failed else f"{who} {PAST[verb]} {kind} ({object_id})"
        attributes = {"signoz.audit.verb": verb, "signoz.audit.outcome": outcome, "signoz.principal.email": who, "signoz.principal.type": "user"}
        resources.append({"labels": json.dumps(resource, separators=(",", ":")), "fingerprint": fingerprint, "seen_at_ts_bucket_start": bucket})
        logs.append({
            "ts_bucket_start": bucket, "resource_fingerprint": fingerprint, "timestamp": t, "observed_timestamp": t, "id": f"{t:020d}-{uuid.uuid4().hex[:8]}",
            "trace_id": "", "span_id": "", "trace_flags": 0, "severity_text": "ERROR" if failed else "INFO", "severity_number": 17 if failed else 9,
            "body": {"message": message}, "scope": {"name": "signoz.audit", "version": "", "attributes": {}},
            "attributes": {**attributes, **({"exception.type": "forbidden"} if failed else {})}, "resource": {"attributes": resource}, "event_name": f"signoz.audit.{verb}",
        })
    insert("signoz_audit.distributed_logs_resource", resources)
    insert("signoz_audit.distributed_logs", logs)
