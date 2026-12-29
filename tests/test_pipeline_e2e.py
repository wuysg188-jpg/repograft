"""End-to-end mocked tests for engine, LLM client, renderer, and CLI."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from repograft.cli import app
from repograft.collector import CollectedFile, CollectedIssue, CollectedRepo
from repograft.engine import (
    assemble_from_draft,
    build_sample_demo_report,
    collect_workspace,
    run_analysis,
)
from repograft.llm import (
    ANTHROPIC_API_VERSION,
    LLMClient,
    LLMError,
    ResolvedProvider,
    resolve_provider_config,
)
from repograft.renderer import render_html, serialize_json_for_script, write_outputs


class FakeLLM:
    def __init__(self, handler):
        self.provider = "fake"
        self.model = "fake-model-1"
        self._handler = handler
        self.calls: list[list[dict[str, str]]] = []

    async def complete(self, messages: list[dict[str, str]], max_tokens: int = 8192) -> str:
        self.calls.append(messages)
        return self._handler(messages, len(self.calls))


def _make_fake_repos(all_archived: bool = False) -> list[CollectedRepo]:
    return [
        CollectedRepo(
            full_name="acme/old-lib",
            url="https://github.com/acme/old-lib",
            description="Old MIT lib",
            stars=500,
            forks=50,
            default_branch="main",
            language="Python",
            license_spdx="MIT",
            last_pushed="2023-01-01T00:00:00Z",
            topics=[],
            archived=True,
            files=[CollectedFile(path="README.md", content="old lib")],
            issues=[
                CollectedIssue(
                    number=10,
                    title="Unmaintained",
                    state="open",
                    comments=12,
                    reactions_plus_one=20,
                    labels=["bug"],
                    url="https://github.com/acme/old-lib/issues/10",
                    body_excerpt="broken on modern Python",
                )
            ],
            tree_paths=["README.md"],
        ),
        CollectedRepo(
            full_name="acme/gpl-tool",
            url="https://github.com/acme/gpl-tool",
            description="GPL tool",
            stars=1200,
            forks=100,
            default_branch="main",
            language="Python",
            license_spdx="GPL-3.0",
            last_pushed="2026-12-01T00:00:00Z",
            topics=[],
            archived=all_archived,
            files=[CollectedFile(path="src/engine.py", content="def run(): pass")],
            issues=[],
            tree_paths=["src/engine.py"],
        ),
        CollectedRepo(
            full_name="acme/clean-base",
            url="https://github.com/acme/clean-base",
            description="Apache base",
            stars=900,
            forks=80,
            default_branch="main",
            language="Python",
            license_spdx="Apache-2.0",
            last_pushed="2026-12-20T00:00:00Z",
            topics=[],
            archived=all_archived,
            files=[CollectedFile(path="src/cli.py", content="def main(): pass")],
            issues=[],
            tree_paths=["src/cli.py"],
        ),
    ]


@pytest.mark.asyncio
async def test_engine_guardrails_and_json_retry(monkeypatch):
    fake_repos = _make_fake_repos(all_archived=False)

    async def fake_collect(refs, token=None, max_files=12, max_chars_per_repo=36000):
        return fake_repos

    monkeypatch.setattr("repograft.engine.collect_repos", fake_collect)
    gpl_stage1_attempts = 0

    def llm_handler(messages: list[dict[str, str]], call_idx: int) -> str:
        nonlocal gpl_stage1_attempts
        user_msg = messages[1]["content"]
        if "单仓拆解分析师" in messages[0]["content"]:
            if "acme/old-lib" in user_msg:
                return json.dumps(
                    {
                        "full_name": "wrong/name",
                        "summary": "Old library",
                        "architecture_style": "CLI",
                        "strengths": [
                            {
                                "title": "Simple API",
                                "dimension": "UX",
                                "why_good": "Easy to read",
                                "evidence_files": ["README.md"],
                                "reuse_difficulty": "easy",
                            }
                        ],
                        "pitfalls": [],  # omit archived pitfall intentionally
                    }
                )
            if "acme/gpl-tool" in user_msg:
                gpl_stage1_attempts += 1
                if gpl_stage1_attempts == 1:
                    return "not valid json {broken"
                return json.dumps(
                    {
                        "full_name": "acme/gpl-tool",
                        "summary": "GPL engine",
                        "architecture_style": "Engine",
                        "strengths": [],
                        "pitfalls": [],
                    }
                )
            return json.dumps(
                {
                    "full_name": "acme/clean-base",
                    "summary": "Clean base",
                    "architecture_style": "CLI",
                    "strengths": [],
                    "pitfalls": [],
                }
            )
        # Stage 2 deliberately violates both archived and license rules
        return json.dumps(
            {
                "comparison_matrix": {
                    "dimensions": ["Maintainability"],
                    "rows": [
                        {
                            "dimension": "Maintainability",
                            "winner": "acme/clean-base",
                            "scores": {
                                "acme/old-lib": 2,
                                "acme/gpl-tool": 6,
                                "acme/clean-base": 9,
                            },
                            "notes": {
                                "acme/old-lib": "archived",
                                "acme/gpl-tool": "active",
                                "acme/clean-base": "great",
                            },
                        }
                    ],
                },
                "blueprint": {
                    "recommended_base_repo": "acme/old-lib",
                    "rationale": "Looks simple.",
                    "graft_plan": [
                        {
                            "id": "graft-1",
                            "from_repo": "acme/gpl-tool",
                            "module_name": "Parser",
                            "what_to_adopt": "AST pruning",
                            "reference_files": ["src/engine.py"],
                            "graft_mode": "code_reuse",
                            "license_note": "GPL",
                            "default_selected": True,
                        }
                    ],
                    "pitfalls_to_avoid": [],
                    "tradeoffs": [],
                    "target_architecture_mermaid": 'flowchart LR\n  A["In"] --> B["Out"]',
                    "next_step_spec_markdown": "### Plan\n- Step 1",
                },
            }
        )

    report = await run_analysis(
        ["acme/old-lib", "acme/gpl-tool", "acme/clean-base"],
        "Build a clean MIT CLI tool",
        FakeLLM(llm_handler),
        target_license="MIT",
        output_language="zh",
    )

    assert gpl_stage1_attempts == 2
    old_report = next(r for r in report.repos if r.full_name == "acme/old-lib")
    assert old_report.archived is True
    assert any(p.severity == "high" and "归档" in p.title for p in old_report.pitfalls)

    assert report.blueprint.recommended_base_repo == "acme/clean-base"
    assert "确定性修正" in report.blueprint.rationale

    graft = report.blueprint.graft_plan[0]
    assert graft.graft_mode == "design_inspiration"
    assert "洁净室" in graft.license_note
    assert report.license_audit.overall_status == "red"


@pytest.mark.asyncio
async def test_engine_all_archived_falls_back_to_greenfield(monkeypatch):
    fake_repos = _make_fake_repos(all_archived=True)

    async def fake_collect(refs, token=None, max_files=12, max_chars_per_repo=36000):
        return fake_repos

    monkeypatch.setattr("repograft.engine.collect_repos", fake_collect)

    def llm_handler(messages: list[dict[str, str]], call_idx: int) -> str:
        if "单仓拆解分析师" in messages[0]["content"]:
            return json.dumps(
                {"full_name": "x", "summary": "s", "architecture_style": "a", "strengths": [], "pitfalls": []}
            )
        return json.dumps(
            {
                "comparison_matrix": {"dimensions": [], "rows": []},
                "blueprint": {
                    "recommended_base_repo": "acme/old-lib",
                    "rationale": "oops",
                    "graft_plan": [],
                    "pitfalls_to_avoid": [],
                    "tradeoffs": [],
                    "target_architecture_mermaid": "",
                    "next_step_spec_markdown": "",
                },
            }
        )

    report = await run_analysis(
        ["acme/old-lib", "acme/gpl-tool", "acme/clean-base"],
        "Build fresh",
        FakeLLM(llm_handler),
        output_language="en",
    )
    assert report.blueprint.recommended_base_repo == "greenfield"
    assert "Deterministic override" in report.blueprint.rationale


@pytest.mark.asyncio
async def test_llm_client_protocols_and_retry():
    seen: list[tuple[str, dict[str, str], dict]] = []
    attempts = 0

    def openai_handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        seen.append((str(request.url), dict(request.headers), json.loads(request.content)))
        if attempts == 1:
            return httpx.Response(429, json={"error": "rate limit"})
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"ok": true}'}}]})

    openai_client = LLMClient(
        ResolvedProvider("deepseek", "openai_compat", "https://api.deepseek.com/v1", "deepseek-chat", "k"),
        backoff_seconds=0.0,
        transport=httpx.MockTransport(openai_handler),
    )
    assert await openai_client.complete([{"role": "user", "content": "hi"}]) == '{"ok": true}'
    assert attempts == 2
    assert "temperature" not in seen[0][2]

    def gemini_handler(request: httpx.Request) -> httpx.Response:
        seen.append((str(request.url), dict(request.headers), json.loads(request.content)))
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"text": "internal thought", "thought": True},
                                {"text": '{"gemini": true}'},
                            ]
                        }
                    }
                ]
            },
        )

    gemini_client = LLMClient(
        ResolvedProvider("gemini", "gemini", "https://generativelanguage.googleapis.com/v1beta", "gemini-3.8-flash", "gk"),
        transport=httpx.MockTransport(gemini_handler),
    )
    res_g = await gemini_client.complete(
        [{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}]
    )
    assert res_g == '{"gemini": true}'
    assert seen[-1][1].get("x-goog-api-key") == "gk"
    assert seen[-1][2]["systemInstruction"]["parts"][0]["text"] == "sys"

    def anthropic_handler(request: httpx.Request) -> httpx.Response:
        seen.append((str(request.url), dict(request.headers), json.loads(request.content)))
        return httpx.Response(
            200,
            json={"content": [{"type": "thinking", "thinking": "..."}, {"type": "text", "text": '{"claude": true}'}]},
        )

    anthropic_client = LLMClient(
        ResolvedProvider("anthropic", "anthropic", "https://api.anthropic.com/v1", "claude-sonnet-5-6", "ak"),
        transport=httpx.MockTransport(anthropic_handler),
    )
    res_a = await anthropic_client.complete(
        [{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}]
    )
    assert res_a == '{"claude": true}'
    assert seen[-1][1].get("anthropic-version") == ANTHROPIC_API_VERSION
    assert seen[-1][1].get("x-api-key") == "ak"
    assert "temperature" not in seen[-1][2]

    def auth_fail_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "invalid key"})

    bad_client = LLMClient(
        ResolvedProvider("openai", "openai_compat", "https://api.openai.com/v1", "gpt-6.2-sol", "bad"),
        transport=httpx.MockTransport(auth_fail_handler),
    )
    with pytest.raises(LLMError, match="Authentication failed"):
        await bad_client.complete([{"role": "user", "content": "hi"}])


def test_resolve_provider_config(monkeypatch):
    for key in (
        "DEEPSEEK_API_KEY",
        "GEMINI_API_KEY",
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "DASHSCOPE_API_KEY",
        "ARK_API_KEY",
        "ZHIPU_API_KEY",
        "MOONSHOT_API_KEY",
        "OPENAI_BASE_URL",
        "REPOGRAFT_API_KEY",
        "REPOGRAFT_MODEL",
    ):
        monkeypatch.delenv(key, raising=False)

    with pytest.raises(LLMError, match="No LLM provider specified"):
        resolve_provider_config()

    monkeypatch.setenv("DASHSCOPE_API_KEY", "ds-key")
    cfg = resolve_provider_config()
    assert cfg.provider == "qwen"
    assert cfg.model == "qwen4-max"

    ollama = resolve_provider_config(provider="ollama")
    assert ollama.provider == "ollama"
    assert ollama.api_key == ""


def test_renderer_xss_escaping_and_mermaid_cdn(tmp_path: Path):
    escaped = serialize_json_for_script({"danger": "</script><!--x\u2028\u2029"})
    assert "</script>" not in escaped
    assert "<\\/script>" in escaped
    assert "<\\!--" in escaped
    assert "\\u2028" in escaped and "\\u2029" in escaped

    report = build_sample_demo_report()
    report.repos[0].summary = "Test </script><img src=x onerror=alert(1)>"
    html = render_html(report)
    assert "https://cdn.jsdelivr.net/npm/mermaid@12/dist/mermaid.min.js" in html
    assert "[https://cdn.jsdelivr.net/npm/mermaid@12" not in html
    assert "sanitizeMermaidSvg" in html
    assert "motion-read-progress" in html
    assert "motion-border-beam" in html
    assert "initMotionLayer" in html
    assert "motion-beam-edge" in html
    assert 'id="langToggle"' in html
    assert "repograft-lang" in html
    assert "取各家之长" in html
    assert "嫁接工作台" in html
    assert "{{ report_json" not in html
    assert "<\\/script>" in html

    outputs = write_outputs(report, tmp_path / "out")
    assert outputs["fusion_json"].exists()
    assert outputs["blueprint_md"].exists()
    assert outputs["report_html"].exists()
    assert "RepoGraft Blueprint" in outputs["blueprint_md"].read_text(encoding="utf-8")


@pytest.mark.asyncio
async def test_collect_workspace_and_assemble_from_draft(monkeypatch, tmp_path: Path):
    fake_repos = _make_fake_repos(all_archived=False)

    async def fake_collect(refs, token=None, max_files=12, max_chars_per_repo=36000):
        return fake_repos

    monkeypatch.setattr("repograft.engine.collect_repos", fake_collect)
    work_dir = tmp_path / "work"
    bundle, paths = await collect_workspace(
        ["acme/old-lib", "acme/gpl-tool", "acme/clean-base"],
        "Build a clean MIT CLI tool",
        target_license="MIT",
        output_language="zh",
        out_dir=work_dir,
    )
    assert paths["collected_json"].exists()
    assert paths["license_audit_json"].exists()
    assert paths["agent_brief_md"].exists()
    brief = paths["agent_brief_md"].read_text(encoding="utf-8")
    assert "acme/old-lib" in brief
    assert "Archived repositories detected" in brief
    assert "agent_draft.json" in brief

    raw_draft = (
        "<think>Draft reasoning with {\"fake\": 1}</think>\n"
        "```json\n"
        + json.dumps(
            {
                "model_used": "agent-workbench/test-model",
                "repos_dissection": [
                    {
                        "full_name": "acme/old-lib",
                        "summary": "Old lib",
                        "architecture_style": "CLI",
                        "strengths": [],
                        "pitfalls": [],  # intentionally omit archived pitfall
                    },
                    {
                        "full_name": "acme/gpl-tool",
                        "summary": "GPL engine",
                        "architecture_style": "Engine",
                        "strengths": [],
                        "pitfalls": [],
                    },
                ],
                "comparison_matrix": {
                    "dimensions": ["Maintainability"],
                    "rows": [
                        {
                            "dimension": "Maintainability",
                            "winner": "acme/clean-base",
                            "scores": {
                                "acme/old-lib": 2,
                                "acme/gpl-tool": 6,
                                "acme/clean-base": 9,
                            },
                            "notes": {},
                        }
                    ],
                },
                "blueprint": {
                    "recommended_base_repo": "acme/old-lib",
                    "rationale": "Simple.",
                    "graft_plan": [
                        {
                            "id": "graft-1",
                            "from_repo": "acme/gpl-tool",
                            "module_name": "Parser",
                            "what_to_adopt": "AST pruning",
                            "reference_files": ["src/engine.py"],
                            "graft_mode": "code_reuse",
                            "license_note": "GPL",
                            "default_selected": True,
                        }
                    ],
                    "pitfalls_to_avoid": [],
                    "tradeoffs": [],
                    "target_architecture_mermaid": 'flowchart LR\n  A["In"] --> B["Out"]',
                    "next_step_spec_markdown": "### Plan",
                },
            },
            ensure_ascii=False,
        )
        + "\n```"
    )
    report = assemble_from_draft(bundle, raw_draft)
    assert report.meta.model_used == "agent-workbench/test-model"
    old_repo = next(r for r in report.repos if r.full_name == "acme/old-lib")
    assert any(p.severity == "high" and "归档" in p.title for p in old_repo.pitfalls)
    assert report.blueprint.recommended_base_repo == "acme/clean-base"
    assert report.blueprint.graft_plan[0].graft_mode == "design_inspiration"
    assert "洁净室" in report.blueprint.graft_plan[0].license_note


def test_cli_collect_and_assemble(monkeypatch, tmp_path: Path):
    fake_repos = _make_fake_repos(all_archived=False)

    async def fake_collect(refs, token=None, max_files=12, max_chars_per_repo=36000):
        return fake_repos

    monkeypatch.setattr("repograft.engine.collect_repos", fake_collect)
    runner = CliRunner(env={"COLUMNS": "140"})
    work_dir = tmp_path / "wb"
    res_collect = runner.invoke(
        app,
        [
            "collect",
            "acme/old-lib",
            "acme/gpl-tool",
            "acme/clean-base",
            "--goal",
            "Compare tools",
            "--out",
            str(work_dir),
        ],
    )
    assert res_collect.exit_code == 0, res_collect.output
    assert (work_dir / "collected.json").exists()
    assert (work_dir / "AGENT_BRIEF.md").exists()

    draft_path = work_dir / "agent_draft.json"
    draft_path.write_text(
        json.dumps(
            {
                "repos_dissection": [],
                "comparison_matrix": {"dimensions": [], "rows": []},
                "blueprint": {
                    "recommended_base_repo": "acme/clean-base",
                    "rationale": "Active and Apache-2.0.",
                    "graft_plan": [],
                    "pitfalls_to_avoid": [],
                    "tradeoffs": [],
                    "target_architecture_mermaid": 'flowchart LR\n  A["Start"] --> B["End"]',
                    "next_step_spec_markdown": "### Ready",
                },
            }
        ),
        encoding="utf-8",
    )
    out_dir = tmp_path / "wb-out"
    res_assemble = runner.invoke(
        app,
        [
            "assemble",
            str(work_dir / "collected.json"),
            str(draft_path),
            "--model-label",
            "workbench/manual",
            "--out",
            str(out_dir),
        ],
    )
    assert res_assemble.exit_code == 0, res_assemble.output
    assert (out_dir / "report.html").exists()
    assert (out_dir / "BLUEPRINT.md").exists()
    html = (out_dir / "report.html").read_text(encoding="utf-8")
    assert "sanitizeMermaidSvg" in html
    assert "https://cdn.jsdelivr.net/npm/mermaid@12/dist/mermaid.min.js" in html


def test_cli_providers_demo_and_render(tmp_path: Path):
    runner = CliRunner(env={"COLUMNS": "160"})
    res_providers = runner.invoke(app, ["providers"])
    assert res_providers.exit_code == 0, res_providers.output
    for model_name in ("qwen4-max", "doubao-seed-2.1-pro", "glm-5.2", "kimi-k3"):
        assert model_name in res_providers.output

    demo_dir = tmp_path / "demo"
    res_demo = runner.invoke(app, ["demo", "--out", str(demo_dir)])
    assert res_demo.exit_code == 0, res_demo.output
    assert (demo_dir / "report.html").exists()
    assert (demo_dir / "BLUEPRINT.md").exists()
    assert (demo_dir / "fusion.json").exists()

    rerender_dir = tmp_path / "rerender"
    res_render = runner.invoke(
        app, ["render", str(demo_dir / "fusion.json"), "--out", str(rerender_dir)]
    )
    assert res_render.exit_code == 0, res_render.output
    assert (rerender_dir / "report.html").exists()
    assert (rerender_dir / "BLUEPRINT.md").exists()
