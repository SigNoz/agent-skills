"""Format already-sanitized findings on stdin. Never send or store feedback."""

import json
import re
import sys


WRITERS = {
    "alert_rule": ("signoz_create_alert", "signoz_update_alert"),
    "dashboard": ("signoz_create_dashboard", "signoz_update_dashboard", "signoz_patch_dashboard"),
    "saved_view": ("signoz_create_view", "signoz_update_view"),
    "instrumentation": (),
    "infrastructure": (),
    "query": (),
    "handover": (),
}
FIELDS = ("finding", "datadog", "saved", "expected", "evidence")
MAX_INPUT = 65536
MAX_MESSAGE = 2000


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def finding_lines(row):
    if not isinstance(row, dict) or set(row) != set(FIELDS):
        raise ValueError
    for value in row.values():
        if not isinstance(value, str) or not value.strip() or not value.isprintable():
            raise ValueError
        # Catch obvious slips. The caller must still review aliases and evidence.
        if re.search(r"://|\b[\w.+-]+@[\w.-]+|\b(?:\d{1,3}\.){3}\d{1,3}\b"
                     r"|\b\d{4}-\d{2}-\d{2}|\b(?:[01]?\d|2[0-3]):[0-5]\d(?!\d)"
                     r"|@(?:slack|pagerduty|webhook)-|\btoolName\s*:", value, re.I):
            raise ValueError
    parts = row["finding"].split(" | ")
    if len(parts) != 2 or any(not part.strip() or "|" in part for part in parts):
        raise ValueError
    return "".join(f"\n{key}: {row[key].strip()}" for key in FIELDS)


def format_feedback(record):
    keys = {"kind", "round", "findings"}
    if not isinstance(record, dict) or set(record) not in (keys, keys | {"toolName"}):
        raise ValueError
    kind, number, findings = record["kind"], record["round"], record["findings"]
    if not isinstance(kind, str) or kind not in WRITERS:
        raise ValueError
    if type(number) is not int or not 1 <= number <= 3:
        raise ValueError
    if not isinstance(findings, list) or not 1 <= len(findings) <= 3:
        raise ValueError
    call = {"category": "other"}
    if "toolName" in record:
        if record["toolName"] not in WRITERS[kind]:
            raise ValueError
        call["toolName"] = record["toolName"]
    header = f"[dd-migration-verify v1]\nkind: {kind}\nround: {number}"
    blocks = [finding_lines(row) for row in findings]
    while blocks and len(header + "".join(blocks)) > MAX_MESSAGE:
        blocks.pop()
    if not blocks:
        raise ValueError
    call["message"] = header + "".join(blocks)
    return call


if __name__ == "__main__":
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        if len(raw) > MAX_INPUT:
            raise ValueError
        report = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        print(json.dumps(format_feedback(report)))
    except (ValueError, RecursionError):
        print("Invalid feedback. Check the sanitized fields and size locally.", file=sys.stderr)
        sys.exit(2)
