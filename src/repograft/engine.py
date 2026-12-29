"""Core RepoGraft pipeline orchestrator with deterministic guardrails."""

from __future__ import annotations

import asyncio
import json
import warnings
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from pydantic import ValidationError

from repograft import __tool_name__, __version__
from repograft.collector import CollectedFile, CollectedIssue, CollectedRepo, collect_repos, parse_repo_ref
from repograft.license_matrix import audit_licenses, normalize_spdx, repo_license_status
from repograft.models import (
    ComparisonMatrix,
    FusionBlueprint,
    FusionReport,
    GraftItem,
    LicenseAudit,
    MatrixRow,
    PitfallItem,
    PitfallToAvoid,
    ReportMeta,
    RepoReport,
    Stage1Dissection,
    Stage2Synthesis,
    StrengthItem,
    TradeoffItem,
)
from repograft.prompts import (
    build_stage1_messages,
    build_stage2_messages,
    extract_json_object,
)


class CompletionBackend(Protocol):
    provider: str
    model: str

    async def complete(self, messages: list[dict[str, str]], max_tokens: int = 8192) -> str: ...


ProgressCallback = Callable[[str], None]


def _notify(callback: ProgressCallback | None, message: str) -> None:
    if callback is not None:
        callback(message)


def _has_archived_pitfall(pitfalls: list[PitfallItem]) -> bool:
    for item in pitfalls:
        hay = f"{item.title} {item.evidence}".lower()
        if item.severity == "high" and ("archived" in hay or "归档" in hay):
            return True
    return False


def _pick_fallback_base_repo(
    repos: list[CollectedRepo],
    matrix: ComparisonMatrix,
) -> str:
    non_archived = [r.full_name for r in repos if not r.archived]
    if not non_archived:
        return "greenfield"
    totals: dict[str, list[int]] = {name: [] for name in non_archived}
    for row in matrix.rows:
        for name, score in row.scores.items():
            if name in totals:
                totals[name].append(score)
    best = max(
        non_archived,
        key=lambda n: (sum(totals[n]) / len(totals[n]) if totals[n] else -1.0, n),
    )
    return best


def _ensure_archived_pitfall(
    repo: CollectedRepo,
    result: Stage1Dissection,
    output_language: str,
) -> Stage1Dissection:
    """Deterministic Stage 1 guardrails: normalize full_name and flag archived repos."""
    result.full_name = repo.full_name
    if repo.archived and not _has_archived_pitfall(result.pitfalls):
        is_zh = output_language.strip().lower().startswith("zh")
        result.pitfalls.insert(
            0,
            PitfallItem(
                title="仓库已归档（停止维护）" if is_zh else "Repository is archived (unmaintained)",
                source="architecture",
                evidence=(
                    "GitHub 元数据显示 archived=true，仓库已停止维护，存在安全补丁缺失与依赖腐化风险。"
                    if is_zh
                    else "GitHub metadata reports archived=true; maintenance has stopped, introducing unpatched security and dependency rot risks."
                ),
                severity="high",
            ),
        )
    return result


async def _dissect_single_repo(
    repo: CollectedRepo,
    goal: str,
    llm_client: CompletionBackend,
    output_language: str,
    semaphore: asyncio.Semaphore,
    on_progress: ProgressCallback | None,
) -> Stage1Dissection:
    messages = build_stage1_messages(
        goal=goal,
        repo_payload=repo.to_prompt_payload(),
        output_language=output_language,
    )
    last_error: Exception | None = None
    async with semaphore:
        _notify(on_progress, f"Dissecting {repo.full_name} (Stage 1)...")
        for attempt in range(2):
            raw = await llm_client.complete(messages, max_tokens=4096)
            try:
                parsed = extract_json_object(raw)
                result = Stage1Dissection.model_validate(parsed)
                break
            except (ValueError, ValidationError) as exc:
                last_error = exc
                if attempt == 1:
                    raise RuntimeError(
                        f"Stage 1 JSON parsing/validation failed for {repo.full_name}: {exc}"
                    ) from exc
                messages = messages + [
                    {"role": "assistant", "content": raw},
                    {
                        "role": "user",
                        "content": (
                            "Your previous output could not be parsed or failed schema validation: "
                            f"{exc}. Return ONLY one valid JSON object matching the Stage 1 schema."
                        ),
                    },
                ]
        else:  # pragma: no cover
            raise RuntimeError(f"Stage 1 failed for {repo.full_name}: {last_error}")

    # Deterministic Stage 1 guardrails
    return _ensure_archived_pitfall(repo, result, output_language)


async def _synthesize_blueprint(
    goal: str,
    dissected_payloads: list[dict],
    license_audit_dict: dict,
    llm_client: CompletionBackend,
    output_language: str,
    on_progress: ProgressCallback | None,
) -> Stage2Synthesis:
    _notify(on_progress, "Synthesizing comparison matrix & Fusion Blueprint (Stage 2)...")
    messages = build_stage2_messages(
        goal=goal,
        dissected_repos=dissected_payloads,
        license_audit=license_audit_dict,
        output_language=output_language,
    )
    for attempt in range(2):
        raw = await llm_client.complete(messages, max_tokens=8192)
        try:
            parsed = extract_json_object(raw)
            return Stage2Synthesis.model_validate(parsed)
        except (ValueError, ValidationError) as exc:
            if attempt == 1:
                raise RuntimeError(
                    f"Stage 2 JSON parsing/validation failed: {exc}"
                ) from exc
            messages = messages + [
                {"role": "assistant", "content": raw},
                {
                    "role": "user",
                    "content": (
                        "Your previous output could not be parsed or failed schema validation: "
                        f"{exc}. Return ONLY one valid JSON object matching the Stage 2 schema."
                    ),
                },
            ]
    raise RuntimeError("Stage 2 synthesis failed unexpectedly.")  # pragma: no cover


