"""Run with python3 -I -B tests/test_scan_datadog.py. Uses only temporary Git trees."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "scan_datadog.py"
SPEC = importlib.util.spec_from_file_location("scan_datadog", SCRIPT)
scanner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(scanner)


@unittest.skipUnless(os.name == "posix" and shutil.which("git", path=os.defpath), "needs Git on POSIX")
class ScanTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.git("init", "--quiet")

    def git(self, *args):
        env = {"PATH": os.defpath, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        return subprocess.check_output(["git", *args], env=env, cwd=self.repo)

    def track(self, files):
        for name, value in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(value if isinstance(value, bytes) else value.encode())
        self.git("add", "-f", "--", ".")

    def run_scan(self, root=None, code=0, env=None):
        result = subprocess.run(
            [sys.executable, "-I", str(SCRIPT), str(root or self.repo)],
            env=env, capture_output=True, cwd=self.base, timeout=25, text=True,
        )
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertNotIn("DO_NOT_ECHO", result.stdout)
        self.assertNotIn(str(self.repo), result.stdout)
        return json.loads(result.stdout)

    def test_scoped_inventory_includes_local_edits_only_on_tracked_paths(self):
        self.track({"shop/env/app.py": "import ddtrace", "other.js": "require('hot-shots')"})
        (self.repo / "shop/env/app.py").write_text("# context\nDD_SERVICE=DO_NOT_ECHO\nDD_SERVICE=y")
        (self.repo / "shop/untracked").write_text("import ddtrace")
        before = self.git("status", "--porcelain")
        result = self.run_scan(self.repo / "shop")
        self.assertEqual(result["tracked"], 1)
        self.assertEqual(result["findings"], [{"path": "env/app.py", "line": 2, "kind": "identity"}])
        self.assertEqual(before, self.git("status", "--porcelain"))

    def test_marker_families_and_deterministic_output(self):
        self.track({
            "deploy/values.yaml": "admission.datadoghq.com/enabled\nDD_ENV=DO_NOT_ECHO\n"
                                  "DD_TRACE_SAMPLE_RATE=1\nlogs_config:\nOTEL_SERVICE_NAME=x",
            "worker": "ddtrace-run worker.py\nDogStatsD()",
            "main.tf": 'resource "datadog_monitor" "lag" {}',
            "ui.ts": "import { datadogRum } from '@datadog/browser-rum'",
            "functions.yml": "AWS_LAMBDA_EXEC_WRAPPER: DO_NOT_ECHO",
            "agent.yaml": "openmetrics_endpoint: DO_NOT_ECHO\ncluster_check: true",
        })
        result = self.run_scan()
        self.assertEqual(result, self.run_scan())
        self.assertEqual(result["skipped"], {})
        self.assertEqual({hit["kind"] for hit in result["findings"]}, set(scanner.MARKERS))
        self.assertTrue(all(set(hit) == {"kind", "line", "path"} for hit in result["findings"]))

    def test_sensitive_generated_binary_and_large_files(self):
        files = {name: "DD_SERVICE=DO_NOT_ECHO" for name in (
            ".env", ".env.test", "vault/secret.txt", "credentials.json", "client.pem",
            "terraform.tfstate.backup", "prod.tfvars.json", "node_modules/dd/index.js",
            "dist/main.js", ".npmrc", "vendor/lib", ".ssh/config", "service-account-prod.json",
            ".env_private", "auth.json", "id_ecdsa", "etc/private.keytab",
        )}
        files.update({
            "bundle.yaml": "DD_SERVICE=x\n---\nkind: Secret\ndata: DO_NOT_ECHO\n",
            "kube.json": '{"kind": "Secret", "DD_SERVICE":"DO_NOT_ECHO"}',
            "inline": "-----BEGIN PRIVATE KEY-----\nDD_SERVICE=DO_NOT_ECHO",
            "binary": b"ddtrace\0", "legacy": b"DD_SERVICE=\xff",
            "huge": b"ddtrace" + b" " * scanner.MAX_FILE,
        })
        self.track(files)
        result = self.run_scan()
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["inspected"], 0)
        self.assertEqual(sum(result["skipped"].values()), len(files))
        self.assertEqual(result["skipped"]["sensitive"], 3)
        self.assertEqual(result["skipped"]["large"], 1)

    def test_kubernetes_injection_and_log_annotations_are_separate_clues(self):
        self.track({"deploy.yaml": "admission.datadoghq.com/js-lib.version: v5\n"
                                   "ad.datadoghq.com/checkout.logs: DO_NOT_ECHO"})
        hits = {x["kind"]: x["line"] for x in self.run_scan()["findings"]}
        self.assertEqual(hits["tracer"], 1)
        self.assertEqual(hits["logs_privacy"], 2)

    def test_existing_collectors_scrapes_and_wrapper_conflicts(self):
        self.track({
            "values.yaml": "kind: ServiceMonitor\nhostmetrics:\n  scrapers: {}",
            "deploy.yaml": "layers:\n  - Datadog-Extension\nDD_LAMBDA_HANDLER: DO_NOT_ECHO",
            "checks.yml": "conf.d/redisdb.d/conf.yaml\nprometheus_url: DO_NOT_ECHO",
            "scrape.yml": "conf.d/prometheus.d/conf.yaml",
            "conf.d/checkout.d/logs.yaml": "# log collection\nlogs:\n  - type: file",
        })
        clues = {(x["path"], x["kind"]): x["line"] for x in self.run_scan()["findings"]}
        self.assertEqual(clues[("values.yaml", "scrape")], 1)
        self.assertEqual(clues[("values.yaml", "integration")], 2)
        self.assertEqual(clues[("deploy.yaml", "lambda")], 2)
        self.assertEqual(clues[("checks.yml", "integration")], 1)
        self.assertEqual(clues[("checks.yml", "scrape")], 2)
        self.assertEqual(clues[("scrape.yml", "integration")], 1)
        self.assertEqual(clues[("scrape.yml", "scrape")], 1)
        self.assertEqual(clues[("conf.d/checkout.d/logs.yaml", "logs_privacy")], 2)

    def test_agent_check_directories_need_a_safe_configuration_section(self):
        redis = "agent/conf.d/redisdb.d/conf.yaml"
        scrape = "conf.d/openmetrics.d/order.yml"
        self.track({
            redis: "# settings\ninstances:\n  - host: DO_NOT_ECHO",
            scrape: "init_config: {}\ninstances: []",
            "conf.d/other.d/notes.yaml": "description: DO_NOT_ECHO",
            "conf.d/postgres.d/secret.yaml": "instances: []",
            "conf.d/mysql.d/conf.yaml": "kind: Secret\ninstances: []",
            "unrelated.yaml": "instances: []",
        })
        hits = {(h["path"], h["kind"], h["line"]) for h in self.run_scan()["findings"]}
        self.assertEqual(hits, {(redis, "integration", 2), (scrape, "integration", 1),
                                (scrape, "scrape", 1)})
        for folder, relative in (("agent/conf.d", "redisdb.d/conf.yaml"),
                                 ("agent/conf.d/redisdb.d", "conf.yaml"),
                                 ("agent/conf.d/./redisdb.d", "conf.yaml")):
            self.assertEqual(self.run_scan(f"{self.repo}/{folder}")["findings"],
                             [{"path": relative, "kind": "integration", "line": 2}])

    def test_replaced_directory_symlinks_hardlinks_deleted_files_and_fifo(self):
        self.track({name: "x" for name in ("app/code", "link", "copy", "removed", "pipe")})
        external = self.base / "outside"
        external.mkdir()
        (external / "code").write_text("import ddtrace")
        shutil.rmtree(self.repo / "app")
        (self.repo / "app").symlink_to(external, target_is_directory=True)
        for name in ("link", "copy", "removed", "pipe"):
            (self.repo / name).unlink()
        (self.repo / "link").symlink_to(external / "code")
        os.link(external / "code", self.repo / "copy")
        os.mkfifo(self.repo / "pipe")
        result = self.run_scan()
        self.assertEqual(result["findings"], [])
        self.assertEqual(sum(result["skipped"].values()), 5)

    def test_reject_unsafe_roots_without_leaking_paths(self):
        alias = self.base / "DO_NOT_ECHO"
        alias.symlink_to(self.repo, target_is_directory=True)
        for path in (alias, self.repo / ".git", self.base, self.repo / ".."):
            self.assertIn("error", self.run_scan(path, code=1))
        self.assertIn("error", self.run_scan("repo", code=2))

    def test_starting_inside_an_excluded_directory_cannot_bypass_filter(self):
        self.track({"secrets/nested/client.json": "DD_SERVICE=DO_NOT_ECHO"})
        self.assertIn("error", self.run_scan(self.repo / "secrets/nested", code=1))

    def test_git_environment_and_fsmonitor_cannot_run_project_helpers(self):
        self.track({"main": "ddtrace-run worker.py"})
        sentinel = self.base / "called"
        helper = self.base / "git"
        helper.write_text('#!/bin/sh\ntouch "' + str(sentinel) + '"\n')
        helper.chmod(0o700)
        self.git("config", "core.fsmonitor", str(helper))
        env = {"PATH": str(self.base) + ":" + os.defpath, "GIT_DIR": str(self.base),
               "GIT_TRACE": str(sentinel), "PYTHONPATH": str(self.repo)}
        self.assertEqual(self.run_scan(env=env)["inspected"], 1)
        self.assertFalse(sentinel.exists())

    def test_limits_are_visible(self):
        self.track({"a": "ddtrace OTEL_X", "b": "DD_ENV=DO_NOT_ECHO"})
        paths = scanner.tracked_paths(self.repo)
        fd = os.open(self.repo, os.O_DIRECTORY | os.O_RDONLY)
        self.addCleanup(os.close, fd)
        with patch.object(scanner, "MAX_FILES", 1):
            self.assertEqual(scanner.scan(fd, paths)["skipped"]["budget"], 1)
        with patch.object(scanner, "MAX_BYTES", 2):
            self.assertEqual(scanner.scan(fd, paths)["skipped"]["budget"], 2)
        with patch.object(scanner, "MAX_HITS", 1):
            result = scanner.scan(fd, paths)
            self.assertEqual(len(result["findings"]), 1)
            self.assertEqual(result["skipped"], {"budget": 1, "partial_file": 1})
        with patch.object(scanner, "MAX_LIST", 1), self.assertRaises(ValueError):
            scanner.tracked_paths(self.repo)


if __name__ == "__main__":
    unittest.main()
