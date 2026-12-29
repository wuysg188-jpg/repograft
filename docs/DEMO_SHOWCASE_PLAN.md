# RepoGraft Demo Showcase Plan

**Five zero-API-key online demos built to turn a first-time visitor into a GitHub star.**

_Last updated: 2026-12-29 · Built for RepoGraft v0.1_

Each showcase is a 60-second "wow" run of the BYOA workflow: one `repograft collect` command, a draft from your coding agent, and `repograft assemble` to publish a single-file interactive `report.html` to GitHub Pages. Visitors can click through the comparison matrix, inspect real pitfalls, trace the license traffic light, and toggle grafts while `SPEC.md` rewrites itself live.

## Ground Rules

- **Active pool only (verified 2026-12).** Never use archived repositories: `opencode-ai/opencode`, `RooCodeInc/Roo-Code`, `pingcap/ossinsight`.
- **2–6 repos per showcase.** Every group below stays inside the verified pool.
- **Zero API keys.** Everything is reproducible with BYOA; no hosted model or paid key is required.
- **Exact v0.1 CLI surface.** Commands below use only shipped commands and flags.
- **Reserve repo:** `cyclotruc/gitingest` is unused in these five groups and can fill a 5th slot or anchor a future deep-dive.
- **Demo URLs** point to `https://wuysg188-jpg.github.io/repograft/` (Showcase 01 ships as the live Pages demo).

## How Every Showcase Ships (3-Step Loop)

```bash
# 1) Collect evidence + SPDX audit + agent brief
repograft collect <repos...> --goal "<goal>" --out ./work/<slug>

# 2) In your AI workbench (Antigravity / Claude Code / Cursor / WorkBuddy / Codex / 豆包工作端),
#    follow ./work/<slug>/AGENT_BRIEF.md and save the JSON result as ./work/<slug>/agent_draft.json

# 3) Assemble with guardrails on (archived-base block + GPL clean-room rewrite)
repograft assemble ./work/<slug>/collected.json ./work/<slug>/agent_draft.json --out ./out/<slug> --open
```

**Suggested publishing layout:** publish `./out/<slug>/report.html` at `/demos/<slug>/index.html` on GitHub Pages, then replace the placeholder link in the README showcase table with that URL.

## Showcase Index

| # | Slug | Track | Repos | Launch order |
|---|---|---|---|---|
| 01 | `01-repo-intelligence` | Repository analysis (self-bootstrap) | `yamadashy/repomix`, `AsyncFuncAI/deepwiki-open`, `QuantaAlpha/RepoMaster`, `arun-gupta/repo-pulse` | 1 — proof of concept |
| 02 | `02-coding-agents` | Open-source coding agents | `anomalyco/opencode`, `OpenHands/OpenHands`, `cline/cline`, `Aider-AI/aider` | 2 — largest audience |
| 03 | `03-agent-orchestration` | Agent orchestration | `langchain-ai/langgraph`, `crewaiInc/crewai`, `pydantic/pydantic-ai` | 3 |
| 04 | `04-agentic-web-stack` | Browser & scraping | `browser-use/browser-use`, `firecrawl/firecrawl`, `unclecode/crawl4ai` | 4 |
| 05 | `05-agent-memory` | Agent memory layer | `mem0ai/mem0`, `letta-ai/letta` | 5 |

---

## Group 01 · `01-repo-intelligence` — Self-Bootstrap

- **Track:** Repository analysis
- **Repos:** `yamadashy/repomix` · `AsyncFuncAI/deepwiki-open` · `QuantaAlpha/RepoMaster` · `arun-gupta/repo-pulse`
- **Demo URL (placeholder):** `https://wuysg188-jpg.github.io/repograft/demos/01-repo-intelligence/`
- **Showcase Title (EN):** **Repo Intelligence, Fused: Turning 4 Repo-Analysis Tools Into One Blueprint**
- **展示标题 (中文):** **四大仓库分析神器取长补短：零 API Key 拼出终极仓库智能工作台（自举实战）**

**Collect command — English goal**

```bash
repograft collect yamadashy/repomix AsyncFuncAI/deepwiki-open QuantaAlpha/RepoMaster arun-gupta/repo-pulse --goal "Design a fused repository-intelligence workspace that turns any GitHub repo into AI-ready context, living architecture documentation, and maintenance signals, adopting the strongest ideas from all four projects while dodging their real pitfalls and keeping every graft license-clean." --out ./work/01-repo-intelligence
```

**Collect command — 中文 goal**

```bash
repograft collect yamadashy/repomix AsyncFuncAI/deepwiki-open QuantaAlpha/RepoMaster arun-gupta/repo-pulse --goal "融合四个仓库分析项目的最强能力，打造一个把任意 GitHub 仓库变成 AI 友好上下文、持续更新的架构文档与维护健康信号的智能分析工作台，同时避开它们真实存在的坑，并保证每一项借鉴都符合许可证要求。" --out ./work/01-repo-intelligence
```

