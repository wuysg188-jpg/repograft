# RepoGraft

> **取各家之长，嫁接出最优解（Take the best. Graft the rest.）**

[English](README.md) | [简体中文](README_ZH.md)

一次跑 4 个以上仓库建议配置免费的 `GITHUB_TOKEN`，因为 GitHub 匿名 API 限额为每小时 60 次。

RepoGraft 是一个多开源项目拆解与融合蓝图工具。输入 2–6 个候选仓库和你的目标，它免 clone 采集真实证据（目录树、核心源码、高赞 Issues、许可证），交给你正在用的任意 AI 工作台分析，再由确定性引擎合成一份可交互的“取长补短”融合蓝图——全程可以 **0 个 API Key**。

`Python 3.11+` · `零厂商 SDK` · `单文件离线报告` · `自带标准 Agent Skill`

**[▶ 在线 Demo（GitHub Pages）](https://wuysg188-jpg.github.io/repograft/)** · [Showcase 01：仓库智能工具横评](https://wuysg188-jpg.github.io/repograft/demos/01-repo-intelligence/) · [Showcase 02：AI 编程工具横评（英文）](https://wuysg188-jpg.github.io/repograft/demos/02-coding-agents/)（03–05 规划中，欢迎开 demo-request Issue 投票）

## 为什么需要它

选型和复用开源项目时，常见的做法与翻车姿势：

| 常见做法 | 典型翻车 | RepoGraft 的做法 |
| --- | --- | --- |
| 只看 Star 数和 README | 高 Star 仓库可能已归档、协议不兼容 | 实采元信息 + Top Issues；已归档仓库确定性拦截，禁止做底座 |
| 手动 clone 逐仓读码 | 几小时起步，核心代码看不完 | 免 clone，纯 GitHub REST API 采集目录树 + 精选源码 + 高赞 Issues |
| 直接问 LLM “A 和 B 哪个好” | 编造文件名、虚构 Issue 编号 | 证据硬绑定真实路径；分析只基于采集数据 |
| 看对眼就复制代码缝合 | GPL 传染、许可证冲突 | SPDX 红绿灯审计；冲突仓库强制洁净室改写（只借鉴设计） |
| 买 API Key 跑分析 | 花钱且绑定单一厂商 | BYOA 工作台流 0 Key；可选纯 httpx 多 provider / Ollama 本地 |

## 五大核心亮点

### 1. 零 API Key，工作台原生（BYOA）

不要求你购买任何模型 API。`collect` 产出 `AGENT_BRIEF.md`，丢给你日常在用的任意 AI 工作台（Antigravity / WorkBuddy / 豆包工作端 / Claude Code / Cursor / Codex），让它读完写出 `agent_draft.json`，再交回 `assemble` 合成。模型选择权在你手里，工具只做采集与确定性合成。

### 2. 合规与排雷是确定性代码，不是模型自觉

`license_audit.json` 按 SPDX 给每个仓库打红绿灯（GREEN / YELLOW / RED）；RED 或 `clean_room_only` 的仓库只允许 `design_inspiration`（借鉴设计思路做洁净室重写），GPL 等冲突场景由 `assemble` 强制约束。已归档仓库在 `assemble` 阶段被硬拦截，不能成为 `recommended_base_repo`；全部候选均归档时直接建议 `greenfield` 轻量自研。这些判定不经过 LLM，不会因模型“心情”而漂移。

### 3. 免 clone 采集，证据可追溯

纯免费调用 GitHub REST API（`2026-03-10` 版本），无需本地 `git clone`、不下载整仓。输出 `collected.json`（目录树、精选核心源码、Top 15 高赞 Issues）与 `license_audit.json`，后续所有分析结论都必须锚定这些真实证据。

### 4. 单文件交互工作台，勾选即重写规格书

`assemble` 生成单文件 `report.html`：离线双击即开，含横向对比矩阵、动效展示与一键 **中文 / EN** 界面切换（按报告语言自动识别默认语言）。在报告里勾选 / 取消嫁接项，实现规格书（`SPEC.md`）实时重写，直接交给 Coding Agent 开工；同时落盘 `BLUEPRINT.md`（融合蓝图）与 `fusion.json`（结构化融合方案）。

### 5. 模型无关，Agent 生态原生

可选无头模式纯 `httpx` 实现，零厂商 SDK，内置 2026-12 最新模型预设，覆盖 deepseek / qwen / doubao / glm / kimi / gemini / openai / anthropic / ollama。自带 `skills/repograft/SKILL.md`，遵循 `agentskills.io` 2026 开放标准，支持该标准的 Agent 可直接加载执行。

## 30 秒上手

### 方式一：工作台一键安装 Skill，说话就能用（推荐，类 ponytail 体验）

装一次之后，**不用再敲命令行、不用手动拖文件**，直接在 AI 工作台对话框里说人话即可：

```bash
# 通用安装（支持 Antigravity / Cursor / WorkBuddy / OpenCode / Claude Code / Codex 等 20+ 工具）
npx skills add wuysg188-jpg/repograft -g -y
```

原生插件安装（可选）：
- **Claude Code**：依次发送 `/plugin marketplace add wuysg188-jpg/repograft` 和 `/plugin install repograft@repograft`
- **Codex CLI / Desktop**：
  ```bash
  codex plugin marketplace add wuysg188-jpg/repograft
  codex plugin add repograft@repograft
  ```

装完直接在工作台里说：
> 「用 repograft 拆解对比 `yamadashy/repomix` 和 `AsyncFuncAI/deepwiki-open`，帮我取长补短。」

AI 会自动通过自带零依赖启动器 `skills/repograft/scripts/repograft_run.py`（优先调用本机 `repograft`，未装则自动 `uvx` 拉取）完成采集 → 读取证据分析 → 写入草稿 → 确定性合规合成 → **自动弹出双语交互工作台 `report.html`**，全程零 API Key、零命令行来回切换。

### 方式二：1 秒离线 Demo / 手动 CLI 安装（Python 3.11+）

```bash
# 免安装直接预览内置示例（推荐）
uvx --from git+https://github.com/wuysg188-jpg/repograft.git repograft demo --open

# 或全局安装 CLI
uv tool install git+https://github.com/wuysg188-jpg/repograft.git
# 或从源码安装
git clone https://github.com/wuysg188-jpg/repograft.git
cd repograft
pip install -e .
```

### 方式三：手动 BYOA 三步流（适合自定义脚本 / 工作台）

```bash
# 1) 免 clone 采集：纯免费 GitHub REST API，无需 git clone
repograft collect yamadashy/repomix AsyncFuncAI/deepwiki-open \
  --goal "把代码仓库打包喂给 LLM 并生成知识库" --out ./work
# 产出 ./work/collected.json、license_audit.json、AGENT_BRIEF.md
```

2）把 `./work/AGENT_BRIEF.md` 丢给任意 AI 工作台（Antigravity / WorkBuddy / 豆包工作端 / Claude Code / Cursor / Codex），让它读完后写出 `agent_draft.json`，放回 `./work/`。这一步 0 API Key。

```bash
# 3) 确定性合成：防归档拦截 + GPL 洁净室改写，生成单文件交互工作台
repograft assemble ./work/collected.json ./work/agent_draft.json --out ./out --open
# 产出 ./out/report.html + BLUEPRINT.md + fusion.json
```

### 方式四：无头 API / Ollama（可选）

```bash
repograft providers    # 查看内置 2026-12 模型预设
repograft analyze yamadashy/repomix AsyncFuncAI/deepwiki-open \
  --goal "把代码仓库打包喂给 LLM 并生成知识库" --provider ollama
```

`--provider` 支持 `deepseek|qwen|doubao|glm|kimi|gemini|openai|anthropic|ollama`。纯 `httpx` 零厂商 SDK；API 模式需自备对应 Key，Ollama 走本地模型、同样零 Key。

## 架构一览

```mermaid
flowchart LR
    GH["GitHub REST API (2026-03-10, 免 clone)"] --> COLLECT["repograft collect"]
    COLLECT --> C1["collected.json (目录树 / 源码 / Issues)"]
    COLLECT --> C2["license_audit.json (SPDX 红绿灯)"]
    COLLECT --> C3["AGENT_BRIEF.md"]
    C3 --> AGENT["任意 AI 工作台 (BYOA, 0 API Key)"]
    AGENT --> DRAFT["agent_draft.json"]
    C1 --> ASSEMBLE["repograft assemble (确定性合规引擎)"]
    C2 --> ASSEMBLE
    DRAFT --> ASSEMBLE
    ASSEMBLE --> R1["report.html (交互工作台, 勾选重写 SPEC.md)"]
    ASSEMBLE --> R2["BLUEPRINT.md"]
    ASSEMBLE --> R3["fusion.json"]
```

## 内置 Agent Skill

仓库自带 `skills/repograft/SKILL.md`，遵循 `agentskills.io` 2026 开放标准：

- 支持该标准的 Agent（如 Claude Code、Cursor、Codex、豆包工作端等）可直接加载这份 Skill，用自然语言驱动完整的 collect → 分析 → assemble 流程；
- 不支持 Skill 标准的工作台，也可以直接让它阅读 `SKILL.md` 与 `AGENT_BRIEF.md` 后按流程接力——这正是 BYOA 模式的设计前提。

## 真实自举发现

RepoGraft 的第一批实测对象，就是做同类事情的四位“同行”：`yamadashy/repomix`、`AsyncFuncAI/deepwiki-open`、`QuantaAlpha/RepoMaster`、`arun-gupta/repo-pulse`。

在 **0 API Key** 的工作台流下实采四仓，确定性审计直接抓出 `RepoMaster` 缺少标准 SPDX 许可证，自动触发 `YELLOW` 合规提醒——这类问题靠翻 README 和 Star 数很难发现，而它会在你复制代码的那一刻变成真实风险。

## v0.2 路线图

以下为方向性规划（非已实现功能），优先级欢迎在 Issues 里投票拍砖：

- GitLab / Gitee 采集源（当前仅 GitHub）；
- 采集缓存与增量重采，目标不变时复用证据；
- 常见架构组合的融合方案模板库；
- `report.html` 分享快照 / PDF 导出；
- 更多工作台的 `AGENT_BRIEF` 适配示例与提示词打磨。

## 反馈

用真实仓库跑一遍，把翻车案例和不同意见发到 [Issues](https://github.com/wuysg188-jpg/repograft/issues)。选型工具最怕自嗨，欢迎拍砖。
