---
name: repograft
description: Dissect 2 to 6 competing GitHub repositories, audit SPDX license compatibility, detect archived repos and real Issue pitfalls, and synthesize an interactive "best-of-all-worlds" Fusion Blueprint (report.html + BLUEPRINT.md + fusion.json). Use when the user asks to compare multiple open-source repos, extract strengths from several GitHub projects, or combine features across repos (e.g. "取长补短", "对比这几个开源项目", "拆解这几个 GitHub 仓库做融合方案", "compare & synthesize github repos").
license: MIT
compatibility: Requires Python 3.11+ and repograft CLI (install via uvx repograft or pip install repograft). Works with zero LLM API keys inside AI coding workbenches.
metadata:
  author: RepoGraft Contributors
  version: "0.1.0"
  spec: agentskills.io/2026
---

# RepoGraft — Multi-Repo Dissection & Fusion Blueprint

Use **RepoGraft** to turn 2–6 competing GitHub repositories plus a user goal into a traceable, license-checked, interactive Fusion Blueprint.

## When NOT to Use

- Debugging or refactoring a single local repository.
- Pure metadata lookups (e.g. checking a single repo's star count).
- Comparing non-GitHub / closed-source products without repositories.

## Preflight

Check if the CLI is available:

```bash
repograft --help
```

If missing, guide the user to install it (or run via `uvx`):

```bash
uv tool install repograft
# or
pip install repograft
```

Optional: setting `GITHUB_TOKEN` avoids GitHub REST API unauthenticated rate limits.

## Mode 1 (Default — Zero API Key Agent Workbench Flow)

Use the current coding agent's own model as the reasoning brain. **No separate LLM API key is required.**

### Step 1: Collect Real Evidence (Deterministic, Free)

```bash
repograft collect <owner/repoA> <owner/repoB> [repoC...] \
  --goal "<user goal>" \
  --target-license MIT \
  --lang zh \
  --out ./repograft-work
```

Outputs in `./repograft-work`:
- `collected.json` — metadata (incl. `archived`), directory tree, scored source excerpts, Top 15 Issues (PRs excluded).
- `license_audit.json` — deterministic SPDX pairwise & target compatibility audit.
- `AGENT_BRIEF.md` — structured reasoning brief and locked JSON schema.

### Step 2: Analyze & Write `agent_draft.json`

Read `./repograft-work/AGENT_BRIEF.md` completely, then write `./repograft-work/agent_draft.json` strictly obeying the locked schema in the brief:
- Bind every `evidence_files` and `reference_files` entry to real paths present in `collected.json`.
- Cite real Issue numbers/reactions from `collected.json` for `source="issue"` pitfalls.
- If any repo has `archived: true`, flag a `severity="high"` pitfall and NEVER select it as `recommended_base_repo` (use `greenfield` if all repos are archived).
- For repos flagged `red` / `clean_room_only` in `license_audit.json`, set `graft_mode` to `"design_inspiration"` with a clear clean-room note.
- Include at least 2 concrete `tradeoffs` to prevent feature-bloat mashups.
- Use only `flowchart LR` or `flowchart TD` for `target_architecture_mermaid`, quoting labels with special characters.

### Step 3: Assemble & Run Deterministic Guardrails

```bash
repograft assemble ./repograft-work/collected.json ./repograft-work/agent_draft.json \
  --out ./repograft-out --open
```

Produces:
- `report.html` — self-contained interactive workbench (Graft Builder + live `SPEC.md` generator).
- `BLUEPRINT.md` — portable Markdown blueprint.
- `fusion.json` — structured report payload.

## Mode 2 (Optional — Headless API / CI Flow)

When running outside an interactive agent workbench (with an API key or local Ollama configured):

```bash
repograft providers
repograft analyze <owner/repoA> <owner/repoB> --goal "<user goal>" --provider deepseek --out ./repograft-out --open
```

## Mandatory Review Gate Before Coding

After generating `BLUEPRINT.md` and `report.html`, **do NOT start writing implementation code immediately**. First present to the user:
1. **Archived repository warnings** (`archived: true`).
2. **License red/yellow alerts** (especially any `clean_room_only` boundary).
3. **Recommended base repo & rationale** plus key **tradeoffs**.
4. Ask the user to confirm which `graft_plan` modules to keep (they can toggle selections directly inside `report.html` and paste back the customized `SPEC.md`).