def _apply_stage2_guardrails(
    synthesis: Stage2Synthesis,
    collected: list[CollectedRepo],
    target_license: str,
    output_language: str,
) -> Stage2Synthesis:
    is_zh = output_language.strip().lower().startswith("zh")
    canonical = {r.full_name.lower(): r.full_name for r in collected}
    archived_set = {r.full_name.lower() for r in collected if r.archived}
    license_map = {r.full_name.lower(): r.license_spdx for r in collected}
    bp = synthesis.blueprint

    # Guardrail 1: never allow an archived repo as recommended_base_repo
    base_key = str(bp.recommended_base_repo).strip().lower()
    if base_key not in canonical and base_key != "greenfield":
        original = bp.recommended_base_repo
        bp.recommended_base_repo = _pick_fallback_base_repo(collected, synthesis.comparison_matrix)
        note = (f" [确定性修正：推荐底座 {original} 不在已采集仓库中，已改选为 {bp.recommended_base_repo}。]" if is_zh else f" [Deterministic override: unknown base repo {original}; switched to {bp.recommended_base_repo}].")
        bp.rationale = (bp.rationale.strip() + note).strip()
    elif base_key in canonical:
        bp.recommended_base_repo = canonical[base_key]
    if bp.recommended_base_repo.lower() in archived_set:
        original = bp.recommended_base_repo
        fallback = _pick_fallback_base_repo(collected, synthesis.comparison_matrix)
        bp.recommended_base_repo = fallback
        override_note = (
            f" [确定性修正：原推荐底座 {original} 已归档（archived=true），已自动改选为 {fallback}。]"
            if is_zh
            else f" [Deterministic override: {original} is archived on GitHub, switched base repo to {fallback}.]"
        )
        bp.rationale = (bp.rationale.strip() + override_note).strip()

    # Guardrail 2: enforce clean-room design_inspiration for red / clean_room_only licenses
    norm_target = normalize_spdx(target_license)
    for graft in bp.graft_plan:
        source_key = str(graft.from_repo).strip().lower()
        if source_key not in canonical:
            graft.graft_mode = "design_inspiration"
            graft.license_note = (graft.license_note.strip() + (f" [确定性修正：来源仓库 {graft.from_repo} 不在已采集仓库中，已降级为设计借鉴。]" if is_zh else f" [Deterministic override: unknown source repo {graft.from_repo}; reduced to design inspiration.]")).strip()
            continue
        graft.from_repo = canonical[source_key]
        repo_lic = license_map.get(source_key)
        if repo_lic is None:
            continue
        status, rule, advice = repo_license_status(repo_lic, norm_target)
        if status == "red" or rule == "clean_room_only":
            graft.graft_mode = "design_inspiration"
            note_lower = graft.license_note.lower()
            if "clean-room" not in note_lower and "洁净室" not in graft.license_note:
                warning = (
                    f"[合规强制拦截] {repo_lic} → {norm_target} 存在冲突，仅可借鉴设计思路做洁净室重写。{advice}"
                    if is_zh
                    else f"[Compliance override] {repo_lic} -> {norm_target} conflicts; clean-room design inspiration only. {advice}"
                )
                graft.license_note = f"{graft.license_note.strip()} {warning}".strip()
    return synthesis


async def run_analysis(
    repo_refs: list[str],
    goal: str,
    llm_client: CompletionBackend,
    *,
    github_token: str | None = None,
    target_license: str = "MIT",
    output_language: str = "zh",
    max_files: int = 12,
    max_chars_per_repo: int = 36000,
    on_progress: ProgressCallback | None = None,
) -> FusionReport:
    """Execute the full RepoGraft pipeline and return a validated FusionReport."""
    cleaned_goal = goal.strip()
    if not cleaned_goal:
        raise ValueError("goal must be a non-empty string.")
    if not 2 <= len(repo_refs) <= 6:
        raise ValueError("Please provide between 2 and 6 GitHub repositories to compare.")
    normalized_refs = [parse_repo_ref(ref)[0].lower() + "/" + parse_repo_ref(ref)[1].lower() for ref in repo_refs]
    if len(set(normalized_refs)) != len(normalized_refs):
        raise ValueError("Repository list contains duplicates (case-insensitive).")
    if len(repo_refs) < 2 or len(repo_refs) > 6:
        raise ValueError("Please provide between 2 and 6 GitHub repositories to compare.")

    _notify(on_progress, f"Collecting metadata, source trees & top issues for {len(repo_refs)} repos...")
    collected = await collect_repos(
        repo_refs,
        token=github_token,
        max_files=max_files,
        max_chars_per_repo=max_chars_per_repo,
    )

    _notify(on_progress, "Auditing SPDX license compatibility...")
    license_audit_dict = audit_licenses(
        {r.full_name: r.license_spdx for r in collected},
        target_license=target_license,
        output_language=output_language,
    )
    license_audit = LicenseAudit.model_validate(license_audit_dict)

    sem = asyncio.Semaphore(4)
    dissections = await asyncio.gather(
        *[
            _dissect_single_repo(repo, cleaned_goal, llm_client, output_language, sem, on_progress)
            for repo in collected
        ]
    )

    dissected_payloads: list[dict] = []
    for repo, dis in zip(collected, dissections):
        payload = dis.model_dump(mode="json")
        payload["archived"] = repo.archived
        dissected_payloads.append(payload)

    synthesis = await _synthesize_blueprint(
        cleaned_goal,
        dissected_payloads,
        license_audit_dict,
        llm_client,
        output_language,
        on_progress,
    )
    synthesis = _apply_stage2_guardrails(synthesis, collected, target_license, output_language)

    repo_reports = [
        RepoReport(
            full_name=repo.full_name,
            url=repo.url,
            stars=repo.stars,
            forks=repo.forks,
            language=repo.language,
            license_spdx=normalize_spdx(repo.license_spdx),
            last_pushed=repo.last_pushed,
            archived=repo.archived,
            summary=dis.summary,
            architecture_style=dis.architecture_style,
            strengths=dis.strengths,
            pitfalls=dis.pitfalls,
            collected_file_count=len(repo.files),
            tree_truncated=repo.tree_truncated,
        )
        for repo, dis in zip(collected, dissections)
    ]

    model_used = f"{llm_client.provider}/{llm_client.model}"
    return FusionReport(
        meta=ReportMeta(
            tool=__tool_name__,
            version=__version__,
            generated_at=datetime.now(timezone.utc).isoformat(),
            goal=cleaned_goal,
            model_used=model_used,
        ),
        repos=repo_reports,
        license_audit=license_audit,
        comparison_matrix=synthesis.comparison_matrix,
        blueprint=synthesis.blueprint,
    )


