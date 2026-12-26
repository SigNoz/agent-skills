# Contributing to SigNoz Agent Skills

Thanks for contributing! This guide covers the essentials for adding or updating skills in this repository.

## Getting Started

1. Fork and clone the repository.
2. Create a feature branch from `main`.
3. Make your changes following the conventions below.
4. Run the relevant checks and open a pull request using the [PR template](.github/pull_request_template.md).

## Before you push or post

This repository is public. Keep customer PII, customer and workspace identifiers, credentials,
and sensitive internal service details out of it. These include names, email addresses, tenant
URLs, resource IDs, internal service names, hosts, cluster IDs, deployment details and production
usage figures. Never paste customer messages, real user prompts, session links, production queries,
logs or traces. Report exposures privately and keep the evidence in a restricted issue.

- **Before pushing**, check the branch name and every outgoing commit's message and patch.
  Review code comments, skill examples, eval prompts, fixtures, docs and generated files.
  Replace local paths that reveal usernames with repository-relative paths.
  Deleting sensitive data in a later commit leaves it in history.
- **Before posting**, check PR titles and descriptions, issues, discussions, review comments,
  screenshots, recordings and attachments. Open each linked artifact and inspect the original,
  including unlisted Gists.
- **Use synthetic data** in examples and [evals](evals/README.md#write-an-eval). Replace both
  the host and the resource ID in example URLs. If a screenshot or recording contains sensitive
  data, redact it irreversibly and check the exported copy before uploading.
- **Before merging**, review the final squash message. GitHub uses the PR title and body as
  the default commit message in this repository.

## Adding a New Skill

1. Create a new directory under `plugins/signoz/skills/<skill-name>/`.
2. Add a `SKILL.md` file following the [Agent Skills specification](https://agentskills.io/specification).
3. Use Anthropic's [skill-creator](https://skills.sh/anthropics/skills/skill-creator) to draft, refine, and evaluate the skill.
4. Update the **Available Skills** table in `README.md`.

Install skill-creator with:

```sh
npx skills add https://github.com/anthropics/skills --skill skill-creator
```

### Conventions

- **Skill naming.** Domain action skills use gerund form prefixed with `signoz-`, lowercase with hyphens, e.g. `signoz-creating-alerts`, `signoz-modifying-dashboards`, `signoz-investigating-alerts`. Setup/maintenance skills may use precise object-action names such as `signoz-mcp-setup`; avoid broad command names like `signoz-setup`. Both Anthropic's best-practices doc and the SigNoz Skills/MCP spec recommend gerund form for action skills. The `name` in SKILL.md frontmatter must exactly match the directory name.
- **Descriptions.** Imperative, pushy, and third-person. State both what the skill does and when to trigger it, with explicit user-phrase examples and an "even if they don't say X explicitly" clause. Aim well under the 1024-char limit.
- **Portable frontmatter.** Compatibility-source skills may use documented client extensions such as Claude Code's top-level `argument-hint`. `scripts/package_agent_plugin.py` preserves the value while moving it under `metadata` in the generated portable artifact. All other portable frontmatter must use fields defined by the Agent Skills specification.
- **"Do NOT use" lists.** Only mention sibling skills that are genuinely similar or competing, i.e. ones a user could plausibly invoke instead. Don't enumerate every other skill in the plugin; rotting cross-references erode trust faster than any clarity they add.
- **MCP tool references.** Use the bare tool name (e.g. `` `signoz_get_alert` ``) in skill bodies. Every SigNoz tool is `signoz_`-prefixed, so the names are self-namespacing and resolve unambiguously even when other MCP servers are loaded. Bare names also stay correct regardless of the registration key: the Claude Code plugin keys the server `mcp`, so a `signoz:` qualifier no longer matches the live `mcp__plugin_signoz_mcp__*` namespace.
- **MCP vs skill split.** MCP is the API; skills are the playbook. Tool definitions, input schemas, schema validation, searchable corpora, live tenant data, and release-sensitive reference data belong in MCP tools/resources. Workflows, conventions, decision rules, interpretation hints, pitfalls, and curated examples belong in skills.
- **Schema reference.** The MCP server is the source of truth for tool input schemas, alert/dashboard JSON shape, and validation rules. Read the `signoz://*` resources rather than transcribing schema into a skill; duplicated schema rots out of sync. Keep a schema fact in a skill only when no resource, tool description, or result note states it, and report that gap against the MCP server.
- **Guides as steps.** Name each `signoz://` guide a skill depends on in a numbered workflow step, with its full URI and the condition for reading it. Agents skip a guide that a skill mentions only in passing, lists in a footer, or leaves to a tool description. Some clients cannot read resources, so keep a short fallback in the skill for a fact that only a resource states. A fact that a tool description or input schema states needs no copy.
- **Paging.** Follow the paging fields a tool returns; do not restate how the tool pages. While `pagination.hasMore` is true, continue at `pagination.nextOffset`. A tool that returns a cursor, such as `data.nextCursor`, continues from that cursor. When a tool that takes `offset` returns a `total` and no `pagination` object, raise `offset` by the number of rows the page returned and stop once the offset reaches `total`. Do not raise `offset` by `limit`: a page can hold fewer rows than `limit` while more exist, and the next page would then skip rows.
- **Report order.** A skill that reports findings, a status, or a handoff puts the conclusion and the most useful next action first (BLUF). The supporting detail follows in SBAR order: the situation (what happened or what was asked), the background (history and context the reader needs, such as recent changes or earlier incidents), the assessment (causes, evidence, and what was ruled out), then any further recommendations. State this as an order. A host's system prompt can remove section headers, bold labels, and emoji, so the report must read correctly without them: write a result such as "ruled out" in words. A receipt for a create, update, or delete is exempt; it states what changed.
- **Reference files.** Move material >300 lines into `references/`, `scripts/`, or `assets/`. Any reference file longer than 100 lines must start with a `## Contents` table-of-contents.
- **SKILL.md length.** Aim for 800 to 2,000 words, and stay under 5,000 tokens (about 3,000 words): after a compaction, Claude Code re-attaches only the first 5,000 tokens of a skill, so anything later is lost. Put gates and write rules before optional detail. Use progressive disclosure for a branch that most runs do not take: link to the reference file with a clear "read this when X" pointer.
- **What earns a line.** Before you add a rule, check the server instructions, the description and input schema of the tool the agent calls at that step, the result notes, and the guides the skill already names. If one of them states the rule, name that tool or guide and stop there. Keep a line that orders tool calls, decides whether to proceed, guards a write, interprets a result, or prevents a failure that raises no error, such as a saved alert that never fires.
- **State each rule once**, at the step where it applies. Do not add a "Guardrails", "Quick reference", or "Common mistakes" section that repeats the steps, a "When to use" section that repeats the description, or a worked example that replays them.
- **Gates and handoffs are instructions.** Write "Load the `signoz-generating-queries` skill and follow it to ...", because "build the query with ..." reads as a mention and the skill is not loaded. At a confirmation, write "ask the user to confirm, and end your turn", and make the preview its own step before the write.
- **Time bounds.** `signoz_execute_builder_query` takes absolute Unix ms, and many clients have no clock. Tell the agent to copy `start` and `end` from the `window queried` note of an earlier call that used `timeRange`.
- **Test before and after.** Run a skill's evals with the old and the new text before you cut or add rules. Cutting a gate, a probe, or a handoff has lowered scores even when the rest of the cut was sound. [`evals/README.md`](./evals/README.md) describes the workspace the evals run in and how to write one.
- **Plugin manifests.** Keep shared metadata synchronized across the portable Agent Plugins manifest at `plugins/signoz/plugin.json` and the client-specific manifests at `plugins/signoz/.claude-plugin/plugin.json`, `plugins/signoz/.codex-plugin/plugin.json`, `plugins/signoz/.cursor-plugin/plugin.json`, and `plugins/signoz/.grok-plugin/plugin.json`. Skills are discovered from the fixed `skills/` location; manifests do not need per-skill lists. Portable MCP registration belongs in `plugins/signoz/mcp.json` and must follow the Agent Plugins schema. Do not add `plugins/signoz/.mcp.json`: Claude Code auto-discovers that reserved plugin file alongside the manifest-declared `.signoz_claude_mcp.json`, creating duplicate `signoz` and `mcp` connectors, and Grok also reads `.mcp.json` as a compatibility source. `scripts/check_client_mcp_configs.py` enforces its absence and the Claude/Codex registration paths. The source tree also carries client-native files, so validate or publish only the clean artifact produced by `scripts/package_agent_plugin.py`; it contains `plugin.json`, `mcp.json`, `LICENSE`, `assets/`, and `skills/`. `.github/workflows/publish-agent-plugin.yml` publishes that artifact to the generated `agent-plugin` branch. Do not edit the generated branch directly. **Grok Build** reads `.grok-plugin/plugin.json` in preference to `.claude-plugin/plugin.json`, which is exactly why it exists: Claude's manifest points at `.signoz_claude_mcp.json`, whose `${user_config.SIGNOZ_MCP_URL}` placeholder is Claude-only syntax that Grok cannot expand (it fails the handshake with `RelativeUrlWithoutBase`). The Grok manifest points at `.signoz_grok_mcp.json` instead, which uses `${SIGNOZ_MCP_URL:-https://mcp.us.signoz.cloud/mcp}`; Grok expands `${VAR}` and `${VAR:-default}` in MCP `url`, `command`, `args`, `env`, and `headers` at load time. Keep the Grok server key as `signoz`: Grok's `[mcp_servers]` config **replaces** a plugin-provided server of the same name, so the shared key is what makes `grok mcp add signoz` an override instead of a duplicate. Do not give it a unique key like `signoz-grok`; that would leave two live servers and duplicate every tool. The shared key matters for de-duplication too: Grok scans `~/.claude.json`, `~/.cursor/mcp.json`, and `.mcp.json` as compatibility sources, so a user with SigNoz already configured in Claude Code or Cursor gets a second `signoz` from there, and only a same-named `[mcp_servers.signoz]` entry outranks both it and the plugin. The **Antigravity** plugin is native to the **repo root**: `plugin.json` (marker) + `mcp_config.json` (MCP registration, remote key `serverUrl`) + the root `skills` symlink. This lets `agy plugin install https://github.com/SigNoz/agent-skills` stage the repo root as a native Antigravity plugin. Antigravity's `plugin.json` schema is strict (`name` + `description` only, `additionalProperties: false`), so it cannot double as the portable Agent Plugins manifest, intentionally carries **no `version`**, and is not part of the CalVer bump. Do not point the root `mcp_config.json` at `${...}` interpolation; Antigravity does not resolve it (unlike `gemini-extension.json`, which keeps its `${SIGNOZ_MCP_URL}` prompt for Gemini CLI).

### Writing style

Skill bodies are instructions an agent executes, not prose that persuades a reader. Keep them plain, concrete, and testable. Model-drafted text tends to arrive with a recognizable set of tics; strip them before opening the PR.

- **No em dashes.** Use a colon for a label gloss (`` `spec.variables`: dashboard-level filters ``), a semicolon or period between independent clauses, parentheses for an aside, or a comma for brief apposition. The skill tree is em-dash-free; keep it that way.
- **Banned words.** delve, foster, leverage, utilize, facilitate, empower, streamline, robust, seamless, cutting-edge, paradigm shift, game changer, transformative, elevate, embark, supercharge, harness, ever-evolving, meticulous, intricate, paramount, realm, tapestry, beacon, multifaceted. Say the plain thing instead: "use", "cut", "reliable".
- **Cut empty phrases.** it's worth noting, it's important to note, at the end of the day, when it comes to, at its core, in today's world, the reality is, in order to, going forward. Delete them and state the instruction.
- **No AI-slop rhetoric.** Skip binary contrasts ("it's not X, it's Y"), faux-insight setups ("what most people miss"), colon reveals ("the detail that makes it work: ..."), importance puffery ("plays a vital role"), weasel attribution ("experts agree"), rhetorical questions, and summary-recap endings. Make the claim directly.
- **No punchy fragments or aphorisms.** A rule the agent must follow has to be stated as a rule. "No chips beat wrong chips" became "Offering no follow-ups is better than offering wrong ones"; "They detonate the bill" became "They multiply the metric bill". Sentence fragments and mic-drop kickers read as filler and are easy to misapply.
- **No superficial `-ing` analysis.** Drop trailing "highlighting X", "underscoring Y", "showcasing Z" clauses. State the mechanism or the consequence.
- **Be concrete.** Name the tool, field, threshold, or number. "Verify the key with `signoz_get_field_keys`" beats "ensure attribute correctness".
- **Active voice, direct verbs.** "The server rejects a partial body", not "a partial body is rejected". "decide", not "make a decision".
- **Formatting follows content.** No emoji in headings, no bold sprinkled mid-sentence for emphasis, no bullet list where two sentences read better, no header over a two-sentence section.

Reviewers should treat any of the above in a diff as a change request. `grep -n '—'` over changed files is the fastest single check.

### Further reading

These guides and internal specs shape the conventions above. When in doubt, follow them:

- Anthropic: [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)
- agentskills.io: [Best practices for skill creators](https://agentskills.io/skill-creation/best-practices)
- agentskills.io: [Evaluating skill output quality](https://agentskills.io/skill-creation/evaluating-skills)
- agentskills.io: [Optimizing skill descriptions](https://agentskills.io/skill-creation/optimizing-descriptions)
- Agent Skills [specification](https://agentskills.io/specification)
- Agent Plugins [specification](https://agent-plugins.org/specification)
- SigNoz internal: [Skills & MCP Spec](https://www.notion.so/signoz/Skills-MCP-Spec-352fcc6bcd1980c89215deec882df42e#200b80ec35cb4012a246da1ccdc9d580)

## Plugin Versioning (CalVer)

This repository uses **CalVer** (`YYYY.MM.DD`, with an optional `.N` micro suffix for same-day releases) for plugin versions. The version field lives in four client-specific manifests per plugin:

- `plugins/signoz/.claude-plugin/plugin.json`
- `plugins/signoz/.codex-plugin/plugin.json`
- `plugins/signoz/.cursor-plugin/plugin.json`
- `plugins/signoz/.grok-plugin/plugin.json`

The portable Agent Plugins manifest at `plugins/signoz/plugin.json` uses a
SemVer-compatible encoding of the same release
(`YYYY.M.<DD*100+micro>`), matching the Devin CLI encoding. The micro suffix is
limited to `0` through `99`; for example, `2026.08.06.1` becomes `2026.8.601`.

Claude Code, Codex, Cursor, Grok Build, and Gemini use the CalVer form; Agent
Plugins and Devin use the strict-SemVer form. If the version is not bumped,
downstream users may not pick up the changes.

### Auto-bump workflow

A GitHub Actions workflow (`.github/workflows/auto-version-bump.yml`) opens or updates a version-bump pull request after plugin changes land on `main`. It aggregates every plugin changed since the last successful bump and sets the version to today's date (or appends a micro suffix for multiple bumps in the same day). The root `gemini-extension.json` and `.devin-plugin/plugin.json` manifests mirror the `signoz` plugin and are bumped in lockstep with it. Root-only changes to the Gemini, Devin, versionless Antigravity ports, portable packaging script, or `LICENSE` also trigger a `signoz` version bump.

Repository maintainers must enable **Settings → Actions → General → Allow GitHub Actions to create and approve pull requests** so the workflow's `GITHUB_TOKEN` can open the follow-up PR.

**You do not need to manually bump versions**: after your PR is merged to `main`, the workflow opens or refreshes a follow-up version-bump PR.

## Commits and pull requests

- Use Conventional Commits for commit subjects and PR titles, such as
  `fix(alerts): preserve the selected time range`. Mark breaking changes with `!` after the
  type or scope. Omit the commit body when the subject suffices. Otherwise explain the decision briefly.
- Keep one concern per PR. Remove unused headings and placeholder comments from the template.
  Explain the problem, what changed and how you verified it in a few bullets. Skip boilerplate,
  a recap of the diff and conversations with an agent. Update the description as the change evolves.
- Link public follow-ups to their issues. Use `Closes owner/repo#123` only in the PR body for
  issues the change resolves. Keep private ticket links and details out of public text.
  Include breaking changes and migration steps under Additional Information.
- Make review fixes in new commits. Merge `main` into a published branch to update it.
  Reserve rebases for stacked PRs. Fix generated files at their source.
- For agent-assisted changes, end the PR body with the model and the coding tool used.

## Pull Request Checklist

- [ ] Checked outgoing commits, public text, media and links for [sensitive data](#before-you-push-or-post)
- [ ] Included validation commands and results in the PR description, with before-and-after eval results for skill rule changes
- [ ] Skill follows the [Agent Skills specification](https://agentskills.io/specification)
- [ ] `name` in SKILL.md frontmatter matches the directory name
- [ ] `README.md` updated if a new skill was added
- [ ] Writing style respected: no em dashes, banned words, or AI-slop patterns (see **Writing style**)
- [ ] Clean Agent Plugins artifact builds and passes the portable schema/skill checks
- [ ] **Plugin versions left unchanged** for the follow-up auto-bump PR
- [ ] Changes tested locally with the relevant tool (Claude Code, Codex, Cursor, or Grok Build)

## License

By contributing, you agree that your contributions will be licensed under the [MIT License](./LICENSE).
