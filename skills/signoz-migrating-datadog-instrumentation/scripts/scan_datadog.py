#!/usr/bin/env python3
"""Find the first line of each telemetry marker family per tracked working file."""

import json
import os
import re
import select
import shutil
import stat
import subprocess
import sys
import time
from collections import Counter

MAX_LIST = 4 * 1024 * 1024
MAX_FILES = 20000
MAX_FILE = 1024 * 1024
MAX_BYTES = 32 * MAX_FILE
MAX_HITS = 500

EXCLUDED = {
    ".git", ".ssh", ".aws", ".kube", ".docker", ".terraform", ".venv", "venv",
    "node_modules", "vendor", "dist", "build", "target", "generated", "__pycache__",
    ".netrc", ".npmrc", ".pypirc", "kubeconfig", "id_rsa", "id_ed25519", "id_dsa",
    "id_ecdsa", "auth.json", ".git-credentials", ".envrc",
}
SENSITIVE = re.compile(
    r"secret|credential|password|passwd|api[_-]?key|token|service[_-]?account.*\.json$"
    r"|\.env(?:$|[._-])|\.tf(state|vars)|\.(key|keytab|pem|pfx|p12|crt|cer|der|jks|kdbx|gpg|asc)$"
)
PRIVATE_CONTENT = re.compile(
    rb"""["']?kind["']?\s*:\s*["']?Secret\b|-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----""", re.I
)
MARKERS = {
    "tracer": r"dd[-_]?trace|datadog[./-](?:trac|apm|configure)|dd-java-agent|"
              r"admission\.datadoghq\.com/[\w-]+-lib\.version",
    "identity": r"\bDD_(?:SERVICE|ENV|VERSION|TAGS)\b|tags\.datadoghq\.com",
    "agent": r"datadog[-_. ]?agent|datadog:|datadog\.yaml|DD_(?:AGENT|APM|SITE)|"
             r"(?:ad|admission)\.datadoghq\.com|additional_endpoints",
    "statsd": r"(?:dog)?statsd|hot-shots|datadog-go|datadog\.api\.metric",
    "sampling_context": r"DD_TRACE_|propagation_style|sampling_rules|traceparent|x-datadog-",
    "logs_privacy": r"logs_config|logs_enabled|DD_LOGS_|processing_rules|mask_sequences|"
                    r"redact|filelog|ad\.datadoghq\.com/[\w.-]+\.logs\b",
    "otel": r"opentelemetry|OTEL_|otelcol|otlp|datadog/connector",
    "scrape": r"openmetrics_endpoint|prometheus_url|prometheus_scrape|prometheus\.io/scrape|"
              r"\b(?:openmetrics|prometheus)\.d\b|"
              r"\bscrape_configs\b|\b(?:ServiceMonitor|PodMonitor)\b",
    "lambda": r"\bAWS_LAMBDA_EXEC_WRAPPER\b|\bDD_LAMBDA_HANDLER\b|datadog[-_]lambda|"
              r"datadog[-_]extension|serverless-plugin-datadog|datadog-cdk-constructs",
    "integration": r"\b(?:hostmetrics|kubeletstats|k8s_cluster|kafkametrics)\b|"
                   r"\b(?:mysql|postgres|redisdb|mongo|kafka|openmetrics|prometheus)\.d\b|"
                   r"\b(?:cluster_check|clusterChecks|collect_default_metrics)\b",
    "iac": r"datadog_(?:monitor|dashboard|logs|slo|integration|synthetics|service_level)"
           r"|datadog/datadog|datadogoperator",
    "dependencies": r"datadoghq\.com|@datadog/|datadog[_-](?:rum|ci|lambda)|"
                    r"DD_(?:PROFILING|APPSEC|RUM|RUNTIME_METRICS)|conf\.d/|process_config",
}
PATTERNS = {kind: re.compile(pattern, re.I) for kind, pattern in MARKERS.items()}
CHECK_PATH = re.compile(r"(?:^|/)conf\.d/([^/]+)\.d/[^/]+\.ya?ml$", re.I)
CHECK_SECTION = re.compile(r"^[ \t]*(?:init_config|instances|ad_identifiers|logs)[ \t]*:", re.M)


