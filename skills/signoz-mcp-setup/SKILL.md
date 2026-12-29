---
name: signoz-mcp-setup
description: >
  Initialize or repair SigNoz MCP server configuration for Agent Plugins v1,
  Claude Code, Codex, Cursor, VS Code/GitHub Copilot, Claude Desktop, Gemini
  CLI, Devin CLI, Grok Build, Windsurf, Zed, Antigravity CLI, OpenCode, or
  another MCP client. Use this skill before any SigNoz docs, query, dashboard,
  alert, or view workflow when `signoz_*` tools are unavailable, or when the
  user says "setup SigNoz MCP", "configure SigNoz plugin", "wrong region",
  "change SigNoz region", "MCP auth failed", "duplicate SigNoz skills", or asks
  to connect SigNoz Cloud or a self-hosted MCP endpoint, even if they do not
  mention the plugin.
metadata:
  argument-hint: <client, SigNoz Cloud region, MCP URL, or self-hosted /mcp URL>
---

# Setting up the SigNoz MCP server

One plugin folder can hold registration files for several clients, and each
client reads only its own. Editing the wrong file changes nothing, and a second
entry elsewhere leaves two SigNoz servers. Finish with one working SigNoz server
in the user's client, unless the user asks for another.

## 1. Identify the client

Use the client the user named. Otherwise infer it from the agent or editor that
runs this skill, never from the files on disk. If it is still unclear, ask before
you change a config.

Then pick the first row that matches the package the client loaded, whatever other
files are in the same folder.

| Client | Where its SigNoz endpoint lives |
|---|---|
| Claude Code with the marketplace plugin | a plugin option in `~/.claude/settings.json` |
| Cursor with the plugin | `.signoz_cursor_mcp.json` in the plugin root |
| Grok Build | `[mcp_servers.signoz]` in Grok's own config |
| Codex, VS Code, or another client that installed the plugin as an Agent Plugins v1 package (the root `plugin.json` declares the Agent Plugins schema) | `mcp.json` in the plugin root |
| Any other client, or one of these without the plugin | the client's own (native) MCP config |

The plugin root is two folders above this skill's folder. With an Agent Plugins v1
package, use the native config instead only when the user asks for it or step 3
rules out `mcp.json`.

Read that client's section in
[references/client-configs.md](references/client-configs.md), not the whole file.
It says where to look, what to write, and how the user finishes.

## 2. Check the state

Call `signoz_list_services` with `timeRange: "1h"` and `limit: 1`. An empty list
is a success. Do not judge the connection by the docs tools
(`signoz_search_docs`, `signoz_fetch_doc`): they answer without access to the
user's SigNoz.

If the tools are missing or the call fails, look for the endpoint where the
client's section says. Ignore the plugin-root `mcp.json` and
`.signoz_*_mcp.json` files unless step 1 chose one, even if a search finds them.
Native files such as `.vscode/mcp.json` and `.cursor/mcp.json` do count for their
client.

- **Working:** when a returned service has a `webUrl`, compare its host with the
  workspace the user means. If it is another one, such as `localhost` when they
  asked for SigNoz Cloud, say so and go to step 3, as you do when they ask for a
  different region or URL. Otherwise continue with their original request.
- **Working, but skills appear twice or are missing:** read "Duplicate skills" in
  [references/stdio-and-headers.md](references/stdio-and-headers.md).
- **Not set up** (no entry, or a URL with `not-setup`): go to step 3.
- **Configured but not working:** if the user gave a new region or URL, go to
  step 3. Otherwise say that the server is configured but not connected, and ask
  the user to check the region or MCP URL, because a wrong region also shows up as
  an authentication error. Leave the endpoint as it is until they answer, and give
  the sign-in from step 5 in the same reply in case it is right.

Do not call the SigNoz HTTP API in place of the MCP server. If a tool is missing
or rejects parameters that a SigNoz skill describes, have the user update the
server instead of trying old parameters.

`401` / `UNAUTHORIZED` means that the credential is missing, invalid, or
expired. A `403` that says the instance is not served by this endpoint means a
wrong region or URL: go to step 3. `PERMISSION_DENIED` from a tool call means
that the role is too low, so signing in again does not help: follow the advice
in the result, such as a filter that a restricted role can query. If that does
not solve it, tell the user which access is missing and stop. Reading needs
viewer, writing dashboards and alerts needs editor or admin, and managing
notification channels needs admin, as does creating API keys by default. Someone
with that role can do the task or issue a separate key with the lowest role that
works.

## 3. Resolve the endpoint

Take the region or URL from the request, or ask for one: a SigNoz Cloud region
(`us`, `us2`, `eu`, `eu2`, `in`, `in2`; SigNoz shows it under **Settings →
Ingestion**), a Cloud MCP URL, or a self-hosted URL such as
`http://localhost:8000/mcp`.

- **Cloud:** the URL is `https://mcp.<region>.signoz.cloud/mcp`, with the region
  in lowercase. Accept a region code, "United States" (`us`), "Europe" (`eu`),
  "India" (`in`), an `ingest.<region>.signoz.cloud` address, or the MCP host. A
  code outside the list may be a new region: ask the user to confirm it.
  `/mcp/server-card` on that host shows its endpoint before sign-in. It does not
  show the region of a workspace or prove access.
- **A workspace URL** such as `https://acme.signoz.cloud` does not contain the
  region. Do not guess; ask for it.
- **Self-hosted:** use the `/mcp` URL as given. With only a SigNoz URL, the user
  still needs an MCP server to run: read the reference below.
- **Agent Plugins v1 `mcp.json`** accepts `https://` for any host, and `http://`
  only for `localhost` or a loopback IP. For any other `http://` URL, leave that
  file unchanged, tell the user why, and use the client's native config.

When you ask for the region, say where to find it, and that a wrong one fails as
an authentication error.

Do not ask for an API key. Cloud asks for it during sign-in, and a self-hosted
HTTP server holds its own. Tell the user that it comes from a service account under
**Settings → Service Accounts**.

Read [references/stdio-and-headers.md](references/stdio-and-headers.md) only when
the user runs the MCP server themselves (stdio or HTTP), sees every skill twice,
or asks for header authentication, or when the client cannot use HTTP or complete
OAuth.

## 4. Apply it

- Look for a SigNoz entry in every scope the client has, and edit it in place;
  with several, edit the one that takes precedence. If there is none, write to the
  user-level config, or to the project when the user wants to share it.
- Edit a native config only when the user named that client or it is clearly the
  active one. Create one only when the user asked to configure that client.
- Change only the SigNoz entry, and preserve every other server and setting. The
  server is named `signoz`, except in the Claude Code plugin (`mcp`). Do not
  rename it.
- Write the plain URL, without a `${...}` wrapper.
- Never write an API key, a token, or an auth header into a tracked project file,
  and never ask the user to paste one into the chat. Use OAuth, a user-level
  config, an environment-variable reference, or a command that the user runs.

If you cannot edit the file or run the command, give the user the exact change
and do not say that it is done.

## 5. Finish

Say that the endpoint is configured, then give the finish step from the client's
section. For SigNoz Cloud, the browser sign-in asks for the SigNoz workspace URL
and a service account API key. A self-hosted HTTP endpoint needs no sign-in unless
its server runs with `OAUTH_ENABLED=true`.

If the client still uses the old endpoint after a reload, a plugin setting, an
environment variable, or a config of higher precedence overrides it.

Keep the reply short. Leave out file paths, placeholders, variable names, and file
contents unless the user asked for them or has to make the change. Never show a
key.
