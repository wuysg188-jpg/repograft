<div align="center">

# RepoGraft

### Take the best. Graft the rest.

**Dissect 2–6 competing GitHub repositories and synthesize one best-of-all-worlds fusion blueprint — with zero API keys, zero local clones, and a click-to-copy SPEC.md.**

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](#quick-start)
[![License: MIT](https://img.shields.io/badge/license-MIT-3DA639?logo=opensourceinitiative&logoColor=white)](#license)
[![API key: none required](https://img.shields.io/badge/API%20key-none%20required-7C3AED)](#core-features)
[![BYOA ready](https://img.shields.io/badge/BYOA-bring%20your%20own%20agent-0EA5E9)](#core-features)
[![Agent Skill](https://img.shields.io/badge/agent%20skill-agentskills.io-4F46E5)](#agent-skill-integration)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-0891B2)](#quick-start)
[![Version](https://img.shields.io/badge/version-v0.1.4-111827)](#roadmap)

[![▶ Live Demo — GitHub Pages](https://img.shields.io/badge/%E2%96%B6%20LIVE%20DEMO-GitHub%20Pages-22C55E?style=for-the-badge)](https://wuysg188-jpg.github.io/repograft/)

[English](README.md) | [简体中文](README_ZH.md)

For runs with 4 or more repositories, we recommend a free `GITHUB_TOKEN` because anonymous GitHub API access is limited to 60 requests per hour.

</div>

```bash
# Install once as an Agent Skill (Antigravity / Claude Code / Codex / Cursor / WorkBuddy / OpenCode / 20+ agents)
npx skills add wuysg188-jpg/repograft -g -y
```

> **Then just chat in your AI workbench:** `"Use RepoGraft to dissect browser-use/browser-use, firecrawl/firecrawl, and unclecode/crawl4ai and graft the best parts."` — zero manual CLI steps, zero API keys, and `report.html` opens automatically.

---

## Why RepoGraft?

Star counts tell you what is popular. They do not tell you what to copy, what to avoid, or what is legally safe to merge.

RepoGraft reads 2–6 competing repositories against one concrete goal and returns a defensible fusion plan: what to take from each, what to leave behind, and why.

Tools like repomix pack one repository for an AI, and DeepWiki helps you read one repository. RepoGraft puts 2–6 competing repositories side by side for lightweight pre-selection de-risking — archived status, license conflicts, and real issue pitfalls — and produces a shareable offline comparison report. It is a sampling-based shortlist aid, not a full source audit.

| | Star-count comparison | Single-repo AI chats | **RepoGraft** |
|---|---|---|---|
| **Input** | 2–6 repos, read side-by-side by hand | One repo per chat | 2–6 competing repos + one goal |
| **Output** | Opinion thread or star spreadsheet | A chat reply that disappears | `report.html` + `BLUEPRINT.md` + `fusion.json`, reproducible |
| **Evidence** | Star counts and vibes | Repo-local, per session | Strengths with linked `evidence_files`; pitfalls tagged `issue` / `code` / `architecture` |
| **Licenses** | "Looks like MIT?" | Usually ignored | Deterministic SPDX pair-by-pair traffic light + GPL clean-room rewrite |
| **Archived repos** | Easy to miss | Easy to miss | Hard-blocked from becoming the base repo |
| **API keys** | — | Often required | Zero keys in BYOA mode; optional headless providers |
| **Your agent** | You glue copy-paste | Usually tied to one chat tool | Bring your own: Antigravity, Claude Code, Cursor, WorkBuddy, Codex, 豆包工作端 |
| **Offline** | — | No | Offline demo + single-file report; re-render from `fusion.json` |

---

## Core Features

### 1. Zero-API-Key BYOA Mode

No OpenAI key, no gateway, no vendor lock-in. **BYOA — Bring Your Own Agent** — uses the coding agent you already pay for.

- `repograft collect` gathers evidence through the GitHub REST API (`2026-03-10`), runs the SPDX license audit, and writes `AGENT_BRIEF.md`.
- Your AI workbench turns that brief into `agent_draft.json`.
- `repograft assemble` validates the draft, enforces guardrails, and seals the blueprint.

### 2. Real Issue Pitfalls

Every repository profile includes pitfalls grounded in evidence, not generic advice — tagged by source (`issue`, `code`, `architecture`) and colored by severity. You choose which pitfalls flow into the final `SPEC.md` in the report, each paired with a mitigation.

### 3. Archived Repo Auto-Block

If a candidate repository is archived, RepoGraft marks it with a prominent red `ARCHIVED` badge in the report and blocks it from being sealed as your base repository during `assemble`. Stale projects never silently anchor your fusion.

### 4. Deterministic SPDX License Traffic Light

License review is rule-based, not vibes. Every repository pair receives a Green / Yellow / Red verdict with an explicit rule — `direct_compatible`, `attribution_required`, `clean_room_only`, or `unknown` — plus concrete advice and a recommended target license. When a GPL boundary requires it, `assemble` rewrites the plan in clean-room mode.

### 5. Interactive Single-File HTML Graft Builder

Open `report.html` anywhere: no build step, no server, no network required.

- Dimension Comparison Matrix with winner badges and per-repo notes.
- Repo Dissection Explorer with strengths, linked evidence files, and real pitfalls.
- License Compatibility Traffic Light with pair-by-pair rules.
- **Graft Builder** with live `SPEC.md` recomposition on every toggle, one-click **Copy SPEC.md** (Claude Code / OpenCode / Cursor / Codex / Antigravity), and **Download BLUEPRINT.md**.
- Target Architecture rendered with Mermaid v12 when the optional CDN is reachable, with a clean raw-source fallback when offline.
- Dark theme by default with one-click Light mode, plus built-in **中文 / EN** UI switching (auto-detecting report language); responsive on desktop and mobile.

---

## Quick Start

**Requirements:** Python 3.11+ on Windows, macOS, or Linux (plus `uv` or an AI coding agent that supports Agent Skills). No local `git clone` is needed — repositories are read through the GitHub REST API (`2026-03-10`).

Pick one of the three paths below.

### Tab 1 · AI Workbench Skill (Recommended — Just Chat, Zero CLI Steps)

Install once as a skill, then drive RepoGraft directly in plain language:

```bash
# Works across 20+ agents (Antigravity, Cursor, WorkBuddy, OpenCode, Claude Code, Codex, ...)
npx skills add wuysg188-jpg/repograft -g -y
```

Or install as a native plugin:

- **Claude Code:** run `/plugin marketplace add wuysg188-jpg/repograft`, then `/plugin install repograft@repograft`
- **Codex CLI / Desktop:**
  ```bash
  codex plugin marketplace add wuysg188-jpg/repograft
  codex plugin add repograft@repograft
  ```

Then just ask in chat:
> `"Use RepoGraft to dissect browser-use/browser-use, firecrawl/firecrawl, and unclecode/crawl4ai and graft the best parts."`

Your agent runs `skills/repograft/scripts/repograft_run.py` behind the scenes (auto-resolving `repograft` or `uvx --from git+https://github.com/wuysg188-jpg/repograft.git`), analyzes the collected evidence, writes `agent_draft.json`, enforces guardrails, and opens `report.html` automatically.

### Tab 2 · Offline Demo (CLI, 0 API keys)

```bash
# Run immediately with uvx (no global install needed)
uvx --from git+https://github.com/wuysg188-jpg/repograft.git repograft demo --open

# Or install the CLI globally
uv tool install git+https://github.com/wuysg188-jpg/repograft.git
repograft demo --open
```

Opens the bundled sample workbench instantly — explore every panel and the live SPEC generator before touching GitHub.

### Tab 3 · Manual BYOA & Headless API / Local Ollama Flow (optional)

```bash
# Manual zero-key BYOA flow
repograft collect owner/repoA owner/repoB --goal "Keep the best of each codebase in one unified product." --out ./work
# Ask your AI workbench to follow ./work/AGENT_BRIEF.md and save ./work/agent_draft.json
repograft assemble ./work/collected.json ./work/agent_draft.json --out ./out --open

# List every built-in provider preset (2026-12)
repograft providers

# Headless analysis — cloud API or local Ollama, powered by plain httpx with zero vendor SDKs
repograft analyze owner/repoA owner/repoB --goal "Keep the best of each codebase" --provider ollama --out ./out --open   # deepseek | openai | gemini | anthropic | qwen | doubao | glm | kimi | ollama

# Re-render an existing blueprint offline
repograft render fusion.json --open
```

`--provider ollama` keeps inference entirely on your machine. `repograft render fusion.json --open` rebuilds `report.html` offline from a saved fusion — no network, no keys.

---

## Agent Skill Integration

RepoGraft ships its own standard agent skill at [`skills/repograft/SKILL.md`](skills/repograft/SKILL.md), written against the **`agentskills.io`** open standard (2026).

- Works with any skill-compatible coding agent — Antigravity, Claude Code, Cursor, WorkBuddy, Codex, 豆包工作端, and more.
- Encodes the exact BYOA loop: collect evidence → generate a schema-correct `agent_draft.json` → assemble with guardrails.
- No extra API keys: your agent supplies the reasoning, while RepoGraft stays deterministic where it matters — SPDX auditing, archived-base blocking, and report assembly.

```text
skills/
└── repograft/
    └── SKILL.md    # agentskills.io-compliant
```

---

## Architecture

```mermaid
flowchart LR
    INPUT["2-6 competing GitHub repos"] --> COLLECT["repograft collect --goal ... --out ./work"]
    COLLECT --> F1["collected.json"]
    COLLECT --> F2["license_audit.json"]
    COLLECT --> F3["AGENT_BRIEF.md"]
    F1 --> AGENT["AI workbench: Antigravity / Claude Code / Cursor / WorkBuddy / Codex / 豆包工作端"]
    F3 --> AGENT
    AGENT --> DRAFT["agent_draft.json"]
    F1 --> ASSEMBLE["repograft assemble"]
    F2 --> ASSEMBLE
    DRAFT --> ASSEMBLE
    ASSEMBLE --> GUARD["Guardrails: archived-base block + GPL clean-room rewrite"]
    GUARD --> REPORT["report.html"]
    GUARD --> BLUEPRINT["BLUEPRINT.md"]
    GUARD --> FUSION["fusion.json"]
    FUSION --> RENDER["repograft render fusion.json --open"]
    PROVIDERS["Optional headless providers"] -.->|"repograft analyze ... --provider NAME"| DRAFT
    GITHUB["GitHub REST API 2026-03-10, no git clone"] -.-> INPUT
```

The deterministic path (`collect` → `assemble`) never needs a model. The optional headless path simply replaces your agent step. The report bundle is then fully offline.

---

## Live Showcase

| # | Showcase | Track | Repos | Demo |
|---|---|---|---|---|
| 01 | **Repo Intelligence, Fused** (self-bootstrap) | Repository analysis | `yamadashy/repomix` · `AsyncFuncAI/deepwiki-open` · `QuantaAlpha/RepoMaster` · `arun-gupta/repo-pulse` | [Open ↗](https://wuysg188-jpg.github.io/repograft/demos/01-repo-intelligence/) |
| 02 | **Coding Agents Head-to-Head** | Open-source coding agents | `anomalyco/opencode` · `OpenHands/OpenHands` · `cline/cline` · `Aider-AI/aider` | [Open ↗](https://wuysg188-jpg.github.io/repograft/demos/02-coding-agents/) |
| 03 | **Agent Orchestration Core** | Agent orchestration | `langchain-ai/langgraph` · `crewaiInc/crewai` · `pydantic/pydantic-ai` | Planned — vote via Issues |
| 04 | **Agentic Web Stack** | Browser & scraping | `browser-use/browser-use` · `firecrawl/firecrawl` · `unclecode/crawl4ai` | Planned — vote via Issues |
| 05 | **Agent Memory Layer** | Agent memory | `mem0ai/mem0` · `letta-ai/letta` | Planned — vote via Issues |

> Showcases 01 and 02 are live on GitHub Pages today; 03–05 are planned and will be published one by one — open a demo-request issue to vote for the next track. Every showcase's copy-paste `collect` commands and bilingual goals live in [`docs/DEMO_SHOWCASE_PLAN.md`](docs/DEMO_SHOWCASE_PLAN.md).

---

## Roadmap

### v0.1 — shipped

- Zero-API-key BYOA workflow: `collect` → your agent → `assemble`.
- Offline demo: `repograft demo --open`.
- Deterministic SPDX license traffic light with pair-by-pair rules and `recommended_target_license`.
- Archived-repository warning badges and archived-base blocking at assemble time.
- GPL clean-room mode rewrite during `assemble`.
- Headless providers (`deepseek`, `openai`, `gemini`, `anthropic`, `qwen`, `doubao`, `glm`, `kimi`, `ollama`) with plain `httpx` and zero vendor SDKs; `repograft providers` lists 2026-12 presets.
- Offline re-render: `repograft render fusion.json --open`.
- Single-file interactive `report.html` with Live Graft Builder and `SPEC.md` export.
- Standard agent skill at `skills/repograft/SKILL.md` (`agentskills.io`, 2026).
- Native support for Windows, macOS, and Linux.

### v0.1.1 — launch-readiness fixes

- Showcase table only links to published demos (01 live; 02–05 planned, vote via Issues).
- Repository-count wording unified at 2–6 everywhere, matching the engine.
- Install instructions only use paths that work today (`uvx --from git+...`, `npx skills add`); PyPI is not published yet.
- Added [CHANGELOG.md](CHANGELOG.md).

### v0.2 — planned & exploring

> Tentative directions only. Nothing below is released yet, and no new CLI surface is promised until it ships.

- Incremental, cache-backed evidence collection for repeated runs against the same repositories.
- GitHub Action for scheduled repo-watch runs and PR-ready blueprint summaries.
- Private repository and GitHub Enterprise authentication support.
- Pluggable provider registry beyond the built-in 2026-12 presets.
- Additional diagram exports (SVG / PNG / PDF) alongside the interactive HTML report.
- Team review workflows: comments and version diffs on blueprint revisions.

---

## Contributing

Contributions are welcome — bug reports, provider presets, showcase ideas, and documentation fixes alike.

```bash
# Local development setup (Python 3.11+)
uv sync --dev
```

- Open an issue to discuss larger changes before sending a PR.
- Keep pull requests focused; include tests or a reproducible fixture when behavior changes.
- For new showcases, stick to the verified active repository pool in [`docs/DEMO_SHOWCASE_PLAN.md`](docs/DEMO_SHOWCASE_PLAN.md).

## License

RepoGraft is released under the [MIT License](LICENSE).

<p align="center"><sub>Take the best. Graft the rest.</sub></p>
