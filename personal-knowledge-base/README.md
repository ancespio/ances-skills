# Personal Knowledge Base

一个用于创建、使用和维护个人知识库或 LLM Wiki 的 Codex skill。思路来自于https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f

它不把知识库做成一次性的问答缓存，而是维护一套透明的 Markdown 文件：原始材料保留不动，知识页面持续演化，每个重要结论都能追溯到具体来源。

你不需要先学会知识图谱、RAG 或复杂的 Obsidian 配置。安装 skill 后，准备一个文件夹和少量测试材料，用自然语言让 Codex 创建、摄入、查询和维护即可。

## 核心模型

```text
raw/       人类拥有的原始材料，只读、只追加
wiki/      Agent 维护的来源页、概念页、实体页和综合分析
wiki/derived/  PDF 的可校验转录、OCR 和译文辅助阅读层
context/   个人全局日记、精简项目时间线与长期画像，不作为外部证据
```

你负责收集材料、提出问题和确认高风险操作；Codex 负责维护 Wiki。项目根目录的 `AGENTS.md` 或 `CLAUDE.md` 会保存这套分工和规则，让不同会话保持一致。

## 适合谁

适合：

- 希望把文章、论文、剪藏、笔记和个人写作长期积累成可查询知识库的人。
- 希望答案能追溯到原始来源，而不是只相信一次对话总结的人。
- 希望 AI 忠实记录每天做过的事，并用项目画像维护精简项目时间线，但不把这些内容冒充外部证据的人。
- 愿意在前 2-3 篇材料上花一点时间标定规则，以换取后续稳定输出的人。

不适合：

- 只想临时上传几份文件问一次问题，不需要长期维护。
- 希望把全部资料一次性丢进去、完全不审查结果。
- 希望 AI 自动修改原始材料或自动确认高置信度结论。

## 能做什么

- 创建完整的 Markdown/Obsidian 知识库结构。
- 生成可直接使用的 `AGENTS.md` 行为契约。
- 摄入外部来源和个人写作，并保留 `raw_file`、`raw_sha256`、`last_verified`。
- 把单栏、双栏、扫描版和复杂版式 PDF 转录为 Markdown；MinerU 主用、Docling 回退，并保留页锚、公式、表格、图片和完整解析产物。
- 为所有文章生成中文辅助摘要；不超过 80,000 字符且不超过 30 页的 PDF 询问并建议全文翻译，超长篇建议只保留摘要。
- 通过 slug 和 aliases 对齐概念，避免重复页面。
- 使用 qmd、`rg` 或 `wiki/index.md` 查询本地知识，并通过 REVIEW 决定是否把高价值回答提升回 Wiki。
- 对 frontmatter、wikilink、来源哈希、孤立页面和搜索索引执行健康检查。
- 在综合结论前主动搜索反证，显式记录矛盾和局限。
- 维护开放问题，并在新来源可能回答问题时提示继续查询。
- 维护个人跨项目的全局日记、指向日记的精简项目时间线，以及长期画像和偏好。
- 在第一次创建时解释需要准备的材料，带你完成 2-3 篇来源标定和系统核查。
- 可选地将知识库接入 Cloudflare 的只读 Gateway 和私人 GPTs，让网页版与手机端检索同一份受版本约束的知识库。

## 创建前要准备什么

### 最低需要

- 一个用于存放知识库的文件夹。
- 至少 1 篇代表性材料。没有材料时也可以先创建空骨架。
- 接受这条基本分工：`raw/` 由你拥有且默认不修改，`wiki/` 由 Codex 维护。

### 推荐准备