**3 hooks that earn the star**

1. **Four tools, one scoreboard** — The dimension matrix ranks all four projects side by side, puts a trophy on every winning dimension, and explains each score with a short note.
2. **Pitfalls with receipts** — Every pitfall is tagged `issue`, `code`, or `architecture` with linked evidence files, then carried into the blueprint with a mitigation instead of being buried.
3. **From comparison to build plan in one click** — Toggle grafts in the Graft Builder and watch `SPEC.md` rewrite itself live, ready to paste into Claude Code, Cursor, Codex, or Antigravity while the SPDX traffic light guards every cross-license pick.

---

## Group 02 · `02-coding-agents` — The Four-Way Coding-Agent Showdown

- **Track:** Open-source coding agents
- **Repos:** `anomalyco/opencode` · `OpenHands/OpenHands` · `cline/cline` · `Aider-AI/aider`
- **Demo URL (placeholder):** `https://wuysg188-jpg.github.io/repograft/demos/02-coding-agents/`
- **Showcase Title (EN):** **4 Open-Source Coding Agents, 1 Blueprint: Steal the Best Loop, Drop the Rest**
- **展示标题 (中文):** **四大开源 Coding Agent 同台解剖：留下一套最值得抄的工作流**

**Collect command — English goal**

```bash
repograft collect anomalyco/opencode OpenHands/OpenHands cline/cline Aider-AI/aider --goal "Design a unified open-source coding agent that grafts the strongest planning, editing, terminal and review loops from all four agents, avoids their documented pitfalls, and runs in the terminal or inside the IDE without vendor lock-in." --out ./work/02-coding-agents
```

**Collect command — 中文 goal**

```bash
repograft collect anomalyco/opencode OpenHands/OpenHands cline/cline Aider-AI/aider --goal "融合四个开源 Coding Agent 最擅长的规划、编辑、终端与代码审查闭环，设计一个可在终端与 IDE 中运行、无厂商锁定的统一编码代理，并明确规避它们各自已被记录的真实问题。" --out ./work/02-coding-agents
```

**3 hooks that earn the star**

1. **The four-way coding-agent showdown** — One comparison matrix stacks opencode, OpenHands, Cline, and Aider dimension by dimension, so visitors see which agent wins which loop before reading a single README.
2. **Cherry-pick the agent you want** — Every graft card labels its borrow as `code_reuse`, `dependency`, or `design_inspiration`, with reference file links and a license note, so the blueprint is actionable rather than aspirational.
3. **Copy SPEC.md straight into your agent** — One click copies a ready-to-paste spec for Claude Code, OpenCode, Cursor, Codex, or Antigravity; one more downloads `BLUEPRINT.md` or the JSON that powers the report.

---

## Group 03 · `03-agent-orchestration` — Grafting the Ideal Orchestration Core

- **Track:** Agent orchestration
- **Repos:** `langchain-ai/langgraph` · `crewaiInc/crewai` · `pydantic/pydantic-ai`
- **Demo URL (placeholder):** `https://wuysg188-jpg.github.io/repograft/demos/03-agent-orchestration/`
- **Showcase Title (EN):** **LangGraph vs CrewAI vs PydanticAI: Grafting the Ideal Agent Orchestration Core**
- **展示标题 (中文):** **三大 Agent 编排框架取长补短：拼出你的理想编排内核**

**Collect command — English goal**

```bash
repograft collect langchain-ai/langgraph crewaiInc/crewai pydantic/pydantic-ai --goal "Design a production-ready multi-agent orchestration core that combines graph-based workflows, role-based crews and type-safe agents, with shared observability, human-in-the-loop checkpoints and a clear rule for when to use each pattern." --out ./work/03-agent-orchestration
```

**Collect command — 中文 goal**

```bash
repograft collect langchain-ai/langgraph crewaiInc/crewai pydantic/pydantic-ai --goal "融合图式工作流、角色化团队协作与类型安全代理三种范式，设计一个生产级多 Agent 编排内核，统一可观测性与人工介入检查点，并说清楚每种范式该在什么场景下使用。" --out ./work/03-agent-orchestration
```

**3 hooks that earn the star**

1. **An opinionated starting point, with rationale** — RepoGraft names a recommended base repository for the fused orchestration core and argues why in plain language, instead of telling you to pick whatever has the most stars.
2. **Trade-offs on the table** — When LangGraph, CrewAI, and PydanticAI disagree, the blueprint names each conflict and gives a concrete recommendation — the part LLM chats always skip.
3. **A target architecture you can actually read** — The fused design renders as a Mermaid v12 diagram that re-themes with dark or light mode, with raw source copy and a clean offline fallback.

