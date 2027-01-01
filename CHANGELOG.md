# Changelog

All notable changes to RepoGraft are documented here. This project follows
[Semantic Versioning](https://semver.org/).

## [0.1.4] - 2027-01-01

### Fixed

- Validate evidence and reference paths against each source repository after model normalization in both assembly and live analysis.
- Exclude conflicting licenses from base selection and always append mandatory clean-room warnings for red sources.
- Restrict unknown licenses and unrecognized SPDX expressions to design inspiration pending manual verification.
- Reject malformed repository records and enforce 2–6 unique repositories after normalization.
- Preserve the bundle language when recomputing license advice to avoid false audit warnings.
- Match offline demo fork counts and last push timestamps to the published repository intelligence snapshot.
- Reject dot segments exposed by stripping the Git repository suffix.

## [0.1.3] - 2026-12-29

### Fixed

- Prioritized root README, manifests, and source entry points in evidence sampling.
- Rejected invented evidence paths and recomputed license audits during assemble.
- Made license compatibility overall status directional against the target license.
- Aligned the offline demo metadata with Showcase 01 and added sampling-boundary safeguards.

## [0.1.2] - 2026-12-29

### Fixed

- Normalized guardrail repository matching, rejected unknown draft references, and enforced duplicate and 2–6 repository checks in public workflows.
- Added GitHub 403 classification, bounded retries for rate limits and transient server errors, redirect following, and actionable token guidance.
- Localized license matrix advice for English reports.

## [0.1.1] - 2026-12-29

Launch-readiness fixes; no behavior changes.

### Fixed

- README showcase table no longer links to unpublished demos 02–05; they are
  now marked as planned, with voting via demo-request issues. Showcase 01
  remains live on GitHub Pages.
- Unified the supported repository count at **2–6** across the README, plugin
  manifests, Agent Skill, and issue templates (the engine has always accepted
  2–6; the README previously said 2–5).
- Chinese launch copy no longer tells users to `pip install repograft`
  (not on PyPI yet); it now uses the working `uvx --from git+...` and
  `npx skills add` install paths.

### Added

- This changelog.

## [0.1.0] - 2026-12-29

Initial release.

- Zero-API-key BYOA workflow: `collect` → your AI workbench → `assemble`.
- 1-second offline demo: `repograft demo --open`.
- Deterministic SPDX license traffic light with pair-by-pair rules and a
  recommended target license; GPL boundaries trigger clean-room rewrite.
- Archived-repository badges and archived-base blocking at assemble time.
- Real issue pitfalls tagged by source (`issue` / `code` / `architecture`).
- Single-file interactive `report.html` with live Graft Builder, click-to-copy
  `SPEC.md`, bilingual UI, and offline re-render from `fusion.json`.
- Optional headless providers (DeepSeek, OpenAI, Gemini, Anthropic, Qwen,
  Doubao, GLM, Kimi, Ollama) via plain `httpx`, zero vendor SDKs.
- Standard Agent Skill at `skills/repograft/SKILL.md` plus Claude Code and
  Codex plugin manifests.