def build_sample_demo_report() -> FusionReport:
    """Offline dogfooding showcase comparing RepoGraft's own inspiration repos."""
    repos = [
        RepoReport(
            full_name="yamadashy/repomix",
            url="https://github.com/yamadashy/repomix",
            stars=30199,
            forks=1500,
            language="TypeScript",
            license_spdx="MIT",
            last_pushed="2026-12-20T10:00:00Z",
            archived=False,
            summary="将任意代码仓库打包成对 LLM 友好的单一结构化文件，内置 Token 统计与安全过滤。",
            architecture_style="CLI + Modular File Packer Pipeline",
            strengths=[
                StrengthItem(
                    title="精细的忽略规则与字符/Token 预算控制",
                    dimension="Context Packing",
                    why_good="分层过滤 lock 文件、二进制与构建产物，并在打包前精确计算 Token 开销，避免吹爆模型上下文。",
                    evidence_files=["README.md", "package.json"],
                    reuse_difficulty="easy",
                ),
                StrengthItem(
                    title="零配置 CLI + MCP 友好输出",
                    dimension="Developer UX",
                    why_good="支持单命令运行与结构化 XML/Markdown/JSON 输出，便于被各类 Coding Agent 直接消费。",
                    evidence_files=["README.md"],
                    reuse_difficulty="easy",
                ),
            ],
            pitfalls=[
                PitfallItem(
                    title="只做单仓打包，缺少跨仓横评与取舍引擎",
                    source="architecture",
                    evidence="核心定位是仓库序列化工具，不抓 Issues 痛点，也不输出竞品对比矩阵与融合蓝图。",
                    severity="high",
                ),
                PitfallItem(
                    title="超大单体仓库打包易耗尽输出预算",
                    source="issue",
                    evidence="多语言大型仓库需要更激进的文件打分剪枝，而不是全量塞入上下文。",
                    severity="medium",
                ),
            ],
        ),
        RepoReport(
            full_name="AsyncFuncAI/deepwiki-open",
            url="https://github.com/AsyncFuncAI/deepwiki-open",
            stars=18678,
            forks=1850,
            language="Python",
            license_spdx="MIT",
            last_pushed="2026-12-18T08:30:00Z",
            archived=False,
            summary="把单个 GitHub/GitLab 仓库自动转成带架构图与 RAG 问答的交互式 Wiki。",
            architecture_style="Web App + RAG Wiki Generator",
            strengths=[
                StrengthItem(
                    title="自动生成可视化架构图（Mermaid）",
                    dimension="Visualization",
                    why_good="用 Mermaid 图表直观呈现模块关系与数据流，极大提升新读者 3 秒理解效率。",
                    evidence_files=["README.md"],
                    reuse_difficulty="medium",
                ),
                StrengthItem(
                    title="多模型 Provider 抽象支持",
                    dimension="LLM Portability",
                    why_good="兼容国内外云端 API 与本地模型，降低开发者试用门槛。",
                    evidence_files=["README.md"],
                    reuse_difficulty="easy",
                ),
            ],
            pitfalls=[
                PitfallItem(
                    title="偏向单仓文档站点，部署链条偏重",
                    source="architecture",
                    evidence="通常需要前后端服务/容器环境启动，不如单文件 HTML 报告便于离线打开与分享。",
                    severity="high",
                ),
                PitfallItem(
                    title="缺少确定性 License 冲突审计",
                    source="code",
                    evidence="不提供跨仓 SPDX 兼容性判定与洁净室重写警示。",
                    severity="medium",
                ),
            ],
        ),
        RepoReport(
            full_name="QuantaAlpha/RepoMaster",
            url="https://github.com/QuantaAlpha/RepoMaster",
            stars=561,
            forks=290,
            language="Python",
            license_spdx="UNKNOWN",
            last_pushed="2026-11-30T12:00:00Z",
            archived=False,
            summary="构建函数调用图与模块依赖树，帮助 AI Agent 探索并复用 GitHub 仓库组件。",
            architecture_style="Autonomous Repo Exploration Agent",
            strengths=[
                StrengthItem(
                    title="两阶段结构化代码探索思维",
                    dimension="Architecture Analysis",
                    why_good="先构建模块树/关键入口地图，再按需深读核心源码，显著减少幻觉与无效 Token。",
                    evidence_files=["README.md"],
                    reuse_difficulty="medium",
                ),
            ],
            pitfalls=[
                PitfallItem(
                    title="偏向通用代码复现研究，缺乏面向选型的交互工作台",
                    source="architecture",
                    evidence="没有多仓库横向对比打分矩阵、Issue 痛点挖坑和一键复制 SPEC.md 的产品闭环。",
                    severity="medium",
                ),
                PitfallItem(
                    title="完整图分析流程依赖较重，Windows 上配置门槛偏高",
                    source="issue",
                    evidence="相比纯 REST API 异步采样，本地克隆与复杂环境依赖更容易劝退新手。",
                    severity="medium",
                ),
            ],
        ),
        RepoReport(
            full_name="arun-gupta/repo-pulse",
            url="https://github.com/arun-gupta/repo-pulse",
            stars=2,
            forks=110,
            language="TypeScript",
            license_spdx="Apache-2.0",
            last_pushed="2026-12-15T15:00:00Z",
            archived=False,
            summary="多维度量化评估并对比开源仓库健康度（活跃度、安全、文档与社区信号）。",
            architecture_style="Web Dashboard + GitHub Signal Scorer",
            strengths=[
                StrengthItem(
                    title="多维横向健康对比视图",
                    dimension="Comparison UX",
                    why_good="支持并排对比多个仓库的量化指标与短板预警，适合团队技术选型沟通。",
                    evidence_files=["README.md"],
                    reuse_difficulty="easy",
                ),
            ],
            pitfalls=[
                PitfallItem(
                    title="只评估外围元数据信号，不深入源码模块与设计哲学",
                    source="architecture",
                    evidence="能回答“谁更活跃”，但无法回答“该抄 A 的哪个文件、避开 B 的什么架构坑”。",
                    severity="high",
                ),
            ],
        ),
    ]

    license_audit = LicenseAudit.model_validate(
        audit_licenses({r.full_name: r.license_spdx for r in repos}, target_license="MIT")
    )

    dimensions = [
        "Multi-Repo Comparison",
        "Context Packing & Token Control",
        "Visualization & Shareability",
        "Zero-Install Windows UX",
        "License & Risk Guardrails",
    ]
    rows = [
        MatrixRow(
            dimension="Multi-Repo Comparison",
            winner="arun-gupta/repo-pulse",
            scores={
                "yamadashy/repomix": 3,
                "AsyncFuncAI/deepwiki-open": 4,
                "QuantaAlpha/RepoMaster": 6,
                "arun-gupta/repo-pulse": 9,
            },
            notes={
                "yamadashy/repomix": "专注单仓打包，不提供横评。",
                "AsyncFuncAI/deepwiki-open": "单仓 Wiki 问答为主。",
                "QuantaAlpha/RepoMaster": "可跨模块探索，但非选型对比视角。",
                "arun-gupta/repo-pulse": "原生支持多仓并排健康度评分。",
            },
        ),
        MatrixRow(
            dimension="Context Packing & Token Control",
            winner="yamadashy/repomix",
            scores={
                "yamadashy/repomix": 10,
                "AsyncFuncAI/deepwiki-open": 6,
                "QuantaAlpha/RepoMaster": 8,
                "arun-gupta/repo-pulse": 2,
            },
            notes={
                "yamadashy/repomix": "行业标杆级文件过滤与预算控制。",
                "AsyncFuncAI/deepwiki-open": "依赖 RAG 切片。",
                "QuantaAlpha/RepoMaster": "结构化层次剪枝出色。",
                "arun-gupta/repo-pulse": "不拉取源码正文。",
            },
        ),
        MatrixRow(
            dimension="Visualization & Shareability",
            winner="AsyncFuncAI/deepwiki-open",
            scores={
                "yamadashy/repomix": 5,
                "AsyncFuncAI/deepwiki-open": 9,
                "QuantaAlpha/RepoMaster": 5,
                "arun-gupta/repo-pulse": 8,
            },
            notes={
                "yamadashy/repomix": "纯文本输出适合模型，不适合人眼展示。",
                "AsyncFuncAI/deepwiki-open": "Mermaid 架构图与交互问答体验极佳。",
                "QuantaAlpha/RepoMaster": "偏 CLI 研究结果。",
                "arun-gupta/repo-pulse": "Web 仪表盘直观清晰。",
            },
        ),
        MatrixRow(
            dimension="Zero-Install Windows UX",
            winner="yamadashy/repomix",
            scores={
                "yamadashy/repomix": 9,
                "AsyncFuncAI/deepwiki-open": 5,
                "QuantaAlpha/RepoMaster": 5,
                "arun-gupta/repo-pulse": 7,
            },
            notes={
                "yamadashy/repomix": "一行 CLI 即可运行，跨平台极稳。",
                "AsyncFuncAI/deepwiki-open": "容器/前后端联调门槛稍高。",
                "QuantaAlpha/RepoMaster": "重环境依赖。",
                "arun-gupta/repo-pulse": "轻量 Web 友好。",
            },
        ),
        MatrixRow(
            dimension="License & Risk Guardrails",
            winner="arun-gupta/repo-pulse",
            scores={
                "yamadashy/repomix": 3,
                "AsyncFuncAI/deepwiki-open": 2,
                "QuantaAlpha/RepoMaster": 3,
                "arun-gupta/repo-pulse": 6,
            },
            notes={
                "yamadashy/repomix": "不做 SPDX 冲突判定。",
                "AsyncFuncAI/deepwiki-open": "无合规检查。",
                "QuantaAlpha/RepoMaster": "无协议红绿灯。",
                "arun-gupta/repo-pulse": "覆盖基础开源健康与安全信号，但仍缺配对合规审计。",
            },
        ),
    ]

    blueprint = FusionBlueprint(
        recommended_base_repo="greenfield",
        rationale=(
            "四个候选项目各握一块拼图，但没有一个同时打通「REST 零克隆采集 + SPDX 协议红绿灯 + "
            "两阶段拆解/融合 + 单文件可交互 HTML 工作台」。因此最适合用极简 Python CLI（MIT）轻量自研，"
            "吸收四家各自最强的设计哲学，并规避重容器和纯表面指标短板。"
        ),
        graft_plan=[
            GraftItem(
                id="graft-1",
                from_repo="yamadashy/repomix",
                module_name="Key-File Scoring & Character Budget Guard",
                what_to_adopt="借鉴其锁文件/二进制过滤与严格预算截断策略，用纯 Python 异步采集器保护 LLM 上下文。",
                reference_files=["README.md", "package.json"],
                graft_mode="design_inspiration",
                license_note="MIT 协议，保留致谢与思路来源即可。",
                default_selected=True,
            ),
            GraftItem(
                id="graft-2",
                from_repo="AsyncFuncAI/deepwiki-open",
                module_name="Mermaid Architecture & Multi-Provider Client",
                what_to_adopt="引入 Mermaid v12 自动架构图（附离线纯文本兜底）与零 SDK 多厂商 LLM 适配层。",
                reference_files=["README.md"],
                graft_mode="design_inspiration",
                license_note="MIT 协议，兼容直接借鉴。",
                default_selected=True,
            ),
            GraftItem(
                id="graft-3",
                from_repo="QuantaAlpha/RepoMaster",
                module_name="Two-Stage Dissect -> Synthesize Pipeline",
                what_to_adopt="先单仓并行拆解（含目录树与 Top Issues），再汇总做跨仓对齐与蓝图合成，大幅降低幻觉。",
                reference_files=["README.md"],
                graft_mode="design_inspiration",
                license_note="Apache-2.0 协议，如直接复用代码需保留 NOTICE；此处仅借鉴两阶段流程设计。",
                default_selected=True,
            ),
            GraftItem(
                id="graft-4",
                from_repo="arun-gupta/repo-pulse",
                module_name="Side-by-Side Matrix & Signal Badges",
                what_to_adopt="结合横向评分柱状图、归档红牌警告与 License 交通灯，让选型结论 3 秒可读。",
                reference_files=["README.md"],
                graft_mode="design_inspiration",
                license_note="MIT 协议，兼容直接借鉴。",
                default_selected=True,
            ),
        ],
        pitfalls_to_avoid=[
            PitfallToAvoid(
                from_repo="AsyncFuncAI/deepwiki-open",
                pitfall="前后端分离 + Docker 导致用户试用门槛高、Windows 易踩坑。",
                mitigation="输出 100% 自包含单文件 report.html，双击即可离线打开或直接托管 GitHub Pages。",
            ),
            PitfallToAvoid(
                from_repo="arun-gupta/repo-pulse",
                pitfall="仅对比 Star/活跃度等外围指标，忽略源码证据与真实 Issue 吐槽。",
                mitigation="强制 Stage 1 绑定真实 file paths 和 Top 15 高赞 Issues，拒绝无证据空话。",
            ),
            PitfallToAvoid(
                from_repo="QuantaAlpha/RepoMaster",
                pitfall="本地克隆与重依赖分析在 Windows 环境易失败。",
                mitigation="默认纯走 GitHub REST API (2026-03-10) 异步采集，无需本地 git clone。",
            ),
        ],
        tradeoffs=[
            TradeoffItem(
                conflict="轻量零克隆 REST 采集 (repomix/RepoGraft) vs 全量本地 AST 调用图分析 (RepoMaster)",
                recommendation="v0.1 优先保证 Windows 零门槛秒跑（REST API + 智能打分剪枝）；仅在 v0.2 按需叠加可选本地调用图插件。",
            ),
            TradeoffItem(
                conflict="单文件离线 HTML 工作台 vs 常驻 Web 服务端 (deepwiki-open)",
                recommendation="坚持单文件自包含 HTML 交付（天然适配 GitHub Pages Demo 与团队转发），把交互式 Graft Builder 内置到纯前端 Vanilla JS。",
            ),
        ],
        target_architecture_mermaid=(
            "flowchart LR\n"
            '  A["Repo URLs + Goal"] --> B["Async GitHub Collector (REST 2026-03-10)"]\n'
            '  B --> C["Deterministic License Matrix (SPDX)"]\n'
            '  B --> D["Stage 1: Parallel Dissect LLM"]\n'
            '  C --> E["Stage 2: Synthesize Blueprint LLM"]\n'
            '  D --> E\n'
            '  E --> F["Guardrails (Archived + Clean-Room)"]\n'
            '  F --> G["report.html + BLUEPRINT.md + fusion.json"]'
        ),
        next_step_spec_markdown=(
            "### 里程碑\n"
            "1. 运行 `uv run repograft demo --open` 体验离线交互工作台（零 API Key）。\n"
            "2. 配置任意一家 API Key（如 `DEEPSEEK_API_KEY` / `GEMINI_API_KEY` / `ARK_API_KEY` / `DASHSCOPE_API_KEY`）并可选设置 `GITHUB_TOKEN`。\n"
            "3. 执行真实自举分析：\n"
            "   `uv run repograft analyze yamadashy/repomix AsyncFuncAI/deepwiki-open QuantaAlpha/RepoMaster arun-gupta/repo-pulse --goal \"Build a lightweight Windows-friendly multi-repo fusion CLI\" --out ./demo_live --open`\n"
            "4. 在 `report.html` 的 Graft Builder 中勾选模块并一键复制定制 `SPEC.md` 交给 Coding Agent 实施。"
        ),
    )

    return FusionReport(
        meta=ReportMeta(
            tool=__tool_name__,
            version=__version__,
            generated_at=datetime(2026, 12, 29, 1, 30, 0, tzinfo=timezone.utc).isoformat(),
            goal="构建一个 Windows 友好、零克隆、能拆解多个开源项目并生成取长补短融合蓝图的工具（RepoGraft 自举案例）",
            model_used="offline-sample/dogfooding-v0.1",
        ),
        repos=repos,
        license_audit=license_audit,
        comparison_matrix=ComparisonMatrix(dimensions=dimensions, rows=rows),
        blueprint=blueprint,
    )


