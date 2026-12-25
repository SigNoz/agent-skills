#!/usr/bin/env python3
"""Fill an empty local SigNoz with the workspace that the skill evals expect. See README.md."""
import json
import time
from pathlib import Path

import resources
import telemetry
import usage_and_audit
from common import MCP, SIGNOZ, create_api_key, wait_ready

STATE = Path(__file__).parent / "state.json"


def clock(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def main():
    wait_ready()
    key = create_api_key()
    print("sending 6 hours of telemetry", flush=True)
    telemetry.backfill()
    usage_and_audit.seed_usage()
    usage_and_audit.seed_audit()
    print("creating channels, alert rules, dashboards, and views", flush=True)
    mcp = MCP(key)
    try:
        resources.create_all(mcp)
    finally:
        mcp.close()
    # The rules need a few healthy evaluations before the incident, so that its alerts are transitions.
    start = int(time.time()) + 360
    end, flap_end = start + 480, start + 720
    STATE.touch(mode=0o600)
    STATE.write_text(json.dumps({"url": SIGNOZ, "api_key": key, "incident_start": clock(start), "incident_end": clock(end), "cpu_flapping_end": clock(flap_end)}, indent=1) + "\n")
    print(f"payment incident from {clock(start)} to {clock(end)}. Run the evals after {clock(flap_end + 120)}, and leave this running.", flush=True)
    telemetry.emit_live(start, end, flap_end)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
