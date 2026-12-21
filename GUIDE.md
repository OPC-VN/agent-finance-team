---
opcos_id: agent-finance-team
area: plugins
kind: guide
index: "40"
links: [GUIDE.vi.md, docs/index.md, workspace.station.json]
cloud: git
title: Agent Finance Team guide
status: active
---

# Agent Finance Team guide

[Tiếng Việt](GUIDE.vi.md)

## Install standalone

Use Python 3.11 or newer. Use Windows to run the fund and offline price commands. From an existing local Git checkout, open the repository root. Otherwise, get a checkout with:

```powershell
git clone https://github.com/OPC-VN/agent-finance-team.git
cd agent-finance-team
```

Run the commands from source without extra Python dependencies. To install the Python package into your active environment, run `python -m pip install .`. To load the skills in a Claude Code session, run `claude --plugin-dir .`. The Codex plugin manifest is `.codex-plugin/plugin.json`. You can also follow the skill instructions directly from the checkout.

## Install with OpcOS

Use the checkout under `plugins/agent-finance-team` in your OpcOS installation. Load that checkout in your host and run the commands from its root. If `python scripts/station_resolve.py root` does not find the finance room, set `WS_AGENT_FINANCE_TEAM` to the absolute path of your local finance workspace. Check the resolved path:

```powershell
python scripts/station_resolve.py root
python scripts/station_resolve.py slot financial_reports
```

The second command requires the report folder to exist. When an override points to a new local workspace, initialize it with `python scripts/station_resolve.py init`.

## Folders created on install

Loading the plugin or installing the package leaves data folders to workspace setup. Choose an existing local Windows workspace for investment output. A standalone Git checkout can use its Git-ignored `workspaces/` directory. Store real input, output, and model caches in the finance workspace outside the source checkout.

| Item | Standalone | With OpcOS |
| --- | --- | --- |
| Workspace location | Defaults to `<repo>/workspaces/` in a Git checkout. Set `WS_AGENT_FINANCE_TEAM` for a workspace outside the checkout or for a copy without Git metadata. | The shared resolver maps `finance_workspace` to the registered finance room. Set `WS_AGENT_FINANCE_TEAM` if the room is not found or to select a specific local workspace. |
| Who creates folders | Run `python scripts/station_resolve.py init` to create the local workspace, its folders, and `station.json`. | OpcOS provisions the mapped room. If you use a local override, run the same initializer for it. A declared slot can be created explicitly with `slot <key> --ensure`. |
| Environment variables | `WS_AGENT_FINANCE_TEAM` selects the workspace. Older compatible variables are still accepted and each selects a workspace root. | The same variables take precedence over the shared resolver. `OPCOS_ROOT` locates that resolver. If it is unset, the resolver is sought under the parent of `OPCOS_WORKSPACES`. |
| Resolution order | Explicit `--station` → `WS_AGENT_FINANCE_TEAM` → requested `--entity` from `studio.local.json` → the older compatible variables → local `studio.local.json` setting `station` → shared resolver if configured → Git checkout's `workspaces/` if there is no shared resolver. | The same order applies. A configured shared resolver is called before the checkout fallback. An error from the resolver is reported to the caller. |
| Moving to OpcOS | Record the old workspace path and keep a copy. When the finance room is mapped, clear or update overrides that still point to the old path, including older variables and any local `station` setting. | Resolve the new path, provision missing folders, and copy records into matching slots after checking for conflicts. Run `root` and `slot` to validate the destination and keep the old copy until you finish checking it. Resolving a path leaves existing files where they are. |

`--entity <name>` selects a workspace by name. `studio.local.json` is an optional file at the checkout root, kept out of Git, whose `entities` map holds those names with an absolute workspace path each, and whose `station` key sets a default workspace.

The local folder list is in [workspace.station.json](workspace.station.json) under `standalone_scaffold`. It includes the financial model, planning, reports and risk folders, funding folders for cap tables, investor pitch data and loans, offline price metrics, meeting notes, and station metadata.

## Run the synthetic examples

Run these commands from the checkout root in PowerShell. The initializer creates a fresh local demo folder in the Git-ignored workspace. The analysis commands take explicit paths and use the supplied fixtures.

```powershell
$demo = Join-Path $PWD ('workspaces/demo-' + [guid]::NewGuid().ToString('N'))
python scripts/station_resolve.py init --station $demo
python -m finance_team tests/fixtures/valid.json (Join-Path $demo 'variance.md')
python -m finance_team.fund_research --input tests/fixtures/snapshot.json --workspace $demo --run-name fund-demo
python -m finance_team.offline_price_metrics --input tests/fixtures/synthetic-price-metrics.json --workspace $demo --run-name price-demo
```

Open `variance.md`, `fund-demo/report.json`, and `price-demo/price-metrics.json` in the demo folder. The two investment commands each write a manifest next to the report. Use a new file or run name whenever you rerun an example. [Selected demo output](docs/media/sample-output.md)

## Review the drafts

Keep the draft status `needs_review` and record who should verify the data. For a budget variance, check that period, currency, and unit match. For investment research, retain the source, observation times, times at which the data became available, and limitations. Escalate missing evidence as a question. The drafts provide no buy or sell recommendations and the tools place no trade orders.
