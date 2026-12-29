# RepoGraft 首发社区传播文案包（中文）

> **发布前确认清单**：
> 1. GitHub 仓库地址：`https://github.com/wuysg188-jpg/repograft`（已填入）；
> 2. GitHub Pages 在线 Demo：`https://wuysg188-jpg.github.io/repograft/`（开启 Pages 后生效）；
> 3. 安装命令统一用 `uvx --from git+https://github.com/wuysg188-jpg/repograft.git` 或 `npx skills add wuysg188-jpg/repograft -g -y`（尚未上 PyPI，不要写 pip install）；
> 4. 周刊投稿建议附 1 张 `report.html` 实际截图（本文档不放虚构图片链接）；
> 5. 各帖署名按社区账号习惯自行补充。
>
> 三篇文案均只描述 v0.1 已实现功能，未使用“最强 / 颠覆 / 神器”类广告词。

---

## 一、V2EX「分享创造」节点版

**标题**：RepoGraft：零 API Key 拆解多个开源仓库、生成融合蓝图的小工具，用 AI 工作台自举做出来的

**正文**：

各位好，做了个小工具 RepoGraft，解决一个我自己反复踩的坑：想在几个同类开源项目里选型、或者想“各家取一点”拼出自己的方案时，看 Star 和 README 基本不够用——仓库可能已经归档、许可证可能不兼容、真正的暗坑都埋在高赞 Issues 里。

它的流程是三步，全程可以 0 个 API Key：

```bash
repograft collect repoA repoB --goal "你的目标" --out ./work
# 免 clone，纯免费 GitHub REST API 采集目录树/核心源码/高赞 Issues，
# 产出 collected.json、license_audit.json、AGENT_BRIEF.md

# 把 AGENT_BRIEF.md 丢给你正在用的任意 AI 工作台
# （Antigravity / WorkBuddy / 豆包工作端 / Claude Code / Cursor / Codex），
# 让它读完写出 agent_draft.json，放回 ./work/

repograft assemble ./work/collected.json ./work/agent_draft.json --out ./out --open
# 确定性引擎合成：单文件交互 report.html + BLUEPRINT.md + fusion.json
```

两个我觉得值得说的设计：

1. **不买 Key、不绑厂商**。分析这一步直接交给你日常在用的 AI 工作台（BYOA），工具只负责采集和确定性合成。不想用工作台也有可选无头模式，纯 httpx 零厂商 SDK，支持 ollama 本地跑。
2. **合规排雷不靠模型自觉**。SPDX 许可证红绿灯、GPL 洁净室改写约束、已归档仓库禁止做底座，都是 assemble 里的确定性代码。第一批实测我拿它拆了做同类事情的四位同行（repomix、deepwiki-open、RepoMaster、repo-pulse），0 Key 直接抓出 RepoMaster 缺少标准 SPDX 许可证，自动给了 YELLOW 提醒。

说点诚实的局限：v0.1 采集源只有 GitHub；蓝图质量取决于你接力用的那个工作台模型；报告是单文件离线版，没有云端协作。

这个项目本身也是多个 AI 工作台协作写出来的——我定规格和验收，采集、分析、合成分工接力，所以干脆把“自举拆解同行”做成了第一个实测案例。

- 仓库：https://github.com/wuysg188-jpg/repograft
- 在线 Demo（GitHub Pages）：https://wuysg188-jpg.github.io/repograft/
- 本地先看一眼：`repograft demo --open`，1 秒开内置示例，不用任何 Key。

求拍砖：BYOA 三步流是否顺手、合规判定边界是否合理、交互报告还缺什么。翻车案例请直接发 Issues。

---

## 二、掘金 / 知乎深度介绍版

**标题**：为什么只看 Star 选型必踩坑：我做了一个零 API Key 的多仓拆解与融合蓝图工具

**正文**：

### 一个反复出现的选型事故

在几个同类开源项目里做选择，或者想“各家取一点”拼自己的方案，大多数人的路径是：搜一圈 → 看 Star → 翻 README → 拍板。这条路径至少有三个盲区：

- **Star 是历史累积量，不是维护状态**。高 Star 仓库可能早已 archived，安全补丁和依赖更新全部停摆；
- **许可证风险在复制代码那一刻才爆发**。GPL 传染性、缺少标准 SPDX 声明，README 里往往看不出来；
- **真实暗坑在 Issues 里**。内存泄漏、边界崩溃、维护者弃坑宣言，通常躺在高赞 Issue 而不是首页。

RepoGraft 就是冲着这三个盲区做的：输入候选仓库和你的目标，产出一份证据可追溯的横向对比 + 可执行的“取长补短”融合蓝图。下面讲四个设计决策。

### 决策一：证据采集与合规判定，都不交给 LLM

`repograft collect` 免 clone，纯免费调用 GitHub REST API（2026-03-10 版本），采集目录树、精选核心源码和 Top 15 高赞 Issues，落盘 `collected.json`；同时由确定性引擎产出 `license_audit.json`，按 SPDX 给每仓打红绿灯：

