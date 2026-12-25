"""Local endpoints, login, and a small stdio MCP client."""
import json
import os
import subprocess
import time
import urllib.request
import uuid
from urllib.parse import quote, urlparse

SIGNOZ = os.environ.get("EVAL_SIGNOZ_URL", "http://localhost:8080")
OTLP = os.environ.get("EVAL_OTLP_URL", "http://localhost:4318")
CLICKHOUSE = os.environ.get("EVAL_CLICKHOUSE_CONTAINER", "signoz-telemetrystore-clickhouse-0-0")
MCP_SERVER = os.environ.get("EVAL_MCP_SERVER", "signoz-mcp-server")
EMAIL = os.environ.get("EVAL_SIGNOZ_EMAIL", "admin@e2e.test")
PASSWORD = os.environ.get("EVAL_SIGNOZ_PASSWORD", "password123Z$")

for _url in (SIGNOZ, OTLP):
    if urlparse(_url).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise SystemExit(f"{_url} is not local. These scripts write fake data, so they accept only a local SigNoz.")


def api(method, path, body=None, token=None):
    headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})}
    data = None if body is None else json.dumps(body).encode()
    with urllib.request.urlopen(urllib.request.Request(SIGNOZ + path, data, headers, method=method), timeout=15) as r:
        return json.loads(r.read() or b"{}").get("data")


def create_api_key():
    """Log in and create an admin service account with an API key."""
    name = f"skill-evals-{uuid.uuid4().hex[:6]}"
    org = api("GET", f"/api/v2/sessions/context?email={quote(EMAIL)}&ref={quote(SIGNOZ)}")["orgs"][0]["id"]
    token = api("POST", "/api/v2/sessions/email_password", {"email": EMAIL, "password": PASSWORD, "orgId": org})["accessToken"]
    account = api("POST", "/api/v1/service_accounts", {"name": name}, token)["id"]
    role = next(r["id"] for r in api("GET", "/api/v1/roles", token=token) if r["name"] == "signoz-admin")
    api("POST", "/api/v1/service_account_roles", {"serviceAccountId": account, "roleId": role}, token)
    return api("POST", f"/api/v1/service_accounts/{account}/keys", {"name": name, "expiresAt": 0}, token)["key"]


def wait_ready(timeout=180):
    """Wait until SigNoz has its admin user and the collector accepts data."""
    deadline = time.time() + timeout
    while True:
        try:
            api("GET", f"/api/v2/sessions/context?email={quote(EMAIL)}&ref={quote(SIGNOZ)}")["orgs"][0]
            request = urllib.request.Request(f"{OTLP}/v1/traces", b"{}", {"Content-Type": "application/json"})
            return urllib.request.urlopen(request, timeout=5).close()
        except (OSError, LookupError, TypeError) as e:
            if time.time() > deadline:
                raise SystemExit(f"SigNoz is not ready: {e!r}")
            time.sleep(2)


def insert(table, rows):
    """Insert rows into ClickHouse, for data that no public API accepts."""
    subprocess.run(
        ["docker", "exec", "-i", CLICKHOUSE, "clickhouse-client", "--query", f"INSERT INTO {table} FORMAT JSONEachRow"],
        input="\n".join(map(json.dumps, rows)), text=True, check=True,
    )


class MCP:
    def __init__(self, key):
        env = dict(os.environ, SIGNOZ_URL=SIGNOZ, SIGNOZ_API_KEY=key, TRANSPORT_MODE="stdio", LOG_LEVEL="error")
        self.process = subprocess.Popen([MCP_SERVER], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)
        self.id = 0
        self.request("initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "skill-evals", "version": "0"}})
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def send(self, message):
        self.process.stdin.write(json.dumps(message) + "\n")
        self.process.stdin.flush()

    def request(self, method, params):
        self.id += 1
        self.send({"jsonrpc": "2.0", "id": self.id, "method": method, "params": params})
        for line in self.process.stdout:
            message = json.loads(line)
            if message.get("id") == self.id:
                return message
        raise RuntimeError("the MCP server exited")

    def call(self, tool, **args):
        """Return (is_error, structured_content, text)."""
        response = self.request("tools/call", {"name": tool, "arguments": {"searchContext": "eval workspace setup", **args}})
        result = response.get("result", response)
        text = "\n".join(c.get("text", "") for c in result.get("content", [])) or json.dumps(response.get("error", ""))
        return bool(result.get("isError") or "error" in response), result.get("structuredContent"), text

    def close(self):
        self.process.terminate()
        self.process.wait()