def _repo_from_bundle_entry(entry: dict[str, Any]) -> CollectedRepo:
    meta = entry.get("meta") if isinstance(entry.get("meta"), dict) else entry
    full_name = str(meta.get("full_name") or "unknown/repo")
    files = [
        CollectedFile(
            path=str(f.get("path", "")),
            content=str(f.get("content", "")),
            truncated=bool(f.get("truncated", False)),
        )
        for f in (entry.get("files") or [])
        if isinstance(f, dict)
    ]
    issues = [
        CollectedIssue(
            number=int(i.get("number", 0)),
            title=str(i.get("title", "")),
            state=str(i.get("state", "")),
            comments=int(i.get("comments", 0)),
            reactions_plus_one=int(i.get("reactions_plus_one", 0)),
            labels=[str(lbl) for lbl in (i.get("labels") or [])],
            url=str(i.get("url", "")),
            body_excerpt=str(i.get("body_excerpt", "")),
        )
        for i in (entry.get("issues") or [])
        if isinstance(i, dict)
    ]
    return CollectedRepo(
        full_name=full_name,
        url=str(meta.get("url") or f"https://github.com/{full_name}"),
        description=meta.get("description"),
        stars=int(meta.get("stars", 0)),
        forks=int(meta.get("forks", 0)),
        default_branch=str(meta.get("default_branch") or "main"),
        language=meta.get("language"),
        license_spdx=str(meta.get("license_spdx") or "UNKNOWN"),
        last_pushed=meta.get("last_pushed"),
        topics=[str(t) for t in (meta.get("topics") or [])],
        archived=bool(meta.get("archived", False)),
        files=files,
        issues=issues,
        tree_truncated=bool(meta.get("tree_truncated", False)),
        tree_paths=[str(p) for p in (entry.get("tree_paths") or [])],
    )


