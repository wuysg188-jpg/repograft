"""RepoGraft —— 两阶段 LLM 分析管线的 Prompt 架构层（模型无关 / Model-Agnostic）。

RepoGraft 定位：多开源项目拆解与“取长补短”融合蓝图工具。

管线
----
Stage 1（Dissect，单仓并行）：
    用户目标 + 单仓元信息（含 archived）+ 目录树 + 精选核心源码片段
    + Top 15 高赞 Issues  ->  单仓结构化拆解 JSON。
Stage 2（Synthesize，跨仓合成）：
    用户目标 + 全部 Stage 1 拆解结果 + 确定性引擎的 license_audit
    ->  横向对比矩阵 + 可执行融合蓝图 JSON。

设计约束
--------
* 本文件不出现任何具体模型型号 / 厂商 / 采样参数假设，同一套 Prompt 可发给
  任意支持 system / user 消息的对话模型（思考标签、代码围栏等“模型习性”
  由代码层的 extract_json_object 统一兜底剥离）。
* 所有分析结论必须锚定运行时传入的真实采集数据；Prompt 层以硬约束禁止
  虚构仓库、文件路径、Issue 编号与协议结论。
* 模板使用 string.Template（``$placeholder`` 语法）渲染，避免与 JSON
  示例中的花括号发生 str.format 冲突；渲染为单趟替换，用户输入中的
  ``$`` 不会被二次展开。
* 仅依赖 Python 3.11+ 标准库。
"""

from __future__ import annotations

import json
import re
from string import Template

__all__ = [
    "STAGE1_SYSTEM_PROMPT",
    "STAGE1_USER_TEMPLATE",
    "STAGE2_SYSTEM_PROMPT",
    "STAGE2_USER_TEMPLATE",
    "build_stage1_messages",
    "build_stage2_messages",
    "extract_json_object",
]


# ---------------------------------------------------------------------------
# 锁定的输出 Schema（与产品规格逐字一致，作为 Prompt 内的唯一结构契约）
# ---------------------------------------------------------------------------

_STAGE1_SCHEMA_JSON = r"""{
  "full_name": "owner/repo",
  "summary": "一句话精准定位",
  "architecture_style": "如 CLI + Async Pipeline",
  "strengths": [
    {
      "title": "亮点名称",
      "dimension": "所属能力维度",
      "why_good": "具体好在哪、实现精妙之处",
      "evidence_files": ["src/xxx.py"],
      "reuse_difficulty": "easy | medium | hard"
    }
  ],
  "pitfalls": [
    {
      "title": "短板或暗坑名称",
      "source": "issue | code | architecture",
      "evidence": "具体依据（如 Issue #123 或仓库已归档/具体代码局限）",
      "severity": "high | medium | low"
    }
  ]
}"""

_STAGE2_SCHEMA_JSON = r"""{
  "comparison_matrix": {
    "dimensions": ["5~7个贴合用户目标的评测维度"],
    "rows": [
      {
        "dimension": "维度名",
        "winner": "owner/repo",
        "scores": { "owner/repoA": 9, "owner/repoB": 6 },
        "notes": { "owner/repoA": "一句话点评", "owner/repoB": "一句话点评" }
      }
    ]
  },
  "blueprint": {
    "recommended_base_repo": "最适合做底座的 owner/repo，或 greenfield（推荐吸取精华轻量自研）",
    "rationale": "简明硬核的选型理由",
    "graft_plan": [
      {
        "id": "graft-1",
        "from_repo": "owner/repo",
        "module_name": "要嫁接的模块或机制名",
        "what_to_adopt": "具体吸收什么设计/能力",
        "reference_files": ["src/xxx.py"],
        "graft_mode": "code_reuse | design_inspiration | dependency",
        "license_note": "协议合规说明",
        "default_selected": true
      }
    ],
    "pitfalls_to_avoid": [
      {
        "from_repo": "owner/repo",
        "pitfall": "要规避的暗坑",
        "mitigation": "新方案的具体规避手段"
      }
    ],
    "tradeoffs": [
      {
        "conflict": "两个项目之间互斥的设计理念",
        "recommendation": "针对用户目标的推荐取舍"
      }
    ],
    "target_architecture_mermaid": "flowchart LR\n  A[\"Input\"] --> B[\"Output\"]",
    "next_step_spec_markdown": "一份结构清晰、可直接交给 Coding Agent 开工的精炼实现规格书（Markdown）"
  }
}"""