- **GREEN**：协议宽松、与目标兼容，可评估代码级复用；
- **YELLOW**：需要人工确认，例如缺少标准 SPDX 许可证声明；
- **RED / clean_room_only**：存在冲突或传染性风险，只允许 `design_inspiration`——借鉴设计思路做洁净室重写，禁止复制代码。

关键在于：这些判定是代码执行的，不是提示词请求的。LLM 可以被高 Star 带偏、可以忘记约束，确定性引擎不会。

### 决策二：已归档仓库排雷必须是硬拦截

提示词里写“不要推荐归档仓库”是不够的——模型偶尔就是会推荐。RepoGraft 在 `assemble` 阶段做确定性拦截：归档仓库不能成为 `recommended_base_repo`；如果全部候选都已归档，直接建议 `greenfield`（吸取各家精华轻量自研），而不是在一堆停止维护的代码里矮子拔将军。

### 决策三：BYOA，把模型选择权还给用户

工具不内置任何必须付费的模型调用。`collect` 产出一份 `AGENT_BRIEF.md`，你把它丢给正在用的任意 AI 工作台（Antigravity / WorkBuddy / 豆包工作端 / Claude Code / Cursor / Codex），让它读完写出 `agent_draft.json`，再交回 `repograft assemble` 合成。0 API Key，用你已有的订阅；想无头自动化，也有纯 httpx 的可选模式（deepseek / qwen / doubao / glm / kimi / gemini / openai / anthropic / ollama，零厂商 SDK，Ollama 本地同样零 Key）。

### 决策四：报告不是死文档——勾选即重写 SPEC.md

`assemble` 产出单文件 `report.html`，离线双击即开。融合蓝图里的每个嫁接项都带 `default_selected` 默认勾选；你在报告里勾选 / 取消嫁接项，实现规格书（`SPEC.md`）实时重写——取舍变了，交给 Coding Agent 的开工规格跟着变，而不是对着一份静态 Markdown 手动改。同时落盘 `BLUEPRINT.md` 与结构化 `fusion.json`，方便进版本库和二次加工。

### 自举实测：0 Key 抓出同行的合规盲区

第一批实测对象是做同类事情的四位同行：`yamadashy/repomix`、`AsyncFuncAI/deepwiki-open`、`QuantaAlpha/RepoMaster`、`arun-gupta/repo-pulse`。零 API Key 的工作台流实采四仓，确定性审计直接发现 RepoMaster 缺少标准 SPDX 许可证，自动触发 YELLOW 提醒。这类问题翻 README 很难发现，但会在你复制代码时变成真实风险。

### 局限与下一步

v0.1 采集源仅 GitHub；蓝图质量取决于接力工作台的能力；报告为单文件离线版。v0.2 规划：GitLab / Gitee 采集源、采集缓存与增量重采、融合方案模板库、报告分享快照导出（方向性规划，欢迎投票）。

- 仓库：https://github.com/wuysg188-jpg/repograft
- 在线 Demo：https://wuysg188-jpg.github.io/repograft/
- 30 秒验证：`uvx --from git+https://github.com/wuysg188-jpg/repograft.git repograft demo --open`（尚未上 PyPI，不要写 pip install）

如果你最近正在做开源选型，欢迎拿真实仓库跑一遍，把不同意见和翻车案例发到 Issues。

---

## 三、阮一峰《科技爱好者周刊》投稿 Issue 版（ruanyf/weekly/issues）

**Issue 标题**：【开源自荐】RepoGraft：零 API Key 拆解多个开源仓库，生成“取长补短”融合蓝图

**Issue 正文**：

项目链接：https://github.com/wuysg188-jpg/repograft
在线 Demo：https://wuysg188-jpg.github.io/repograft/

RepoGraft 是一个开源选型辅助工具：输入几个候选仓库和你的目标，免 clone 采集真实证据（目录树、核心源码、高赞 Issues、许可证），交给你正在用的任意 AI 工作台分析，再由确定性引擎合成可交互的融合蓝图报告。

核心亮点：

1. **零 API Key 三步流**：`collect` 纯免费 GitHub REST API 采集 → 任意 AI 工作台读 `AGENT_BRIEF.md` 写出分析草稿 → `assemble` 合成单文件交互报告（`report.html` + `BLUEPRINT.md` + `fusion.json`），不购买任何模型 API 即可跑通；
2. **合规排雷由确定性代码执行**：SPDX 许可证红绿灯、GPL 等冲突强制洁净室改写（只借鉴设计、不复制代码）、已归档仓库禁止作为方案底座；
3. **模型无关、Agent 生态原生**：可选无头模式纯 httpx 零厂商 SDK，支持 9 种 provider 与 Ollama 本地；自带遵循 agentskills.io 2026 开放标准的 `SKILL.md`。

推荐理由：选型与复用开源是开发者高频场景，但 Star 数看不出归档状态和许可证风险。本项目把这两类排雷做成确定性规则，且全流程零成本可复现（`repograft demo --open` 一条命令看产出）。作者用它实采 repomix、deepwiki-open、RepoMaster、repo-pulse 四个同类项目，零 Key 抓出其中一仓缺少标准 SPDX 许可证并自动给出 YELLOW 合规提醒，案例对读者有直接参考价值。

（发布前附 1 张 report.html 实际截图）
