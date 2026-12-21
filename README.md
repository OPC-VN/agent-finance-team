---
opcos_id: agent-finance-team
area: plugins
kind: entry
index: "40"
links: [README.vi.md, GUIDE.md]
cloud: git
title: Agent Finance Team
---

# Agent Finance Team

![Budget variance bars beside an offline closing-price chart](docs/media/hero.svg)

**Version 0.3.0** · [Tiếng Việt](README.vi.md)

## Features

Compare actuals against budget for the same period, currency, and unit. Use synthetic snapshots to demonstrate rule-based fund research and calculate price change and drawdown from observed closes.

## Install

Use Python 3.11 or newer and run the commands from a local checkout. Use Windows for the investment command-line tools, which require a local workspace. The guide covers both installation modes. [Installation guide](GUIDE.md)

### Standalone

Open the checkout at its root and run the commands from source. To load the skills in Claude Code, run `claude --plugin-dir .`. The Codex plugin manifest is at `.codex-plugin/plugin.json`.

### With OpcOS

Use the checkout at `plugins/agent-finance-team` and the workspace registered for finance. Set `WS_AGENT_FINANCE_TEAM` to an absolute local station path while your OpcOS workspace map is being updated.

## Usage

Start with the synthetic examples. Choose a fresh output location in the finance workspace and review the reported sources, units, timestamps, and limitations. Keep real files in the workspace. Every output is a `needs_review` draft for a human reviewer.

## Skills and commands

Use [finance-variance](skills/finance-variance/SKILL.md) for budget variance memos and [investment-research](skills/investment-research/SKILL.md) for fund and closing-price research. The commands share a package, and the legacy forms map as follows.

| Old command | New command |
| --- | --- |
| `python -m finance_legal` | `python -m finance_team` |
| `python -m fund_research` | `python -m finance_team.fund_research` |
| `python -m offline_price_metrics` | `python -m finance_team.offline_price_metrics` |

## Demo

Run all three commands with supplied fixtures. The example records a budget variance for a fictional company, a synthetic fund rule flag, and a price change and drawdown from four closes. [Sample output](docs/media/sample-output.md)

## Engines and models

The command-line tools use the Python standard library. The plugin ships no separate engine or model. Fund flags come from deterministic rules, and the demo forecast is unavailable.

## OpcOS

Agent Finance Team works standalone and as part of OpcOS. A standalone checkout can initialize a local finance workspace, while an updated OpcOS map resolves the configured finance room. [Workspace setup](GUIDE.md#folders-created-on-install)

## Author

Nguyễn Quang Đức and the OPC Vietnam community are credited for this project. The author website and the GitHub organization provide ways to find the project and follow its development. [Author website](https://opc-os.one) · [GitHub organization](https://github.com/OPC-VN)

## License

The MIT license permits use, copying, modification, and redistribution of the software. Keep the copyright and permission notices with copies or substantial portions of the software. [Full license](LICENSE)
