#!/usr/bin/env python3
"""Compare one batch of grouped numeric aggregates on stdin. Never authorize a cutover."""

import json
import re
import sys
from decimal import Decimal, InvalidOperation, localcontext

LIMIT = 1024 * 1024


class InvalidInput(ValueError):
    """Only fixed reason codes may reach the report."""


def require(condition, reason):
    if not condition:
        raise InvalidInput(reason)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate_key")
    return result


def alias(value, prefix):
    return isinstance(value, str) and re.fullmatch(prefix + r"[1-9][0-9]{0,5}", value)


def group_name(value):
    return isinstance(value, str) and bool(value)


def number(value):
    # Bound precision and exponents before arithmetic or converting to fixed point.
    require(isinstance(value, Decimal) and value.is_finite()
            and len(value.as_tuple().digits) <= 30
            and -24 <= value.as_tuple().exponent <= 24, "invalid_number")
    return value


def check_plan(plan):
    require(isinstance(plan, dict) and plan, "empty_plan")
    for key, rule in plan.items():
        require(alias(key, "r") and isinstance(rule, dict) and set(rule) in (
            {"groups", "percent", "at_zero"}, {"groups", "absolute"}
        ), "invalid_requirement")
        groups = rule["groups"]
        require(isinstance(groups, list) and groups and all(group_name(g) for g in groups)
                and len(groups) == len(set(groups)), "invalid_groups")
        for field in rule.keys() - {"groups"}:
            require(number(rule[field]) >= 0, "negative_limit")


def check_side(side):
    require(isinstance(side, dict) and set(side) == {"batch", "complete", "values"}
            and alias(side["batch"], "b") and isinstance(side["complete"], bool)
            and isinstance(side["values"], dict), "invalid_result_set")
    for key, groups in side["values"].items():
        require(alias(key, "r") and isinstance(groups, dict), "invalid_result")
        for group, value in groups.items():
            require(group_name(group), "invalid_group")
            if value is not None:
                number(value)


def compare(rule, source, target):
    if source is None or target is None:
        if source is None and target is None:
            return {"status": "missing_both"}
        return {"status": "missing_source" if source is None else "missing_target"}
    delta = target - source
    result = {"delta": format(delta, "f")}
    if "absolute" in rule:
        within = abs(delta) <= rule["absolute"]
    elif source < 0 or target < 0:
        return {"status": "negative_count"}
    elif source == 0:
        within = abs(delta) <= rule["at_zero"]
    else:
        # Decide before rounding the display percentage.
        within = 100 * abs(delta) <= source * rule["percent"]
        result["percent"] = format(100 * delta / source, ".6f")
    result["status"] = "within" if within else "outside"
    return result


def reconcile(data):
    require(isinstance(data, dict) and set(data) == {"batch", "plan", "source", "target"}
            and alias(data["batch"], "b"), "invalid_batch")
    plan = data["plan"]
    check_plan(plan)
    issues = []
    for side in ("source", "target"):
        result = data[side]
        check_side(result)
        if result["batch"] != data["batch"]:
            issues.append(side + "_wrong_batch")
        if not result["complete"]:
            issues.append(side + "_partial")
    if issues:
        return {"status": "hold", "issues": issues}

    source, target = data["source"]["values"], data["target"]["values"]
    rows = {}
    expected = within = 0
    for key, rule in plan.items():
        left, right = source.get(key, {}), target.get(key, {})
        rows[key] = {}
        for group in rule["groups"]:
            row = compare(rule, left.get(group), right.get(group))
            rows[key][group] = row
            expected += 1
            within += row["status"] == "within"
        for group in (left.keys() | right.keys()) - set(rule["groups"]):
            rows[key][group] = {"status": "unexpected_group"}
            issues.append(key + "/" + group + "_unexpected")
    for key in sorted((source.keys() | target.keys()) - plan.keys()):
        issues.append(key + "_unplanned")
    return {
        "status": "within_limits" if within == expected and not issues else "hold",
        "expected": expected, "within": within, "issues": sorted(issues), "rows": rows,
    }


def main():
    try:
        require(len(sys.argv) == 1, "use_stdin_only")
        raw = sys.stdin.buffer.read(LIMIT + 1)
        require(len(raw) <= LIMIT, "oversize")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_int=Decimal,
                          parse_float=Decimal, parse_constant=Decimal)
        with localcontext() as ctx:
            ctx.prec = 100
            result = reconcile(data)
    except InvalidInput as exc:
        result = {"status": "invalid", "error": str(exc)}
    except (ValueError, InvalidOperation, RecursionError):
        result = {"status": "invalid", "error": "invalid_json"}
    print(json.dumps(result, sort_keys=True))
    return {"within_limits": 0, "hold": 1, "invalid": 2}[result["status"]]


if __name__ == "__main__":
    sys.exit(main())