def tracked_paths(root):
    git = shutil.which("git", path=os.defpath)
    if not git:
        raise ValueError
    env = {
        "PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": "", "GIT_TERMINAL_PROMPT": "0",
        "LC_ALL": "C",
    }
    args = [
        git, "--no-pager", "--no-optional-locks", "-c", "core.fsmonitor=false",
        "-c", "core.hooksPath=/dev/null", "ls-files", "--cached", "-z", "--", ".",
    ]
    with subprocess.Popen(args, cwd=root, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        data = bytearray()
        deadline = time.monotonic() + 15
        try:
            while len(data) <= MAX_LIST:
                remaining = max(0, deadline - time.monotonic())
                if not remaining or not select.select([proc.stdout], [], [], remaining)[0]:
                    raise ValueError
                block = os.read(proc.stdout.fileno(), 65536)
                if not block:
                    if proc.wait(timeout=remaining):
                        raise ValueError
                    paths = data.decode("utf-8", "surrogateescape").split("\0")
                    return list(dict.fromkeys(paths[:-1]))
                data.extend(block)
            raise ValueError
        finally:
            if proc.poll() is None:
                proc.kill()


def open_directory(start, parts):
    """Walk one component at a time. A tracked directory can become a symlink."""
    fd = os.dup(start)
    try:
        for part in parts:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


def read_file(root_fd, parts, remaining):
    parent = open_directory(root_fd, parts[:-1])
    try:
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    finally:
        os.close(parent)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            return None, "unsafe"
        if info.st_size > MAX_FILE:
            return None, "large"
        if info.st_size > remaining:
            return None, "budget"
        with open(fd, "rb", closefd=False) as stream:
            return stream.read(min(MAX_FILE, remaining) + 1), None
    finally:
        os.close(fd)


def scan(root_fd, paths, root_suffix=""):
    hits, skipped = [], Counter()
    remaining, inspected = MAX_BYTES, 0
    for index, path in enumerate(paths):
        if index >= MAX_FILES or remaining <= 0 or len(hits) >= MAX_HITS:
            skipped["budget"] += len(paths) - index
            break
        parts = path.split("/")
        if (not path.isprintable() or len(path) > 512 or
                any(p in ("", ".", "..") or p.lower() in EXCLUDED
                    or SENSITIVE.search(p.lower()) for p in parts)):
            skipped["excluded"] += 1
            continue
        try:
            data, reason = read_file(root_fd, parts, remaining)
        except OSError:
            skipped["unavailable_or_unsafe"] += 1
            continue
        if reason:
            skipped[reason] += 1
            continue
        remaining -= len(data)
        if len(data) > MAX_FILE or remaining < 0:
            skipped["budget"] += 1
            continue
        if b"\0" in data or not data:
            skipped["binary_or_empty"] += 1
            continue
        if PRIVATE_CONTENT.search(data):
            skipped["sensitive"] += 1
            continue
        try:
            content = data.decode("utf-8")
        except UnicodeError:
            skipped["non_utf8"] += 1
            continue
        inspected += 1
        # The integration name often occurs only in the directory. Cite a
        # real configuration section and apply the same privacy checks first.
        check = CHECK_PATH.search(f"{root_suffix}/{path}")
        for kind, pattern in PATTERNS.items():
            match = pattern.search(content)
            if check and not match and (kind == "integration" or (
                    kind == "scrape" and check.group(1).lower() in {"openmetrics", "prometheus"})):
                match = CHECK_SECTION.search(content)
            if check and not match and kind == "logs_privacy":
                match = re.search(r"^[ \t]*logs[ \t]*:", content, re.M)
            if match:
                if len(hits) >= MAX_HITS:
                    skipped["partial_file"] += 1
                    break
                hits.append({"path": path, "line": content.count("\n", 0, match.start()) + 1,
                             "kind": kind})
    return {"tracked": len(paths), "inspected": inspected, "skipped": skipped, "findings": hits}


def main():
    if (len(sys.argv) != 2 or not os.path.isabs(sys.argv[1]) or os.name != "posix"
            or os.open not in os.supports_dir_fd or not hasattr(os, "O_NOFOLLOW")):
        print('{"error":"Use a physical absolute directory path on a supported POSIX host."}')
        return 2
    root = sys.argv[1]
    try:
        parts = [p for p in root.split("/") if p not in ("", ".")]
        if not parts or ".." in parts or any(
            part.lower() in EXCLUDED or SENSITIVE.search(part.lower()) for part in parts
        ):
            raise ValueError
        base = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
        try:
            root_fd = open_directory(base, parts)
        finally:
            os.close(base)
        try:
            # A scan can start inside conf.d or one of its check directories.
            # Keep this context local. Findings stay relative to the approved root.
            result = scan(root_fd, tracked_paths(root), "/".join(parts[-2:]))
        finally:
            os.close(root_fd)
    except (OSError, ValueError, subprocess.SubprocessError):
        print('{"error":"Cannot list tracked files. Narrow the scope or inspect the relevant files directly."}')
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
