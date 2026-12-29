# Client configuration

Read only the section for the client from step 1 of SKILL.md. `<mcp-url>` is the
endpoint from step 3.

## Contents

- Plugin installs: [Claude Code plugin](#claude-code-plugin),
  [Cursor plugin](#cursor-plugin),
  [Agent Plugins v1 package](#agent-plugins-v1-package)
- [Codex](#codex)
- [VS Code / GitHub Copilot](#vs-code--github-copilot)
- [Grok Build](#grok-build)
- [Claude Desktop](#claude-desktop)
- [Devin CLI](#devin-cli)
- Other native configs: [Claude Code](#claude-code-without-the-plugin),
  [Cursor](#cursor-without-the-plugin), [Gemini CLI](#gemini-cli),
  [Windsurf](#windsurf-now-devin-desktop), [Antigravity CLI](#antigravity-cli),
  [OpenCode](#opencode), [Zed](#zed), [any other client](#any-other-client)

## Claude Code plugin

The endpoint is a plugin option that survives plugin updates.
`.signoz_claude_mcp.json` is a read-only template with the placeholder
`${user_config.SIGNOZ_MCP_URL}`: never edit it, or the `mcp.json` next to it.

1. Get the exact ID of the enabled SigNoz plugin from
   `claude plugin list --json`.
2. In `~/.claude/settings.json`, change only this option, whatever scope the
   plugin was installed in. Claude Code ignores `pluginConfigs` in project and
   local settings. Without the option, the default is the `us` Cloud endpoint.

   ```json
   {
     "pluginConfigs": {
       "signoz@<marketplace>": {
         "options": { "SIGNOZ_MCP_URL": "<mcp-url>" }
       }
     }
   }
   ```

3. Managed settings and `--settings` override this file. If one of them sets the
   option, name it and have its owner change it; do not claim that your edit took
   effect.

The user can make the same change in `/plugin` → SigNoz → **Customize**.

**Finish:** run `/reload-plugins`, then `/mcp`, select the `signoz` plugin's `mcp`
server (`plugin:signoz:mcp`), and authenticate.

## Cursor plugin

`.signoz_cursor_mcp.json` in the plugin root ships with
`https://mcp.${SIGNOZ_REGION:-not-setup}.signoz.cloud/mcp`, which Cursor fills in
from the region picked at install. While that template is there, the server is not
set up if the user picked **self-hosted** or no region. To set or change the
endpoint, replace the whole `url` value with `<mcp-url>` and keep the `signoz`
key. A plugin update can reset the file; run this skill again if it does.

**Finish:** reload the window, then authenticate `signoz` in Tools & MCP if
prompted.

## Agent Plugins v1 package

Replace only `url` in the plugin-root `mcp.json`, and keep `$schema`, the `signoz`
key, and `type`:

```json
{
  "$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json",
  "mcpServers": {
    "signoz": { "type": "streamable-http", "url": "<mcp-url>" }
  }
}
```

Do not add a native entry for the same client, which would register a second
server; Codex is the exception below. If the file is missing, do not create it. A
plugin update can reset it to `https://not-setup/mcp`; run this skill again if it
does.

**Finish:** reload the plugin if the client does not pick up the change, then use
the client's own MCP sign-in for `signoz`.

## Codex

Check `codex mcp get signoz --json` first: a native `signoz` entry overrides the
plugin. Without one, read the plugin-root `mcp.json`.

- Update `mcp.json` as described under
  [Agent Plugins v1 package](#agent-plugins-v1-package), and also a native entry
  if one exists. Without the plugin, use only the native entry.
- If step 3 rules out `mcp.json`, leave it unchanged and use only the native entry.
- If the user reports that the endpoint keeps resetting or wants it to last, set
  both. The plugin files live in a versioned cache that each update rebuilds from
  placeholders, while the native entry is in the user's Codex config and stays.

The native entry comes from `codex mcp add signoz --url <mcp-url>`, or in
`~/.codex/config.toml`:

```toml
[mcp_servers.signoz]
url = "<mcp-url>"
```

Verify the effective URL with `codex mcp get signoz` or `codex mcp list`.

**Finish:** restart Codex if the server does not appear. For SigNoz Cloud, run
`codex mcp login signoz`, then check `/mcp`. For a self-hosted endpoint without
OAuth, skip the login and check `/mcp`.

## VS Code / GitHub Copilot

With the plugin installed as an Agent Plugins v1 package, follow [that
section](#agent-plugins-v1-package), unless step 3 rules out `mcp.json` or the
user asks for the native config: then leave `mcp.json` unchanged and use the
native config below. When you switch to the native config and `mcp.json` holds a
working URL, first have the user disable the plugin's server in VS Code, or
queries can still reach its workspace. If the user says that an earlier setup
added a duplicate native `signoz` entry by accident, remove only that entry. Two
registrations alone do not prove that one is an accident.

The native config is `.vscode/mcp.json` in the workspace, or the user file that
**MCP: Open User Configuration** opens:

```json
{
  "servers": {
    "signoz": { "type": "http", "url": "<mcp-url>" }
  }
}
```

**Finish:** open Copilot Chat in Agent mode, approve `signoz` if prompted, and
sign in for SigNoz Cloud.

## Grok Build

Do not edit the plugin's `.signoz_grok_mcp.json`, and do not read it to learn the
state. It defaults to the `us` Cloud endpoint or to an exported `SIGNOZ_MCP_URL`,
which is enough for a one-off or CI run. A `[mcp_servers.signoz]` entry in Grok's
own config replaces it and survives plugin updates.

Look for that entry with `grok mcp list`, or in this order of precedence:
`./.grok/config.toml`, `<repo-root>/.grok/config.toml`, `~/.grok/config.toml`.
Edit the first file that has it, because a change in a lower one has no effect. To
add it or update it in place:

```sh
grok mcp add signoz -t http <mcp-url> -s user
```

Use `-s project` to write `./.grok/config.toml` for the team. The TOML form is
`[mcp_servers.signoz]` with `url = "<mcp-url>"` and `enabled = true`.

Grok also loads servers from `~/.claude.json`, `~/.cursor/mcp.json`, and
`.mcp.json`, next to the plugin's. If the user sees duplicate SigNoz tools or the
wrong endpoint, look for a second `signoz` in `grok mcp doctor`; the entry above
replaces both.

**Finish:** run `/mcps`, press `r` to reload, select `signoz`, and press `i` to
sign in for SigNoz Cloud. Check with `grok mcp doctor signoz`.

## Claude Desktop

- **SigNoz Cloud, or a self-hosted URL that is reachable from the internet:**
  **Customize → Connectors → + Add → Add custom connector** (**Settings →
  Connectors** in older versions), then enter `<mcp-url>`. On Team and
  Enterprise plans, an owner adds it in the organization settings first.
- **`localhost`, VPN, or a private network:** connectors run from Anthropic's
  cloud and cannot reach it. Use a local binary, as in
  [stdio-and-headers.md](stdio-and-headers.md).

`claude_desktop_config.json` is only for a local binary with `command`, `args`,
and `env`. Never put a remote `url` in it.

**Finish:** connect the connector and sign in. After a change to
`claude_desktop_config.json`, restart Claude Desktop.

## Devin CLI

Scopes, highest precedence first:

1. `.devin/config.local.json` in the project (not committed)
2. `.devin/config.json` in the project (shared with the team)
3. `~/.config/devin/config.json`, or `%APPDATA%\devin\config.json` on Windows

Edit the first file that has a `signoz` entry. If several have one, tell the user
which wins, and ask whether to update it or remove it so that a lower one applies.
If none has one, use the user-level file, unless the user asks for a project one.

```json
{
  "mcpServers": {
    "signoz": { "url": "<mcp-url>" }
  }
}
```

**Finish:** start a new session. For SigNoz Cloud, run `devin mcp login signoz`.

## Claude Code without the plugin

`claude mcp get signoz` shows an existing entry and its scope. To change it, edit
that entry's `url`. To add one:

```sh
claude mcp add --scope user --transport http signoz <mcp-url>
```

Use `--scope project` to share it with the team. **Finish:** run `/mcp`, select
`signoz`, and authenticate.

## Cursor without the plugin

Use `.cursor/mcp.json` in the project, or `~/.cursor/mcp.json` for every project:

```json
{
  "mcpServers": {
    "signoz": { "url": "<mcp-url>" }
  }
}
```

**Finish:** reload the window, then authenticate `signoz` in Tools & MCP if
prompted.

## Gemini CLI

Run `gemini mcp add -t http signoz <mcp-url>`, or edit `~/.gemini/settings.json`:

```json
{
  "mcpServers": {
    "signoz": { "httpUrl": "<mcp-url>" }
  }
}
```

**Finish:** restart Gemini CLI if needed, then run `/mcp auth signoz`.

## Windsurf (now Devin Desktop)

Devin Desktop reads `~/.config/devin/mcp_config.json`
(`%APPDATA%\devin\mcp_config.json` on Windows), or `.devin/mcp_config.json` in the
project:

```json
{
  "mcpServers": {
    "signoz": { "url": "<mcp-url>" }
  }
}
```

An older Windsurf reads `~/.codeium/windsurf/mcp_config.json` and names the key
`serverUrl` instead of `url`. Edit the file that already exists.

**Finish:** reload the app and sign in when prompted.

## Antigravity CLI

With the plugin, edit `mcp_config.json` in
`~/.gemini/antigravity-cli/plugins/signoz/`, which ships with the `us` endpoint.
Without it, use `~/.gemini/config/mcp_config.json`, or `.agents/mcp_config.json` in
the workspace. The key must be `serverUrl`; `url` and `httpUrl` do not work:

```json
{
  "mcpServers": {
    "signoz": { "serverUrl": "<mcp-url>" }
  }
}
```

**Finish:** type `/mcp`, select `signoz`, and choose **Authenticate**. If sign-in is
stuck, clear the cached dynamic authentication providers and retry.

## OpenCode

Edit `opencode.json` or `opencode.jsonc`:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "signoz": { "type": "remote", "url": "<mcp-url>", "enabled": true }
  }
}
```

**Finish:** run `opencode mcp auth signoz` if sign-in does not start, then check
`opencode mcp list`.

## Zed

SigNoz documents only a local binary for Zed: see
[stdio-and-headers.md](stdio-and-headers.md). For a remote URL, check Zed's own MCP
documentation for the `context_servers` format before you write it. **Finish:**
reload Zed.

## Any other client

Use the client's own remote or HTTP MCP format, with the server name `signoz`, the
transport HTTP (also called remote or streamable HTTP), and `<mcp-url>`. Point the
user to the [SigNoz MCP server docs](https://signoz.io/docs/ai/signoz-mcp-server/)
for their client.