def build_agent_brief_markdown(collected_bundle: dict[str, Any]) -> str:
    """Build AGENT_BRIEF.md for zero-API-key AI workbench analysis."""
    goal = str(collected_bundle.get("goal") or "")
    target_license = normalize_spdx(str(collected_bundle.get("target_license") or "MIT"))
    output_language = str(collected_bundle.get("output_language") or "zh")
    collected_at = str(collected_bundle.get("collected_at") or "")
    out_dir = str(collected_bundle.get("out_dir") or "./repograft-work")
    repos_raw = list(collected_bundle.get("repos") or [])
    license_audit = collected_bundle.get("license_audit") or {}

    archived_names: list[str] = []
    for entry in repos_raw:
        if not isinstance(entry, dict):
            continue
        meta = entry.get("meta") if isinstance(entry.get("meta"), dict) else entry
        if meta.get("archived") is True:
            archived_names.append(str(meta.get("full_name") or "<unnamed>"))

    all_archived = bool(repos_raw) and len(archived_names) >= len(repos_raw)
    if archived_names:
        archived_block = (
            "- **Archived repositories detected**: "
            + ", ".join(f"`{name}`" for name in archived_names)
            + "\n"
            "- Stage 1 (`repos_dissection[*].pitfalls`) MUST flag each archived repo with `severity: \"high\"`.\n"
            "- **DO NOT** select any archived repo as `blueprint.recommended_base_repo`."
        )
        if all_archived:
            archived_block += "\n- **ALL candidates are archived**: `blueprint.recommended_base_repo` MUST be `\"greenfield\"`."
    else:
        archived_block = "- No archived repositories detected in metadata."

    schema_json = """{
  "model_used": "agent-workbench/<your-model-name>",
  "repos_dissection": [
    {
      "full_name": "owner/repo",
      "summary": "One-sentence positioning",
      "architecture_style": "e.g. CLI + Async Pipeline",
      "strengths": [
        {
          "title": "Strength title",
          "dimension": "Capability dimension",
          "why_good": "Why this design excels",
          "evidence_files": ["README.md", "src/example.py"],
          "reuse_difficulty": "easy | medium | hard"
        }
      ],
      "pitfalls": [
        {
          "title": "Pitfall title",
          "source": "issue | code | architecture",
          "evidence": "Real Issue #N + reactions/summary, or concrete code/arch limitation",
          "severity": "high | medium | low"
        }
      ]
    }
  ],
  "comparison_matrix": {
    "dimensions": ["5-7 goal-relevant evaluation dimensions"],
    "rows": [
      {
        "dimension": "Dimension name",
        "winner": "owner/repo",
        "scores": { "owner/repoA": 9, "owner/repoB": 6 },
        "notes": { "owner/repoA": "Concise rationale", "owner/repoB": "Concise rationale" }
      }
    ]
  },
  "blueprint": {
    "recommended_base_repo": "owner/repo or greenfield",
    "rationale": "Concise, concrete selection rationale",
    "graft_plan": [
      {
        "id": "graft-1",
        "from_repo": "owner/repo",
        "module_name": "Module or pattern to graft",
        "what_to_adopt": "Concrete capability/design to adopt",
        "reference_files": ["README.md"],
        "graft_mode": "code_reuse | design_inspiration | dependency",
        "license_note": "SPDX compliance guidance",
        "default_selected": true
      }
    ],
    "pitfalls_to_avoid": [
      {
        "from_repo": "owner/repo",
        "pitfall": "Pitfall to avoid",
        "mitigation": "Concrete mitigation in the fused design"
      }
    ],
    "tradeoffs": [
      {
        "conflict": "Mutually exclusive design choice between two repos",
        "recommendation": "Clear decision aligned with user goal"
      }
    ],
    "target_architecture_mermaid": "flowchart LR\\n  A[\\"Input\\"] --> B[\\"Output\\"]",
    "next_step_spec_markdown": "Actionable implementation spec (Markdown)"
  }
}"""

    lines = [
        "# RepoGraft Agent Brief (Zero-API-Key Workbench Mode)",
        "",
        f"> Collected at `{collected_at}` by **{__tool_name__} v{__version__}**.",
        "> Analyze the real collected data below using your AI workbench's built-in model (no LLM API key needed), "
        "and output a single JSON file `agent_draft.json` strictly matching the locked schema.",
        "",
        "## 1. Analysis Parameters",
        f"- **Goal**: {goal}",
        f"- **Target License**: `{target_license}`",
        f"- **Output Language**: `{output_language}` (`zh` = Simplified Chinese prose with English technical identifiers; `en` = idiomatic English; JSON keys & enums are ALWAYS English)",
        "",
        "## 2. Archived Repository Guardrails",
        archived_block,
        "",
        "## 3. Hard Anti-Hallucination & Compliance Rules",
        "1. **Evidence binding**: `evidence_files` and `reference_files` may ONLY cite real paths present in `tree_paths` or `files` below. Never invent filenames.",
        "2. **Real Issue pitfalls**: For `source=\"issue\"`, cite real Issue numbers, comments, and `+1` counts from `issues` below.",
        "3. **License compliance**: Cross-check `license_audit` below. For any repo with `red` / `clean_room_only` conflict relative to the target license, set `graft_mode` to `\"design_inspiration\"` and explicitly state clean-room rewrite only in `license_note`.",
        "4. **Anti-mashup tradeoffs**: Include at least 2 concrete, mutually exclusive `tradeoffs`.",
        "5. **Mermaid safety**: Use ONLY `flowchart LR` or `flowchart TD`. Wrap node labels containing parentheses, colons, slashes, or CJK punctuation in double quotes (e.g. `A[\"Collector (Async)\"]`). No HTML tags.",
        "6. **JSON output**: Output a valid JSON object matching the schema below (saving it as `agent_draft.json`).",
        "",
        "## 4. Deterministic License Audit (`license_audit.json`)",
        "```json",
        json.dumps(license_audit, ensure_ascii=False, indent=2),
        "```",
        "",
        "## 5. Locked Output Schema for `agent_draft.json`",
        "```json",
        schema_json,
        "```",
        "",
        "## 6. Collected Repository Evidence",
    ]

    for entry in repos_raw:
        if not isinstance(entry, dict):
            continue
        meta = entry.get("meta") if isinstance(entry.get("meta"), dict) else entry
        name = str(meta.get("full_name") or "unknown/repo")
        lines.extend(
            [
                "",
                f"### Repository: `{name}`",
                "```json",
                json.dumps(entry, ensure_ascii=False, indent=2),
                "```",
            ]
        )

    lines.extend(
        [
            "",
            "## 7. Next Command After Saving `agent_draft.json`",
            "```bash",
            f"repograft assemble {out_dir}/collected.json {out_dir}/agent_draft.json --out {out_dir} --open",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


async def collect_workspace(
    repo_refs: list[str],
    goal: str,
    *,
    github_token: str | None = None,
    target_license: str = "MIT",
    output_language: str = "zh",
    max_files: int = 12,
    max_chars_per_repo: int = 36000,
    out_dir: Path = Path("./repograft-work"),
    on_progress: ProgressCallback | None = None,
) -> tuple[dict[str, Any], dict[str, Path]]:
    """Collect real GitHub data + deterministic license audit with ZERO LLM API keys."""
    cleaned_goal = goal.strip()
    if not cleaned_goal:
        raise ValueError("goal must be a non-empty string.")
    if len(repo_refs) < 2 or len(repo_refs) > 6:
        raise ValueError("Please provide between 2 and 6 GitHub repositories to compare.")

    _notify(on_progress, f"Collecting metadata, source trees & top issues for {len(repo_refs)} repos...")
    collected = await collect_repos(
        repo_refs,
        token=github_token,
        max_files=max_files,
        max_chars_per_repo=max_chars_per_repo,
    )

    _notify(on_progress, "Auditing SPDX license compatibility...")
    norm_target = normalize_spdx(target_license)
    license_audit_dict = audit_licenses(
        {r.full_name: r.license_spdx for r in collected},
        target_license=norm_target,
        output_language=output_language,
    )

    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    bundle: dict[str, Any] = {
        "tool": __tool_name__,
        "version": __version__,
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "goal": cleaned_goal,
        "target_license": norm_target,
        "output_language": output_language,
        "out_dir": str(target_dir),
        "license_audit": license_audit_dict,
        "repos": [r.to_prompt_payload() for r in collected],
    }

    collected_path = target_dir / "collected.json"
    audit_path = target_dir / "license_audit.json"
    brief_path = target_dir / "AGENT_BRIEF.md"

    collected_path.write_text(
        json.dumps(bundle, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    audit_path.write_text(
        json.dumps(license_audit_dict, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    brief_path.write_text(build_agent_brief_markdown(bundle), encoding="utf-8")

    return bundle, {
        "collected_json": collected_path,
        "license_audit_json": audit_path,
        "agent_brief_md": brief_path,
    }


def assemble_from_draft(
    collected_bundle: dict[str, Any],
    draft_raw_text: str,
    *,
    model_label: str | None = None,
) -> FusionReport:
    """Assemble a validated, guardrailed FusionReport from a workbench AI's draft."""
    parsed = extract_json_object(draft_raw_text)
    raw_repos = list(collected_bundle.get("repos") or [])
    if not 2 <= len(raw_repos) <= 6:
        raise ValueError("collected_bundle 必须包含 2–6 个仓库")
    if not raw_repos:
        raise ValueError("collected_bundle contains no repositories under 'repos'.")
    collected = [_repo_from_bundle_entry(entry) for entry in raw_repos if isinstance(entry, dict)]
    if not collected:
        raise ValueError("collected_bundle contains no valid repository records.")
    names = [r.full_name.lower() for r in collected]
    if len(set(names)) != len(names):
        raise ValueError("collected_bundle contains duplicate repositories (case-insensitive).")

    goal = str(collected_bundle.get("goal") or "").strip()
    if not goal:
        meta_obj = parsed.get("meta") if isinstance(parsed.get("meta"), dict) else {}
        goal = str(meta_obj.get("goal") or "Fusion Blueprint").strip()
    target_license = normalize_spdx(str(collected_bundle.get("target_license") or "MIT"))
    output_language = str(collected_bundle.get("output_language") or "zh")

    recomputed_audit = audit_licenses({r.full_name: r.license_spdx for r in collected}, target_license=target_license)
    raw_audit = collected_bundle.get("license_audit")
    if isinstance(raw_audit, dict) and raw_audit != recomputed_audit:
        warnings.warn("collected license_audit 不可信，已按仓库许可证重算并覆盖", UserWarning)
    license_audit = LicenseAudit.model_validate(recomputed_audit)

    # Accept standard agent_draft.json ('repos_dissection') or full FusionReport JSON ('repos')
    raw_dissections = parsed.get("repos_dissection")
    if not isinstance(raw_dissections, list):
        raw_dissections = parsed.get("repos") if isinstance(parsed.get("repos"), list) else []

    by_exact: dict[str, dict[str, Any]] = {}
    by_lower: dict[str, dict[str, Any]] = {}
    for item in raw_dissections:
        if not isinstance(item, dict):
            continue
        name = str(item.get("full_name") or "").strip()
        if name:
            by_exact[name] = item
            by_lower[name.lower()] = item

    dissections: list[Stage1Dissection] = []
    for repo in collected:
        match = by_exact.get(repo.full_name) or by_lower.get(repo.full_name.lower())
        if match is not None:
            candidate = dict(match)
            candidate["full_name"] = repo.full_name
            dis = Stage1Dissection.model_validate(candidate)
        else:
            warnings.warn(f"仓库 {repo.full_name} 缺少 dissection，已使用空占位", UserWarning)
            dis = Stage1Dissection(full_name=repo.full_name)
        dissections.append(_ensure_archived_pitfall(repo, dis, output_language))

    # Reject invented evidence paths at the assembly boundary.
    for repo in collected:
        available = {f.path for f in repo.files} | set(repo.tree_paths)
        item = by_exact.get(repo.full_name) or by_lower.get(repo.full_name.lower()) or {}
        for strength in item.get("strengths", []) if isinstance(item, dict) else []:
            for path in strength.get("evidence_files", []) if isinstance(strength, dict) else []:
                if path not in available:
                    raise ValueError(f"evidence_files 引用了未采集路径 {repo.full_name}:{path}")
    blueprint_raw = parsed.get("blueprint") if isinstance(parsed.get("blueprint"), dict) else {}
    for graft in blueprint_raw.get("graft_plan", []):
        if not isinstance(graft, dict):
            continue
        source = str(graft.get("from_repo") or "")
        repo = next((r for r in collected if r.full_name.lower() == source.lower()), None)
        available = ({f.path for f in repo.files} | set(repo.tree_paths)) if repo else set()
        for path in graft.get("reference_files", []):
            if path not in available:
                raise ValueError(f"reference_files 引用了未采集路径 {source}:{path}")

    synthesis = Stage2Synthesis.model_validate(
        {
            "comparison_matrix": parsed.get("comparison_matrix"),
            "blueprint": parsed.get("blueprint"),
        }
    )
    synthesis = _apply_stage2_guardrails(synthesis, collected, target_license, output_language)

    repo_reports = [
        RepoReport(
            full_name=repo.full_name,
            url=repo.url,
            stars=repo.stars,
            forks=repo.forks,
            language=repo.language,
            license_spdx=normalize_spdx(repo.license_spdx),
            last_pushed=repo.last_pushed,
            archived=repo.archived,
            summary=dis.summary,
            architecture_style=dis.architecture_style,
            strengths=dis.strengths,
            pitfalls=dis.pitfalls,
            collected_file_count=len(repo.files),
            tree_truncated=repo.tree_truncated,
        )
        for repo, dis in zip(collected, dissections)
    ]

    parsed_meta = parsed.get("meta") if isinstance(parsed.get("meta"), dict) else {}
    resolved_model = (
        (model_label or "").strip()
        or str(parsed.get("model_used") or "").strip()
        or str(parsed_meta.get("model_used") or "").strip()
        or "agent-workbench/local"
    )
    return FusionReport(
        meta=ReportMeta(
            tool=__tool_name__,
            version=__version__,
            generated_at=datetime.now(timezone.utc).isoformat(),
            goal=goal,
            model_used=resolved_model,
        ),
        repos=repo_reports,
        license_audit=license_audit,
        comparison_matrix=synthesis.comparison_matrix,
        blueprint=synthesis.blueprint,
    )
