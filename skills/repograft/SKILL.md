---
name: repograft
description: >-
  Dissect 2 to 6 competing GitHub repositories, audit SPDX license compatibility,
  detect archived repos and real Issue pitfalls, and open an interactive
  "best-of-all-worlds" Fusion Blueprint workbench (report.html + BLUEPRINT.md + fusion.json)
  directly from chat with zero API keys. Use whenever the user says "repograft",
  "用 repograft", "取长补短", "对比拆解这几个开源项目", "拆解融合",
  "把这几个仓库合成方案", or "compare & graft github repos".
argument-hint: "[owner/repoA owner/repoB ... | goal]"
license: MIT
compatibility: >-
  Requires Python 3.11+ (uses installed repograft CLI, local .venv, uvx, or python -m repograft).
  Works with zero LLM API keys inside any AI coding workbench.
metadata:
  author: wuysg188-jpg
  version: "0.1.3"
  spec: agentskills.io/2026
---

# RepoGraft — Autonomous Multi-Repo Dissection & Fusion Workbench

Use **RepoGraft** to turn 2–6 competing GitHub repositories plus a user goal into a traceable, license-checked, interactive Fusion Blueprint — **entirely inside this chat with zero API keys and zero manual terminal steps for the user**.

## Golden Rule: Zero User Terminal Ping-Pong

- **NEVER** ask the user to manually run `repograft collect`, copy/drag `AGENT_BRIEF.md`, or run `repograft assemble`.
- **YOU** execute the full 3-step loop autonomously using the bundled stdlib runner:
  `python "<skill_dir>/scripts/repograft_run.py" ...`
  (where `<skill_dir>` is the folder containing this `SKILL.md`; if `repograft` is already on `PATH`, the runner uses it directly — otherwise it falls back to local `.venv`, `uvx --from git+https://github.com/wuysg188-jpg/repograft.git`, or `python -m repograft`).
- Use the user's language (`--lang zh` for Chinese requests, `--lang en` for English requests).
- On Windows PowerShell 5.1, never chain commands with `&&`; use `;` and check `$LASTEXITCODE`.

## When NOT to Use

- Debugging, editing, or refactoring a single local repository.
- Pure one-field metadata lookups (e.g., checking one repo's star count).
- Comparing closed-source / non-GitHub products without public repositories.

## Entry Modes

- **Mode A (User names 2–6 GitHub repos or URLs):** jump straight to Step 1 below.
- **Mode B (User describes a goal without naming repos):** search GitHub for 3–5 **active, non-archived** candidate repos matching the goal, briefly state which candidates you selected, then proceed straight into Step 1.

## Autonomous 3-Step Loop

### Step 1: Collect Real Evidence (Zero API Key, Zero `git clone`)

Run:

```bash
python "<skill_dir>/scripts/repograft_run.py" collect <owner/repoA> <owner/repoB> [repoC...] \
  --goal "<user goal>" \
  --target-license MIT \
  --lang <zh|en> \
  --out ./repograft-work
```

Outputs in `./repograft-work`:
- `collected.json` — metadata (including `archived`), directory tree, scored source excerpts, Top 15 real Issues (PRs excluded).
- `license_audit.json` — deterministic SPDX pairwise & target compatibility audit.
- `AGENT_BRIEF.md` — structured reasoning brief and locked JSON schema.

*(Optional: if `GITHUB_TOKEN` is already set in the environment, the collector uses it automatically to raise rate limits. For four or more repositories, a free `GITHUB_TOKEN` is recommended because anonymous GitHub API access is limited to 60 requests per hour.)*

### Step 2: Analyze & Write `./repograft-work/agent_draft.json`

Read `./repograft-work/AGENT_BRIEF.md` and `./repograft-work/license_audit.json` completely, then write `./repograft-work/agent_draft.json` directly on disk obeying the locked schema in the brief:
- Ground every `evidence_files` and `reference_files` entry strictly in real paths from `collected.json`.
- Cite real Issue numbers, comment counts, and reactions from `collected.json` for `source="issue"` pitfalls (never invent Issue numbers or file paths).
- If any repo has `archived: true`, record a `severity="high"` pitfall and **never** select it as `recommended_base_repo` (use `"greenfield"` if all repos are archived).
- For repos flagged `red` / `clean_room_only` or missing standard SPDX license (`UNKNOWN` / `yellow`) in `license_audit.json`, set `graft_mode` to `"design_inspiration"` with an explicit clean-room or verification note.
- Include at least 2–3 concrete `tradeoffs` to prevent feature-bloat mashups.
- Use only `flowchart LR` or `flowchart TD` for `target_architecture_mermaid`, quoting every node label that contains special characters.
- Avoid placing raw literal `<think>` tags inside JSON prose strings.

### Step 3: Assemble & Open Interactive Workbench

Run:

```bash
python "<skill_dir>/scripts/repograft_run.py" assemble \
  ./repograft-work/collected.json \
  ./repograft-work/agent_draft.json \
  --model-label "<this-agent>/byoa" \
  --out ./repograft-out \
  --open
```

Produces and opens:
- `./repograft-out/report.html` — single-file bilingual (`中文 / EN`) interactive workbench with motion effects, license traffic light, and live `SPEC.md` Graft Builder.
- `./repograft-out/BLUEPRINT.md` — portable Markdown blueprint.
- `./repograft-out/fusion.json` — structured report payload (offline re-renderable via `repograft render`).

## Mandatory Review Gate & Chat Deliverable

After opening `report.html`, **do NOT start writing implementation code immediately**. Reply concisely with:
1. Clickable links to `./repograft-out/report.html` and `./repograft-out/BLUEPRINT.md`.
2. **Archived repository warnings** (`archived: true`, if any).
3. **License red/yellow alerts** (especially `clean_room_only` or `UNKNOWN` SPDX licenses).
4. **Recommended base repository & rationale**, plus key **tradeoffs**.
5. Invite the user to toggle grafts inside `report.html` and paste back the live-generated `SPEC.md` whenever they are ready to build.

## Optional Headless / Offline Demo Commands

- Instant offline preview: `python "<skill_dir>/scripts/repograft_run.py" demo --open`
- Headless API or local Ollama mode: `python "<skill_dir>/scripts/repograft_run.py" analyze <repos...> --goal "<goal>" --provider ollama --out ./repograft-out --open`
- List 2026-12 provider presets: `python "<skill_dir>/scripts/repograft_run.py" providers`