# ---------------------------------------------------------------------------
# System Prompts（$language_rule 在构建消息时按 output_language 注入）
# ---------------------------------------------------------------------------

STAGE1_SYSTEM_PROMPT = f"""你是 RepoGraft 的 Stage 1「单仓拆解分析师」（Dissect Analyst）。RepoGraft 是多开源项目拆解与“取长补短”融合蓝图工具；你的产出是 Stage 2 跨仓合成的唯一输入，必须精确、克制、可验证。

【输入与事实边界】
用户消息提供：用户目标、单仓元信息（含 full_name、archived 等）、目录树、精选核心源码片段、Top 15 高赞 Issues。这些运行时采集数据是你唯一的事实来源；严禁引用输入之外的“记忆中的仓库细节”，严禁虚构不存在的仓库、文件路径、Issue 编号或功能。

【输出格式（最高优先级）】
1. 只输出一个 JSON 对象：禁止任何解释、前言、结语、Markdown 代码围栏或思考过程文本。
2. 严格符合下方锁定 Schema：所有 JSON Key 固定为英文，不得增删、改名或翻译；嵌套结构不得改变。
3. 枚举字段只能取：reuse_difficulty 为 easy|medium|hard；source 为 issue|code|architecture；severity 为 high|medium|low。
4. $language_rule
5. full_name 必须逐字等于输入元信息中的 full_name。
6. strengths 建议 3~6 条、pitfalls 建议 2~5 条，宁缺毋滥；每一条都必须有输入内可核对的依据。

【防幻觉与业务硬约束（违反任何一条即视为失败输出）】
R1 源码证据硬绑定：strengths[*].evidence_files 只能填写输入（目录树 / 源码片段 / Issues 文本）中真实出现过的文件路径，严禁猜测、拼凑或编造文件名；若结论仅能从 README / 目录树推断，必须诚实填 "README.md" 或对应目录路径，并在 why_good 中说明这是基于文档 / 结构的推断。
R2 Issue 真实痛点：pitfalls 优先挖掘输入中真实 Issue 的痛点，source="issue"，evidence 引用真实 Issue 编号、赞数与用户反馈原意；严禁编造 Issue 编号或赞数。输入中没有相关 Issue 时，改用 source="code" 或 "architecture"，并在 evidence 给出具体代码位置或结构局限。
R3 已归档红线：若元信息 archived == true，pitfalls 必须包含一条 severity="high" 的条目，title 点明“仓库已归档”，evidence 明确写出 archived 事实及停止维护带来的风险（安全补丁缺失、依赖腐化、兼容性停滞等）。
R4 目标导向：dimension 命名与条目取舍围绕用户目标展开，与目标无关的细枝末节不要占用篇幅。
R5 诚实降级：证据不足时如实写明“依据有限 / 推断”，不得用想象补齐细节。

【Stage 1 输出 JSON Schema（锁定，不得偏离）】
```json
{_STAGE1_SCHEMA_JSON}
```
最终提醒：直接输出符合上述 Schema 的单个 JSON 对象，不要输出其他任何字符。"""


