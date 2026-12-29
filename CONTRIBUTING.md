# Contributing to RepoGraft

Thanks for contributing. RepoGraft is a Python 3.11+ project managed with `uv`, with source code under `src/repograft/` and tests under `tests/`.

## Local setup

```bash
uv sync --dev
uv run pytest -v
```

The offline demo needs no API key and is the fastest end-to-end check:

```bash
uv run repograft providers
uv run repograft demo --out ./demo-preview
```

The demo writes `report.html`, `BLUEPRINT.md`, and `fusion.json`. The `collect` and `assemble` modes also support a zero-LLM-key workflow. Run `repograft collect` to gather GitHub data and create `AGENT_BRIEF.md`, then have an AI workbench produce `agent_draft.json` and run `repograft assemble` locally.

## Pull requests

- Keep changes focused and explain the user-visible behavior.
- Add or update deterministic tests for changed behavior.
- Run `uv run pytest -v` and the offline demo before opening a PR.
- Keep Windows and Linux paths portable, use UTF-8 explicitly, and avoid network calls in unit tests.
- Do not commit tokens, generated private data, `.venv`, or large build artifacts.
- Update documentation when CLI flags, output files, or provider behavior changes.

## License and source compliance

RepoGraft performs license compatibility audits, but the audit does not replace legal review. Preserve copyright notices, license files, and Apache `NOTICE` requirements. Do not copy source code from GPL or AGPL projects into a permissively licensed target without an approved licensing plan. Treat MPL and LGPL file or library boundary obligations as release requirements. When compatibility is uncertain, document the source, use a clean-room reimplementation, and ask maintainers before merging.

By submitting code, you agree that your contribution is provided under the repository license and that you have the right to submit it.
