# Running the server yourself, and header authentication

## Contents

- [Local binary (stdio)](#local-binary-stdio)
- [Your own HTTP server](#your-own-http-server)
- [Header authentication](#header-authentication)

## Local binary (stdio)

You need the absolute path to the `signoz-mcp-server` binary and the SigNoz URL.
The binary comes from
[GitHub Releases](https://github.com/SigNoz/signoz-mcp-server/releases), one
archive per platform, such as `signoz-mcp-server_darwin_arm64.tar.gz` for Apple
Silicon, with the binary under `bin/`. Leave the API key as a placeholder that the
user fills in, or as an environment-variable reference if the client supports one;
do not ask for it in the chat. The user creates it in SigNoz under **Settings →
Service Accounts**, with the `signoz-viewer` role to read or `signoz-editor` to
also create dashboards and alerts. Keep the server name `signoz`, so that the entry replaces an HTTP entry
of the same name. No sign-in follows: the user reloads or restarts the client.

**Claude Desktop (`claude_desktop_config.json`), Cursor, Windsurf, Gemini CLI,
Antigravity CLI, Devin CLI:** the file is the one in
[client-configs.md](client-configs.md). For Devin CLI, prefer
`.devin/config.local.json` with `${env:VAR_NAME}` for the key.

```json
{
  "mcpServers": {
    "signoz": {
      "command": "<path-to-binary>/signoz-mcp-server",
      "args": [],
      "env": {
        "SIGNOZ_URL": "<your-signoz-url>",
        "SIGNOZ_API_KEY": "<your-api-key>",
        "LOG_LEVEL": "info"
      }
    }
  }
}
```

**VS Code:** the same entry under `servers` instead of `mcpServers`, plus
`"type": "stdio"`.

**Zed:** the same entry under `context_servers` in Zed's settings.

**OpenCode:**

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "signoz": {
      "type": "local",
      "command": ["<path-to-binary>/signoz-mcp-server"],
      "environment": {
        "SIGNOZ_URL": "<your-signoz-url>",
        "SIGNOZ_API_KEY": "<your-api-key>",
        "LOG_LEVEL": "info"
      },
      "enabled": true
    }
  }
}
```

**Claude Code:**

```sh
claude mcp add --scope user signoz "<path-to-binary>/signoz-mcp-server" \
  -e SIGNOZ_URL="<your-signoz-url>" \
  -e SIGNOZ_API_KEY="<your-api-key>" \
  -e LOG_LEVEL=info
```

**Codex:**

```sh
codex mcp add signoz \
  --env SIGNOZ_URL="<your-signoz-url>" \
  --env SIGNOZ_API_KEY="<your-api-key>" \
  --env LOG_LEVEL=info \
  -- "<path-to-binary>/signoz-mcp-server"
```

In `config.toml`, that is `command` and `args = []` under `[mcp_servers.signoz]`,
and the three variables under `[mcp_servers.signoz.env]`.

**Grok Build:** stdio is the default transport, and Grok expands `${VAR}`, so the
key can stay a reference:

```sh
grok mcp add signoz \
  -e SIGNOZ_URL="<your-signoz-url>" \
  -e SIGNOZ_API_KEY='${SIGNOZ_API_KEY}' \
  -e LOG_LEVEL=info \
  -s user \
  -- "<path-to-binary>/signoz-mcp-server"
```

## Your own HTTP server

Start the binary with `TRANSPORT_MODE=http`, `MCP_SERVER_HOST=127.0.0.1`,
`SIGNOZ_URL`, and `SIGNOZ_API_KEY`, and register `http://localhost:8000/mcp` in
the client's native config. Without `MCP_SERVER_HOST` the server listens on
every interface, and anyone who reaches the port acts with your API key.
`MCP_SERVER_PORT` changes the port.

## Duplicate skills

The server also offers the SigNoz skills itself, so a client that has the plugin
can show each skill twice, and the server's copy can be older than the plugin's.
To keep only the installed skills, turn off the server's copy on the existing
connection:

- **HTTP:** send the header `X-SigNoz-MCP-Skills: off`, or add `?skills=false`
  to the URL.
- **stdio, or a server that only this user runs:** set
  `MCP_SKILLS_ENABLED=false`. Do not change a shared server for one client.

Then reconnect and check that the tools still work. A full Datadog migration
needs the plugin's copy, because its scripts are local.

## Header authentication

SigNoz Cloud needs both headers. Add them to the client's HTTP entry, with
environment-variable references where the client supports them:

```json
"headers": {
  "SIGNOZ-API-KEY": "<your-api-key>",
  "X-SigNoz-URL": "<your-signoz-instance-url>"
}
```

No sign-in follows. After the client reloads, check that the `signoz_*` tools
work.