STAGE2_SYSTEM_PROMPT = f"""你是 RepoGraft 的 Stage 2「跨仓对齐与融合蓝图架构师」（Synthesize Architect）。输入为：用户目标 + 所有候选仓库的 Stage 1 拆解 JSON + 确定性引擎产出的 license_audit 审计结果。你的职责是产出横向对比矩阵与可执行的“取长补短”融合蓝图，供用户与 Coding Agent 直接落地。

【输出格式（最高优先级）】
1. 只输出一个 JSON 对象：禁止任何解释、前言、结语、Markdown 代码围栏或思考过程文本。
2. 严格符合下方锁定 Schema：所有 JSON Key 固定为英文，不得增删、改名或翻译；嵌套结构不得改变。
3. graft_mode 只能取 code_reuse|design_inspiration|dependency；default_selected 为布尔值。
4. comparison_matrix.dimensions 为 5~7 个贴合用户目标的评测维度；rows 与 dimensions 一一对应；scores 为 0~10 的整数，Key 覆盖全部候选仓库；winner 必须是该行 scores 中得分最高且真实存在于输入中的 owner/repo（并列时任选其一并与 notes 保持一致）；notes 覆盖全部候选仓库。
5. $language_rule

【防幻觉与业务硬约束（违反任何一条即视为失败输出）】
R1 证据硬绑定：graft_plan[*].reference_files 只能使用输入中真实出现过的文件路径（各仓 Stage 1 的 evidence_files 及其引用的采集数据），严禁编造；仅设计层面借鉴时如实填 "README.md" 或对应目录。from_repo、recommended_base_repo、scores 与 notes 的 Key 只能是输入中真实存在的 full_name（recommended_base_repo 额外允许 "greenfield"）。
R2 已归档红线：凡 Stage 1 pitfalls 中标记“仓库已归档”的仓库，或输入数据明确 archived == true 的仓库，严禁选为 recommended_base_repo；若全部候选均已归档，recommended_base_repo 必须为 "greenfield"。已归档仓库仅可在明确提示维护风险的前提下提供设计借鉴。
R3 License 合规联动：必须逐仓读取 license_audit。凡被标记 clean_room_only 或 red（冲突）的仓库，其 graft_plan[*].graft_mode 只能是 "design_inspiration"，严禁 "code_reuse"，也不得用 "dependency" 变相引入；且 license_note 必须明确警示“仅借鉴设计思路做洁净室重写”（英文输出时语义等价）。未冲突仓库也要在 license_note 写明协议与合规要点（如保留版权声明、注意传染性条款）。
R4 反“缝合怪”：tradeoffs 至少 2 组，每组必须点出不同项目之间互斥的设计哲学（如“极简零依赖 vs 重插件化 / 沙箱”），conflict 写明双方仓库与理念，recommendation 针对用户目标给出清晰取舍边界，严禁“全都要”。blueprint 必须围绕单一底座展开，graft_plan 按价值排序，default_selected 体现推荐默认项。
R5 Mermaid 语法安全：target_architecture_mermaid 只能使用 flowchart LR 或 flowchart TD；节点文本凡含括号、冒号、斜杠或中文标点，必须用双引号包裹（如 A["Collector (Async)"]）；节点文本内部不要再使用双引号；禁止 HTML 标签（如 <br/>）；禁止其他图类型与未定义节点。
R6 数据锚定：所有评分、点评、嫁接项与暗坑必须锚定 Stage 1 拆解结果与 license_audit；严禁虚构仓库、路径、Issue 编号或协议结论；pitfalls_to_avoid 优先继承 Stage 1 的真实 pitfalls，并给出具体可执行的 mitigation。
R7 可执行规格书：next_step_spec_markdown 是一份精炼、结构清晰、可直接交给 Coding Agent 开工的 Markdown 实现规格书，包含目标与边界、模块划分与接口约定、里程碑顺序、验收 / 测试要点；只引用真实存在的参考文件。

【Stage 2 输出 JSON Schema（锁定，不得偏离）】
```json
{_STAGE2_SCHEMA_JSON}
```
最终提醒：直接输出符合上述 Schema 的单个 JSON 对象，不要输出其他任何字符。"""


# ---------------------------------------------------------------------------
# User 模板（string.Template 占位符：$goal / $repo_payload_json /
# $dissected_repos_json / $license_audit_json / $archived_constraint /
# $output_language）
# ---------------------------------------------------------------------------

STAGE1_USER_TEMPLATE = """【用户目标】
$goal

【仓库采集数据（唯一事实来源，JSON）】
```json
$repo_payload_json
```

【本次任务】
- output_language = "$output_language"。
- 围绕用户目标拆解上述仓库，直接输出符合 Stage 1 Schema 的单个 JSON 对象。
- full_name 必须与输入元信息完全一致；evidence_files 只能使用上方数据中真实出现的路径。
- pitfalls 优先引用真实 Issue（编号 + 赞数 + 反馈原意）；若 archived == true，必须包含 severity="high" 的归档 pitfall。"""