---

## Group 04 · `04-agentic-web-stack` — Fusing the Agentic Web Stack

- **Track:** Browser & scraping
- **Repos:** `browser-use/browser-use` · `firecrawl/firecrawl` · `unclecode/crawl4ai`
- **Demo URL (placeholder):** `https://wuysg188-jpg.github.io/repograft/demos/04-agentic-web-stack/`
- **Showcase Title (EN):** **Browser-use vs Firecrawl vs Crawl4AI: Fusing the Ultimate Agentic Web Stack**
- **展示标题 (中文):** **三大网页抓取利器合体：拼出 Agent 时代的最强 Web 数据栈**

**Collect command — English goal**

```bash
repograft collect browser-use/browser-use firecrawl/firecrawl unclecode/crawl4ai --goal "Design one agentic web-data stack that unifies browser automation, scrape-to-markdown conversion and high-throughput crawling behind a single interface, with resilient session handling, clean extension points and explicit license boundaries." --out ./work/04-agentic-web-stack
```

**Collect command — 中文 goal**

```bash
repograft collect browser-use/browser-use firecrawl/firecrawl unclecode/crawl4ai --goal "把浏览器自动化、网页转 Markdown 抓取与高吞吐爬虫统一到一套 Agent 网页数据栈中，具备稳定的会话处理、清晰的扩展点与明确的许可证边界，并规避三个项目各自的真实短板。" --out ./work/04-agentic-web-stack
```

**3 hooks that earn the star**

1. **Where scraping stacks actually break** — Real pitfalls tagged `issue`, `code`, and `architecture` expose the failure modes behind browser automation, scraping, and crawling, each paired with a mitigation in the blueprint.
2. **Know what kind of borrow you are taking on** — The Graft Builder marks every pick as `code_reuse`, `dependency`, or `design_inspiration`, with reference files and a plain-language license note for each.
3. **One offline HTML file, zero backend** — Visitors can filter repos, explore strengths and pitfalls, toggle grafts, copy `SPEC.md`, and export `BLUEPRINT.md` inside a single HTML file that works without a network.

---

## Group 05 · `05-agent-memory` — Designing the Memory Layer Agents Actually Need

- **Track:** Agent memory layer
- **Repos:** `mem0ai/mem0` · `letta-ai/letta`
- **Demo URL (placeholder):** `https://wuysg188-jpg.github.io/repograft/demos/05-agent-memory/`
- **Showcase Title (EN):** **Mem0 vs Letta: Designing the Memory Layer Your Agents Actually Need**
- **展示标题 (中文):** **Mem0 与 Letta 取长补短：拼出 Agent 真正需要的长期记忆层**

**Collect command — English goal**

```bash
repograft collect mem0ai/mem0 letta-ai/letta --goal "Design a pluggable long-term memory layer for AI agents that fuses fact extraction, temporal memory management and self-editing memory blocks behind one API, with low-latency retrieval, clean data ownership and a realistic migration path between the two approaches." --out ./work/05-agent-memory
```

**Collect command — 中文 goal**

```bash
repograft collect mem0ai/mem0 letta-ai/letta --goal "融合事实抽取、时序记忆管理与可自编辑记忆块，设计一个可插拔的 AI Agent 长期记忆层，统一 API、低延迟检索与清晰的数据归属，并为两种路线之间给出务实的迁移路径。" --out ./work/05-agent-memory
```

**3 hooks that earn the star**

1. **Two-repo duel, full depth** — A focused head-to-head between Mem0 and Letta proves the workbench shines for 2-repo fusions as strongly as for four-way battles.
2. **A deterministic license guardrail in action** — The SPDX traffic light gives a green, yellow, or red verdict per pair with the exact rule named — `direct_compatible`, `attribution_required`, `clean_room_only`, or `unknown` — and `assemble` applies clean-room mode whenever a GPL boundary demands it.
3. **A memory-layer spec you can ship** — One click copies a build-ready `SPEC.md` for coding agents (Claude Code / OpenCode / Cursor / Codex / Antigravity), or downloads `BLUEPRINT.md` and the JSON that powers the report.

---

## Publishing Checklist

- [ ] Run the English or Chinese `collect` command exactly as written.
- [ ] Open `./work/<slug>/AGENT_BRIEF.md` in your AI workbench and save the draft as `./work/<slug>/agent_draft.json`.
- [ ] Run `repograft assemble ./work/<slug>/collected.json ./work/<slug>/agent_draft.json --out ./out/<slug> --open`.
- [ ] Publish `./out/<slug>/report.html` to `/demos/<slug>/index.html` on GitHub Pages.
- [ ] Verify the live GitHub Pages URL under `wuysg188-jpg` is linked in the README showcase table.
- [ ] Share the demo using one of its three hooks as the post headline.
