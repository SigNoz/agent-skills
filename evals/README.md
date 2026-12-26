# Skill evals

Each skill keeps its evals in `plugins/signoz/skills/<skill>/evals/evals.json`, in the format of
Anthropic's skill-creator. An eval that lists `files` brings its own data. The others run against the
demo shop that the scripts in [`workspace/`](./workspace) create, and they name its services,
metrics, alerts, dashboards, and views.

## Create the workspace

You need Docker, Python 3.9 or later, and a [signoz-mcp-server](https://github.com/SigNoz/signoz-mcp-server) binary.

1. Start an empty local SigNoz, v0.157 or later. The simplest way is `make setup-e2e-env` in a
   checkout of signoz-mcp-server: it needs `foundryctl`, creates the admin user that the scripts log in
   with, and allows the placeholder host `example.invalid` in notification channels.
2. Fill it, and leave the script running:

   ```sh
   EVAL_MCP_SERVER=/path/to/signoz-mcp-server python3 evals/workspace/setup.py
   ```

3. Wait about 20 minutes. The script first runs a payment incident of 8 minutes and CPU flapping of 12
   minutes, so that the alert rules have a history. It prints when the evals can start.
4. Give the agent under test the MCP server, started with `SIGNOZ_URL` and `SIGNOZ_API_KEY` set to `url`
   and `api_key` from `evals/workspace/state.json`. That URL is SigNoz itself, not an MCP endpoint. Run
   the evals within 6 hours. Several of them ask about the incident "a few hours ago".

Run the script on an empty SigNoz each time: a second run adds a second set of alerts and dashboards.
The scripts write fake data, so they refuse a URL that is not local. `common.py` lists the environment
variables for other ports, credentials, and container names.

## Run and grade

- Give each run a fresh copy of the workspace, or restore it to the seeded state in between. Many evals
  create, edit, or delete something, and the next run must not see it. A copy of the SigNoz metastore
  taken after step 3 restores dashboards, views, channels, and rules. Alert history is in ClickHouse, so
  build a new workspace before you grade the history of a rule that a run changed.
- `follow_up` is the one scripted reply. Send it only if the agent wrote nothing and ended its turn.
- Run the old and the new text of a skill on the same evals, and grade both without knowing which is
  which. One run per eval is noisy: repeat an eval before you act on one failure.

## Write an eval

- Use synthetic prompts, fixtures and resource IDs from the demo shop or your own test data.
  Keep `evals/workspace/state.json` private. It contains the workspace API key.
  Follow [Before you push or post](../CONTRIBUTING.md#before-you-push-or-post) when sharing results.
- Write the prompt as a user would type it, without dates, "today", or the names of tools and skills,
  unless a user would quote them, such as from an error message.
- Expect outcomes: the saved object, the number, the explanation, the question asked, or the write that
  did not happen. Require a tool, an argument, or an order only when skipping it leaves the result
  wrong, unsafe, or unverified.
- Prefer requests where a careless agent gets a plausible wrong result without an error.
- Keep the id of an eval you rewrite, and never reuse the id of one you remove.
- When an eval needs data that the workspace lacks, add it to `workspace/` or supply a file.