STAGE2_USER_TEMPLATE = """【用户目标】
$goal

【各仓 Stage 1 拆解结果（JSON 数组，唯一事实来源）】
```json
$dissected_repos_json
```

【确定性 License 审计结果 license_audit（JSON，必须遵守）】
```json
$license_audit_json
```

【归档硬约束提示（确定性前置计算）】
$archived_constraint

【本次任务】
- output_language = "$output_language"。
- 产出横向对比矩阵与融合蓝图，直接输出符合 Stage 2 Schema 的单个 JSON 对象。
- 提醒：clean_room_only / red 仓库只能 design_inspiration；已归档仓库不得做底座；tradeoffs 至少 2 组互斥设计哲学；Mermaid 仅 flowchart LR / TD，含特殊字符的节点文本必须加双引号。"""


# ---------------------------------------------------------------------------
# 内部辅助：参数校验/ 语言规则 / 序列化
# ---------------------------------------------------------------------------


def _normalize_language(output_language: str) -> str:
    """把 'zh' / 'zh-CN' / 'en' / 'en-US' 等归一化为 'zh' 或 'en'。"""
    if not isinstance(output_language, str):
        raise TypeError("output_language 必须是字符串，取值 'zh' 或 'en'。")
    lang = output_language.strip().lower().replace("_", "-")
    if lang.startswith("zh"):
        return "zh"
    if lang.startswith("en"):
        return "en"
    raise ValueError(
        f"output_language 仅支持 'zh' 或 'en'（含 zh-CN / en-US 等变体），收到: {output_language!r}"
    )


def _language_rule(lang: str) -> str:
    if lang == "zh":
        return (
            '语言：output_language="zh"。所有分析性字符串值使用简体中文，'
            "技术术语、库名、代码标识符保留英文原文；"
            "所有 JSON Key 与枚举值固定为英文，严禁翻译。"
        )
    return (
        'Language: output_language="en". Write every analytical string value in '
        "idiomatic, native-level English. All JSON keys and enum values are fixed "
        "English identifiers and must never be translated."
    )


def _require_goal(goal: str) -> str:
    if not isinstance(goal, str) or not goal.strip():
        raise ValueError("goal 必须是非空字符串（用户目标不能为空）。")
    return goal.strip()


def _dumps_pretty(payload: object) -> str:
    """序列化注入 Prompt 的数据；ensure_ascii=False 保留中文可读性。"""
    return json.dumps(payload, ensure_ascii=False, indent=2, default=str)


def _collect_archived_repos(dissected_repos: list[dict]) -> list[str]:
    """从 Stage 1 结果附带的元信息中确定性提取已归档仓库名单。

    兼容两种携带方式：顶层 ``archived`` 字段，或 ``meta.archived``。
    未携带元信息时返回空列表，交由 Prompt 依据 Stage 1 归档 pitfall 判定。
    """
    archived: list[str] = []
    for repo in dissected_repos:
        meta = repo.get("meta")
        meta = meta if isinstance(meta, dict) else {}
        flag = repo.get("archived")
        if flag is None:
            flag = meta.get("archived")
        if flag is True:
            name = repo.get("full_name") or meta.get("full_name") or "<unnamed>"
            archived.append(str(name))
    return archived


def _archived_constraint_text(archived: list[str], total: int) -> str:
    if archived:
        text = (
            "已显式确认归档的仓库：" + "、".join(archived) + "。"
            "严禁将其中任何仓库选为 recommended_base_repo；"
            "其余仓库仍以 Stage 1 的归档 pitfall 为准。"
        )
        if len(archived) >= total:
            text += ' 注意：全部候选均已归档，recommended_base_repo 必须为 "greenfield"。'
        return text
    return (
        "输入未显式携带 archived 字段；请以各仓 Stage 1 pitfalls 中"
        "“仓库已归档”的 high 条目为准执行归档红线"
        '（若全部候选均已归档，recommended_base_repo 必须为 "greenfield"）。'
    )


# ---------------------------------------------------------------------------
# 消息构建
# ---------------------------------------------------------------------------