- 2-3 篇不同类型的测试材料，例如：一篇网页文章、一份 PDF/研究资料、一篇你自己的文章或项目笔记。
- 你最关心的主题范围，以及明确不希望进入知识库的隐私内容。
- 可选的 Context 初始信息：个人背景、长期偏好、当前项目、已有决策、近期状态和日记。
- 可选工具：Obsidian 用于浏览，qmd 用于本地搜索，Python 用于健康检查，Git 用于版本管理。
- 如果论文 PDF 是主要材料：准备 2-3 份实际常见版式，说明是否需要中文全文翻译、固定术语译法，并预留解析产物和 Git LFS 所需空间。

不需要先清洗、改名或搬完全部历史资料。最稳妥的方式是先用 2-3 篇材料把规则调顺，再逐步增加。

## 安装

新设备安装时建议让 `$skill-installer` 一次安装两个独立目录：

```text
使用 $skill-installer 从 ancespio/ances-skills 安装 personal-knowledge-base 和 output-fidelity-lock，作为同一 skills 根目录下的两个独立 skills。先读取适用的 AGENTS.md、用户画像或 AI Toolbox 设置确定目标目录；没有明确设置时才使用 CODEX_HOME/skills，若未设置则使用 ~/.codex/skills。
```

如果只安装了 `personal-knowledge-base`，它会在首次进入 PDF 转录/翻译流程前检查并自动安装缺少的 `output-fidelity-lock` 依赖。也可以通过[独立安装地址](https://github.com/ancespio/ances-skills/tree/main/output-fidelity-lock)只安装保真校验 skill。

安装后可以显式调用：

```text
使用 $personal-knowledge-base 创建一个可追溯的个人知识库。
```

当请求明显涉及个人知识库的创建、摄入、查询、检查、反思、问题管理或去重时，也允许语义触发。

## 从零创建

### 1. 准备目标目录

例如：

```text
C:\KnowledgeBase
```

目录可以是空的，也可以已有材料。已有文件时，Codex 会先检查，不应直接覆盖。

### 2. 发出创建指令

```text
使用 $personal-knowledge-base 在 C:\KnowledgeBase 创建个人知识库。
先告诉我需要准备什么、你的默认方案和需要我确认的问题，得到确认后再写文件。
```

Codex 会询问材料类型、Context 范围、隐私边界、语言和工具。没有特殊要求时，可以直接接受默认方案。

### 3. 完成基础搭建

确认后，Codex 会创建 `raw/`、`wiki/`、`context/`、模板、系统文件、操作契约和健康检查脚本，并检测本地搜索工具。

完整创建任务也可以直接使用 [bootstrap-prompt.md](./references/bootstrap-prompt.md)。它已经包含准备问答、目录结构、Audit、首次标定和最终使用说明。

### 4. 放入 2-3 篇测试材料

优先选择真实、常见、差异明显的材料：

```text
raw/clippings/example-article.md
raw/pdfs/example-paper.pdf
raw/personal/my-note.md
```

### 5. 逐篇标定

```text
摄入 raw/clippings/example-article.md
```

每篇完成后重点检查：

- 摘要有没有歪曲原文。
- 概念和实体是否太多、太少或命名不自然。
- 中文名称、英文 aliases 和英文 slug 是否对应。
- 个人观点是否与外部证据分开。
- 来源、哈希、矛盾和 confidence 是否记录清楚。

不满意时直接说：

```text
请修正这次结果，并更新 AGENTS.md：以后处理同类材料时，概念只保留能够跨来源复用的内容。
```

### 6. 执行系统核查

```text
对知识库执行完整系统 Audit，检查目录、模板、AGENTS.md、lint 和搜索索引，只报告问题，不自动做高风险修复。
```

### 7. 再开始批量积累

2-3 篇标定结果稳定后，再让 Codex 批量处理剩余材料。这样可以避免一次生成大量风格不一致的页面。

需要定制项目规则时，使用 [agents-template.md](./references/agents-template.md)。实际机器路径、工具位置和项目边界应写在知识库自己的 `AGENTS.md` 中，不要写死在可公开复用的 skill 里。

页面结构参考 [page-templates.md](./references/page-templates.md)。

## 材料放到哪里

| 你的材料           | 放置目录           | 示例                     |
| ------------------ | ------------------ | ------------------------ |
| 手动保存的长文章   | `raw/articles/`  | Markdown 文章            |
| 浏览器网页剪藏     | `raw/clippings/` | Web Clipper 输出         |
| PDF 和研究资料     | `raw/pdfs/`      | 论文、报告、书籍章节     |
| 截图和图表         | `raw/images/`    | PNG、JPG                 |
| 随手想法           | `raw/notes/`     | 临时观察、问题、灵感     |
| 自己写的文章和分析 | `raw/personal/`  | 项目复盘、投资笔记、长文 |

`raw/` 是原始材料区。不要为了让 Wiki 看起来整齐而重写原文；如果原文确实发生变化，重新摄入即可。

## PDF 会怎样被处理

把 PDF 放入 `raw/pdfs/` 后，直接说：

```text
摄入 raw/pdfs/example-paper.pdf。先转录并质检；非中文只生成中文摘要，不生成全文译文。
```

Codex 会按四阶段处理：

1. **PREPARE**：确认 raw 只读，计算 PDF SHA-256，复用或生成 source slug，检查 Python 3.10-3.12、MinerU、Docling、模型缓存、磁盘和 Git LFS。
2. **DERIVE**：优先用 MinerU 解析，失败时用 Docling 回退；先写临时目录，再规范化到最终位置。
3. **QC**：核对页数与连续页锚，抽查首/中/尾页、双栏顺序、OCR、公式、表格、参考文献和图片链接，并验证每个 artifact 的 SHA-256。最后用独立原文投影核对 transcript 中可识别的编号、数据、单位与绑定；这一步不能证明 OCR 全文准确，扫描页需要另行核验。
4. **INGEST**：质检通过后才创建或更新 source/concept/entity；若两个解析器都失败，记录失败并停止知识提升。

产物位于：

```text
wiki/derived/pdfs/<source-slug>/
├── transcript.md            # LLM 主要全文阅读层
├── abstract.zh-CN.md        # 中文辅助摘要
├── translation.zh-CN.md     # 你确认后生成的逐段中英对照稿
├── <paper-title>-中英对照稿.pdf # 与 Markdown 对应的双语 PDF
├── manifest.json            # raw identity、工具、质量、artifact 哈希
├── assets/                  # 图片和图表
└── intermediate/<engine>/   # 完整解析器输出
```

关键边界：原始 PDF 才是证据，转录和译文只是同一 source 的辅助表示。它们不会新建 source，也不会增加 `source_count` 或 confidence。所有 derived Markdown 都从图谱和默认语义检索中排除。最终 QC 调用通用 `output-fidelity-lock` skill，以 raw PDF 的独立文本投影检查关键数字、编号、单位、名称及绑定；校验器本身不改文件，但 Agent 必须自动修正有明确原文依据的转录/译文错误，重跑校验和其他 QC。无法唯一确定的修正不猜，状态保持待复核。不能拿 transcript 自证；扫描页或图中文字可用另一个 OCR 或人工核验形成独立页锚投影再复验。完整流程见 [PDF 处理与最终保真门禁](./references/pdf-derived-ingest.md)。

新设备上，`output-fidelity-lock` 保持为可单独触发的独立 skill。安装 `personal-knowledge-base` 时建议同时安装它；若没有同时安装，知识库 skill 会在首次 PDF DERIVE/QC 前自动补装。该 skill 还附带 KnowledgeBase 项目使用的 PDF 派生与保真门禁脚本，包括独立原文投影、`verify_pdf_fidelity.py`、`fidelity_lock.py`、finalizer、lint、回归测试和通用/学术/生物医学 profile。新建知识库时，将附带的 `scripts/` 内容与 `fidelity_patterns/` 复制到项目自己的 `scripts/`；已有知识库继续使用项目内经过验证的版本。不要直接从 skill 安装目录运行这些项目脚本。

所有文章默认先生成中文辅助摘要。全文翻译前，Codex 会再次询问你，并读取现有 concept/entity 的中文标题和 aliases 建立术语表；不超过 80,000 字符且不超过 30 页时建议翻译，超过任一阈值时建议只保留摘要。你明确要求或确认后，全文翻译会交给子 Agent 使用 `bilingual-paper-pdf` 工作流，默认模型为 `gpt-6-luna`、推理强度为 `max`。请确保当前 Agent 环境已启用该 skill；若不可用，知识库流程会报告阻塞，不会改由主 Agent 或 Codex CLI 直接全文翻译。产物固定为逐段中英对照的 `wiki/derived/pdfs/<slug>/translation.zh-CN.md` 和与之对应的 `<论文标题>-中英对照稿.pdf`；主 Agent 会核验两者内容对应、PDF 页面质量及全部保真规则。最终保真门禁从 raw PDF 独立生成原文投影，对照 transcript 的编号、数字、单位、名称及绑定；有明确原文依据的错误会自动修正并复验，扫描页等无法机器核验的部分需另用 OCR 或人工确认。需要固定译法时可以这样说：

```text
生成这篇论文的逐段中英对照全文稿，输出到知识库规定的 `translation.zh-CN.md` 和 `<论文标题>-中英对照稿.pdf`。沿用知识库已有术语；每段原文后紧跟对应中文，公式、引用和页锚不得改写。
```

日常核对原文时可以直接说：

```text
读取 example-paper 的 transcript，定位作者对 limitation 的原文和页码。
比较原始摘要与 abstract.zh-CN.md，检查术语和否定关系。
```

完整格式和故障处理见 [pdf-derived-ingest.md](./references/pdf-derived-ingest.md)。

## 配置 Obsidian Chrome Web Clipper

Obsidian Web Clipper 是可选的网页收集入口。它可以把网页正文和元数据保存成知识库里的 Markdown；不用它时，也可以手动把文章放进 `raw/articles/` 或 `raw/clippings/`。

### 1. 把知识库作为 Obsidian Vault 打开

1. 安装并打开 Obsidian。
2. 选择 **Open folder as vault**。
3. 选择你的知识库根目录，例如 `C:\KnowledgeBase`。
4. 确认左侧文件列表中能看到 `raw/`、`wiki/` 和 `context/`。

第一次配置 Web Clipper 时保持 Obsidian 处于打开状态，以便浏览器扩展识别并调用这个 vault。

### 2. 安装官方 Chrome 扩展

打开 [Obsidian Web Clipper - Chrome Web Store](https://chromewebstore.google.com/detail/obsidian-web-clipper/cnjifjpddelmedmihgijeibhnjfabmlf)，点击 **Add to Chrome**。这个版本也适用于大多数 Chromium 浏览器，例如 Brave、Arc 和 Vivaldi。

安装后建议把 Web Clipper 固定到 Chrome 工具栏。官方使用说明见 [Obsidian Web Clipper Help](https://help.obsidian.md/web-clipper)。

### 3. 连接知识库 Vault

1. 点击 Chrome 工具栏中的 Web Clipper 图标。
2. 点击齿轮进入 **Settings**。
3. 在 Vault 设置中添加或选择刚才打开的知识库 vault。
4. 如果 Chrome 询问是否允许打开 Obsidian，选择允许。

如果列表里没有目标 vault，先回到 Obsidian 打开该知识库，再重新打开扩展；仍然找不到时，重启 Obsidian 和 Chrome 后重试。

### 4. 创建 LLM Wiki 剪藏模板

在 Web Clipper Settings 中点击 **New template**，填写：

| 设置项        | 推荐值                                             |
| ------------- | -------------------------------------------------- |
| Template name | `LLM Wiki - Article`                             |
| Behavior      | `Create a new note`                              |
| Vault         | 当前知识库 vault                                   |
| Note location | `raw/clippings`                                  |
| Note name     | `{{date\|date:"YYYY-MM-DD"}}-{{title\|safe_name}}` |

在 **Properties** 中至少添加：

| Property       | Value                          |
| -------------- | ------------------------------ |
| `type`       | `web-clipping`               |
| `title`      | `{{title}}`                  |
| `source_url` | `{{url}}`                    |
| `author`     | `{{author}}`                 |
| `captured`   | `{{date\|date:"YYYY-MM-DD"}}` |
| `processed`  | `false`                      |

Note content 可以使用：

```markdown
# {{title}}

- Source: {{url}}
- Author: {{author}}
- Captured: {{date|date:"YYYY-MM-DD"}}

{{content}}
```

`{{content}}` 是网页正文；日期格式和文件名过滤器来自 Web Clipper 的官方变量与过滤器语法。模板修改会自动保存。

### 5. 设置图片附件目录

在 Obsidian 中打开：

**Settings → Files & Links → Default location for new attachments**

选择 **In the folder specified below**，填写：

```text
raw/images
```

这样 Obsidian 保存到本地的图片和其他附件会集中进入 `raw/images/`。

### 6. 做一次真实测试

1. 打开一篇普通网页文章。
2. 点击 Web Clipper，选择 `LLM Wiki - Article`。
3. 在保存前确认 Vault、Note name 和 Note location。
4. 点击 **Add to Obsidian**。
5. 回到 Obsidian，确认 `raw/clippings/` 出现新的 Markdown 文件，正文和来源属性完整；若保存了本地图片，检查它们是否进入 `raw/images/`。
6. 测试通过后，在 Codex 中说：

```text
摄入 raw/clippings/<刚剪藏的文件名>.md
```

这篇文章可以直接作为第一次标定来源。批量剪藏前先测试一篇，避免路径或模板错误产生大量待整理文件。

## 日常工作流

### 1. 收集材料

把文章、剪藏、PDF、图片和个人写作放入 `raw/`。原始文件默认不修改。

### 2. 摄入外部来源

```text
摄入 raw/clippings/example.md
```

Codex 会读取原文、计算哈希、创建 source 页、更新相关 concept/entity 页面、检查开放问题，并记录索引和日志。

### 3. 摄入自己的文章

```text
摄入 raw/personal/my-analysis.md
```

自己的文章用于记录你的立场，不会被当成多个外部来源给自己增加 confidence。

### 4. 摄入 PDF

```text
摄入 raw/pdfs/example-paper.pdf，执行 PREPARE -> DERIVE -> QC -> INGEST。
```

所有 PDF 默认先生成中文辅助摘要。若文章不超过 80,000 字符且不超过 30 页，Codex 会建议全文翻译；超长篇只在你明确坚持时才翻译。全文翻译由子 Agent 使用 `bilingual-paper-pdf` 工作流完成，默认 `gpt-6-luna` / `max`，输出逐段中英对照 `translation.zh-CN.md` 和 `<论文标题>-中英对照稿.pdf`；主 Agent 继续核对两份文件的一致性、页面质量和内容保真。质检未通过的 PDF 不会被提升为概念或结论。

### 5. 查询知识

```text
根据我的知识库，回答：<问题>
```

Codex 会搜索相关页面、完整读取来源并合成答案。知识性结论会追溯到 source 页；凡需落盘的回答默认先保存到 `wiki/outputs/` 候选区，不会直接写进知识图谱。

每份候选回答会列出问题、简短结论、来源依据、反例/矛盾与局限、Confidence Notes，以及建议沉淀位置。随后可以发出：

```text
审查刚才的 output，把值得长期复用且来源可追溯的内容提升到合适位置。
```

Codex 会按内容类型处理：跨来源洞见进入 `wiki/synthesis/`，既有定义的补充进入 concept/entity 并记录 Evolution Log，证据空白进入 `wiki/QUESTIONS.md`，你确认的偏好或项目状态进入 `context/`。单次问答、无来源推断和临时格式化内容继续留在 outputs 或不落盘。

回答、output 和 synthesis 都是基于已有来源的二阶产物，不是新证据。无论回答或提升多少次，都不能借此增加 `source_count` 或提高 confidence；所有提升都会写入 `wiki/log.md`。

### 6. 记录尚未解决的问题

```text
我想搞清楚：<开放问题>
```

问题会进入 `wiki/QUESTIONS.md`，供后续来源和综合分析使用。

### 7. 更新 Context

Context 记录的是“关于你和当前工作的长期上下文”，不是外部知识来源。它采用两条粒度不同的时间线：

- **个人全局时间线**：`context/diary/` 按日期忠实记录当天实际完成的工作。一天可以涉及多个项目。
- **项目精简时间线**：persona 中的项目文件只记录阶段、里程碑、关键决策、阻塞和下一步，并链接到对应日记。

默认写入顺序是：先把完整事件写入当日日记；如果项目状态发生阶段性变化，再把简短摘要提升到项目画像；只有跨项目长期有效的个人偏好、身份或工作方式变化，才更新用户画像。

```text
更新画像：我接下来半年主要关注本地 AI 工具和人机协作研究。
```

```text
记录偏好：以后给我命令时优先提供 PowerShell 版本。
```

```text
记录项目进展：个人知识库 skill 已完成首次公开发布，下一步是补充使用文档。
```

```text
更新日记：今天完成了 3 篇测试来源标定，调整了概念命名规则。
```

```text
同步上下文：把本次任务中对未来有用的项目状态和偏好写入 context。
```

对应关系：

- 个人背景和长期状态：`context/persona/user-profile.md`
- 工作与输出偏好：`context/persona/preferences.md`
- 项目阶段、里程碑、决策、阻塞和下一步：`context/persona/project-<slug>.md`
- 当天实际完成的操作、结果、验证和未解决事项：`context/diary/YYYY-MM-DD-diary.md`

你通常不需要手动说“更新日记”：只要本次对话实际完成了可确认的工作，Codex 应在收尾时追加当日日记。例行摄入、检查和维护可以合并成简短记录；普通闲聊、未执行设想、无结果的重复操作和逐句对话不写。项目文件只在项目阶段发生变化时更新，避免变成日记副本。

Codex 会先读取现有 Context，只追加或谨慎修订，并在日记与项目画像之间建立相对链接。Context 会全量进入网页端只读索引，但查询时分层：persona/项目画像和 Context 指南类比 Wiki 稳定层，每次检索；diary 类比 Raw 历史层，只有需要追溯近期事件、历史过程或决策演化时才追加。`remote_access: on-demand` 表示已索引但不默认查询，不等于远程排除。Context 不参与外部来源计数；只有你明确要求“把这段上下文沉淀为知识页”时，才会转入 Wiki。

### 8. 健康检查

```text
检查知识库，只生成报告，先不要修复
```

报告会检查断链、空壳页面、来源哈希变化、过期页面、重复概念和搜索索引。

### 9. 综合反思

```text
综合分析已有知识，主动寻找反证、矛盾和空白
```

Codex 会先寻找反证，再生成跨来源 synthesis 和 gap report。

### 10. 合并重复页面

```text
检查是否有重复概念，并给出合并方案，先不要执行。
```

Codex 必须先展示主 slug、aliases、来源并集和 redirect 方案，得到确认后才能合并。

## 文献整理：先自由阅读，再决定是否沉淀

`literature/` 是你主导的笔记空间，适合一页比较多篇论文、记录方向理解和阶段总结。
文件名、章节、中文目录都可以自由安排，不必逐篇建页或填 frontmatter。
新建库会提供[四份可选模板](assets/literature/templates/)；不用模板也可以。

| 你想做什么 | 可以怎么说 |
| --- | --- |
| 讨论已有阅读笔记 | “根据 literature/某方向/总览.md 比较这两个方向，只读，不修改” |
| 让 Agent 帮忙整理 | “允许修改 literature/某方向/文献比较.md，补充我指定的三篇论文” |
| 将结论纳入 Wiki | “把这份整理页中的这个结论摄入 Wiki，不修改整理页” |
| 完善论文题录 | “核验这篇来源的作者、年份、DOI、版本和摘要，并记录获取依据” |

保存笔记、刷新索引和日记维护都不会自动摄入 Wiki。Agent 修改整理页需单独授权；
笔记里的摘要、译文、个人理解不算新外部证据。全文链接到已有 raw/derived，避免多份副本漂移。
题录补充会核对实际 PDF 和权威页面，未知信息留空，冲突标明；作者顺序、版本、
原始摘要和依据都放在 source 页，而非强迫你在阅读笔记里维护一套数据库。

详见[整理层规则](references/literature-management.md)与[题录核验](references/source-metadata.md)。

## 可选：手机、网页或 MCP 客户端查询

本地知识库不必部署云服务。需要远程访问时，你可以自主选择，也可以保留已有路线：

| 路线 | 适合谁 | 能做什么与限制 |
| --- | --- | --- |
| GitHub 单仓只读 MCP | 想在支持 MCP 的客户端或 Plugin/App 中查库 | 关键词检索 Wiki、Literature、Context；读取文档并核验 PDF。无需 AI Search，不是向量检索 |
| GPT Actions + Cloudflare AI Search | 已使用私人 GPT Actions，或需要 AI Search 检索 | 保留原有三种 Action、webhook 同步、稳定 Context 与按需日记；当前模板未接入 Literature |

两条路线均可读取经过 raw/source/manifest/artifact 校验的 PDF 原文、中文摘要和可用译文，
按页读取，不把 derived 混入默认搜索。远程是只读入口，不能写日记、改画像或自动摄入。
用户要保存内容时，由远程助手提供草稿，再交给本地 Agent。

### 新用户具体怎么配置

1. 准备私有 GitHub 知识库、可部署 Worker 的 Cloudflare 账户、可用客户端。
   先检查上传范围，尤其是 Context；只想本地使用则不做这一步。
2. 告诉 Agent 你选哪条路线、知识库路径及 owner/repository、独立 Gateway 目录。
   不知道选哪条时，让它说明差异再决定。安装依赖、资源费用和部署先确认。
3. Agent 从附带模板配置独立工程、绑定资源、运行测试并部署。GitHub 登录、付款
   与密钥输入由你在平台或安全终端完成，不用把 token 发给 Agent。
4. 等待索引/快照完成，连接真实客户端，再做查询、原文和中文摘要的两页读取验收。
   服务已部署、连接已创建，都不等于全文已经可读。

直接使用这段指令：

```text
使用 personal-knowledge-base 为我配置远程只读查询。
先解释 GitHub MCP 与 GPT Actions + AI Search 的区别，让我选。
按相应完整指南，在独立 Gateway 工程中完成配置、测试、部署和同步。
仅在需要我登录、授权、付款或输入密钥时给出明确步骤；不要让我在聊天里贴密钥。
保留已有服务，不擅自迁移或停用。最后用真实客户端读取 original 和 zh-abstract，
验证版本、哈希与分页；没有实际执行的项目明确标为未验证。
```

完整流程包括资源创建命令、配置字段、凭据职责、首次同步、客户端设置、真实读取验收和排错：
[先选路线](references/remote-access.md) /
[MCP 逐步配置](references/github-readonly-mcp.md) /
[原 GPT Actions 逐步配置](references/cloudflare-gateway-gpts.md) /
[网页端 Instructions 与验收 Prompt](references/readonly-client-instructions.md)。

## 推荐节奏

| 频率                     | 建议动作                                      |
| ------------------------ | --------------------------------------------- |
| 随时                     | 把材料放入 `raw/`；完成工作后记录全局日记   |
| 项目阶段变化时           | 更新精简项目时间线并链接对应日记            |
| 每篇重要材料             | 执行一次摄入；前 5 篇尽量逐篇审查             |
| 有问题时                 | 直接说“根据我的知识库”或记录开放问题        |
| 每两周                   | 执行一次 LINT，先看报告再修复                 |
| 每月或每新增约 10 篇来源 | 执行一次 REFLECT                              |
| 发现重复时               | 请求 MERGE 方案并人工确认                     |

## 哪些事情需要你确认

- 第一次创建前的目录、边界和工具方案。
- 批量摄入或批量迁移历史材料。
- 概念晋升为 `confidence: high`。
- 合并重复页面、删除文件和大范围重写。
- 安装依赖或修改 Git 历史。

## 搜索工具

Agents会优先检测 qmd 是否存在；Windows 下 PATH 找不到时，可使用以下命令定位全局 npm 安装：

附带的 PowerShell wrapper 使用项目内 `.local/qmd/`，先检查该处的 package.json 和
node_modules；PATH 中有全局 qmd 不代表 wrapper 能运行。已有安装应复用，不重复安装；
新项目安装须先确认，不能把不同运行目录的索引混在一起。配置脚本管理 wiki、
context、literature 和独立 derived；运行前先保留并合并已有自定义 collection。

```powershell
Get-Command qmd -ErrorAction SilentlyContinue
npm prefix -g
```

如果 qmd 不可用，不会擅自安装依赖，降级使用 `rg` 和 `wiki/index.md`。启用 PDF derived 后，普通 collection 与默认 `rg` 必须排除 `wiki/derived/`；需要逐行查转录时显式使用独立 derived collection。安全查询应在 hybrid 失败或超时后依次降级到 BM25 和 `rg`，并告诉你实际使用了哪种模式。

## 附带脚本

本地搜索的依赖路径、collection 和实际超时/降级顺序见 [qmd 运行说明](references/qmd-runtime.md)。
远程检查脚本按路线分开：verify-mcp.ps1 与 verify-gateway.ps1 不混用。

`scripts/` 提供可复制到知识库项目的 PDF 派生、摘要/翻译、图片链接修复、lint，以及 qmd 运行、配置、安全查询和回归检查脚本。它们不包含模型缓存、索引、原始材料或本机路径；安装依赖前仍须由你确认。

## 隐私与安全

- 不要把真实 `raw/`、`context/`、日记或用户画像放进公开 skill 仓库。
- 不要在模板中写入用户名、主目录、访问令牌或本机绝对路径。
- 发布前搜索常见凭据模式和本机路径。
- 删除、合并或大范围重写前先展示方案并等待确认。
- confidence 表示证据覆盖程度，不代表事实绝对正确。

## 文件结构

```text
personal-knowledge-base/
├── SKILL.md
├── README.md
├── agents/
│   └── openai.yaml
├── assets/
│   ├── literature/
│   └── cloudflare-gateway-template/
├── scripts/
│   ├── qmd-query.ps1
│   ├── verify-mcp.ps1
│   └── verify-gateway.ps1
└── references/
    ├── agents-template.md
    ├── bootstrap-prompt.md
    ├── literature-management.md
    ├── source-metadata.md
    ├── remote-access.md
    ├── github-readonly-mcp.md
    ├── cloudflare-gateway-gpts.md
    ├── readonly-client-instructions.md
    ├── qmd-runtime.md
    ├── pdf-derived-ingest.md
    └── page-templates.md
```

## License

本项目使用 [MIT License](https://github.com/ancespio/ances-skills/blob/main/LICENSE)。