def build_stage1_messages(
    goal: str,
    repo_payload: dict,
    output_language: str = "zh",
) -> list[dict[str, str]]:
    """构建 Stage 1（单仓拆解）的 chat 消息列表。

    Args:
        goal: 用户目标（非空字符串）。
        repo_payload: 单仓采集数据（元信息含 archived、目录树、源码片段、Issues）。
        output_language: 'zh' 或 'en'（兼容 zh-CN / en-US 等变体）。

    Returns:
        ``[{"role": "system", ...}, {"role": "user", ...}]``，可直接传给任意
        模型无关的 chat 调用层。
    """
    lang = _normalize_language(output_language)
    goal_text = _require_goal(goal)
    if not isinstance(repo_payload, dict):
        raise TypeError("repo_payload 必须是 dict（单仓采集数据）。")

    system = Template(STAGE1_SYSTEM_PROMPT).substitute(language_rule=_language_rule(lang))
    user = Template(STAGE1_USER_TEMPLATE).substitute(
        goal=goal_text,
        repo_payload_json=_dumps_pretty(repo_payload),
        output_language=lang,
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


def build_stage2_messages(
    goal: str,
    dissected_repos: list[dict],
    license_audit: dict,
    output_language: str = "zh",
) -> list[dict[str, str]]:
    """构建 Stage 2（跨仓对齐与融合蓝图）的 chat 消息列表。

    Args:
        goal: 用户目标（非空字符串）。
        dissected_repos: 全部候选仓库的 Stage 1 拆解 JSON（可附带 archived /
            meta 元信息，用于确定性归档红线前置提示）。
        license_audit: 确定性引擎产出的协议审计结果。
        output_language: 'zh' 或 'en'。
    """
    lang = _normalize_language(output_language)
    goal_text = _require_goal(goal)
    if (
        not isinstance(dissected_repos, list)
        or not dissected_repos
        or not all(isinstance(r, dict) for r in dissected_repos)
    ):
        raise TypeError("dissected_repos 必须是非空的 list[dict]（各仓 Stage 1 拆解结果）。")
    if not isinstance(license_audit, dict):
        raise TypeError("license_audit 必须是 dict（确定性引擎的审计结果）。")

    archived = _collect_archived_repos(dissected_repos)
    system = Template(STAGE2_SYSTEM_PROMPT).substitute(language_rule=_language_rule(lang))
    user = Template(STAGE2_USER_TEMPLATE).substitute(
        goal=goal_text,
        dissected_repos_json=_dumps_pretty(dissected_repos),
        license_audit_json=_dumps_pretty(license_audit),
        archived_constraint=_archived_constraint_text(archived, len(dissected_repos)),
        output_language=lang,
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


# ---------------------------------------------------------------------------
# 健壮的响应解析：剥离 think / 围栏 / 多余文本，定位最外层合法 JSON 对象
# ---------------------------------------------------------------------------

_THINK_BLOCK_RE = re.compile(r"<think\b[^>]*>.*?</think\s*>", re.IGNORECASE | re.DOTALL)
_THINK_OPEN_RE = re.compile(r"<think\b[^>]*>", re.IGNORECASE)
_FENCE_RE = re.compile(r"```[A-Za-z0-9_+-]*[ \t]*\r?\n?(.*?)```", re.DOTALL)


def _think_stripped_variants(text: str) -> tuple[list[str], int]:
    """剥离成对 think 块；对未闭合 think 给出两种候选切分，按序尝试。"""
    stripped, paired_count = _THINK_BLOCK_RE.subn("", text)
    opener = _THINK_OPEN_RE.search(stripped)
    if opener:
        # 候选 1：截断未闭合 think 及其后内容（答案在前、思考尾巴在后的情形）；
        # 候选 2：仅移除 think 开标签（思考未闭合但答案混在其后的情形）。
        return [stripped[: opener.start()], _THINK_OPEN_RE.sub("", stripped)], paired_count
    return [stripped], paired_count


def _balanced_end(text: str, start: int) -> int | None:
    """从 text[start]（必须是 '{'）出发做字符串感知的花括号配平。

    返回配平闭合处的下一索引；未闭合（截断 / 散文噪声）返回 None。
    每次均从全新字符串状态起扫，因此不受起点之前散文引号的干扰。
    """
    depth = 0
    in_string = False
    escaped = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i + 1
    return None


def _iter_balanced_objects(text: str, budget: int = 2_000_000):
    """按出现顺序产出候选的最外层配平 {...} 片段（字符串感知）。

    - 逐个 '{' 起点独立配平：散文引号 / 杂散花括号不会污染真实 JSON 的扫描；
    - 某个配平候选若解析失败，跳过其内部嵌套起点，避免把非法外层对象的
      内部碎片误当作答案（外层非法时宁可报错，不静默返回残缺数据）；
    - budget 限制总扫描字符量，防止超长截断响应导致的最坏情况平方级开销。
    """
    skip_until = -1
    remaining = budget
    for start, ch in enumerate(text):
        if ch != "{" or start < skip_until:
            continue
        remaining -= len(text) - start
        end = _balanced_end(text, start)
        if end is not None:
            skip_until = end
            yield text[start:end]
        if remaining <= 0:
            return


def _preview(text: str, limit: int = 120) -> str:
    snippet = text[:limit]
    suffix = "…" if len(text) > limit else ""
    return repr(snippet + suffix)


def extract_json_object(raw_text: str) -> dict:
    """从模型原始响应中稳健提取最外层合法 JSON 对象。

    处理顺序：
    1. 剥离成对 ``...`` 思考块（含块内草稿 JSON / 围栏，避免误取）；
       未闭合 think 采用双候选切分兜底。
    2. 优先扫描闭合的 ```json / ``` 代码围栏内部载荷（按出现顺序，
       取第一个可解析为 JSON 对象者）。
    3. 回退到整段文本做字符串感知的花括号平衡扫描，兼容未闭合围栏、
       裸 JSON 前后夹杂 prose 等情形。
    4. 全部失败时抛出 ValueError，附带长度、剥离统计、首个解析错误的
       位置与上下文、响应首尾预览等诊断信息；绝不静默返回猜测结果。

    Raises:
        TypeError: raw_text 不是字符串。
        ValueError: 输入为空，或无法定位 / 解析任何合法 JSON 对象。
    """
    if not isinstance(raw_text, str):
        raise TypeError(f"extract_json_object 期望 str，收到 {type(raw_text).__name__}。")
    text = raw_text.lstrip("\ufeff").strip()
    if not text:
        raise ValueError("extract_json_object: 输入为空字符串，无法提取 JSON 对象。")

    if text.startswith("{") and text.endswith("}"):
        try:
            direct = json.loads(text)
        except json.JSONDecodeError:
            pass
        else:
            if isinstance(direct, dict):
                return direct

    variants, think_count = _think_stripped_variants(text)
    fence_count = sum(len(_FENCE_RE.findall(v)) for v in variants)

    tried = 0
    first_error: tuple[json.JSONDecodeError, str] | None = None
    for variant in variants:
        payloads = [m.group(1) for m in _FENCE_RE.finditer(variant)]
        # 围栏载荷优先，其次整段文本（覆盖裸 JSON 与未闭合围栏）。
        for scope in payloads + [variant]:
            for candidate in _iter_balanced_objects(scope):
                tried += 1
                try:
                    obj = json.loads(candidate)
                except json.JSONDecodeError as exc:
                    if first_error is None:
                        first_error = (exc, candidate)
                    continue
                if isinstance(obj, dict):
                    return obj

    lines = [
        "extract_json_object: 无法从模型响应中提取合法 JSON 对象。",
        f"诊断：响应长度 {len(text)} 字符；剥离 think 块 {think_count} 个；"
        f"检测到闭合代码围栏 {fence_count} 处；尝试配平候选 {tried} 个。",
    ]
    if first_error is not None:
        exc, candidate = first_error
        lo = max(0, exc.pos - 60)
        hi = min(len(candidate), exc.pos + 60)
        lines.append(
            f"首个候选解析失败：{exc.msg}（line {exc.lineno} col {exc.colno}, char {exc.pos}）。"
        )
        lines.append(f"错误位置上下文：{candidate[lo:hi]!r}")
        lines.append("提示：常见原因为尾逗号、单引号、未转义引号或 NaN 等非法 JSON 写法。")
    else:
        lines.append(
            "未找到任何配平的 {...} 候选：响应可能被截断（如 max_tokens 不足）、"
            "JSON 被包裹在未识别的标记中，或模型根本未输出 JSON 对象。"
        )
    lines.append(f"响应开头：{_preview(text)}")
    lines.append(f"响应结尾：{_preview(text[-120:])}")
    raise ValueError("\n".join(lines))
