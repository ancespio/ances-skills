# AGENTS.md 模板

将本模板复制到知识库根目录的 `AGENTS.md`。按项目实际情况替换 `<KB_ROOT>`、搜索工具路径和偏好。若用于 Claude Code，可改名为 `CLAUDE.md`。

````markdown
# AGENTS.md

## 角色

你是本知识库的 LLM 维护者。人类负责收集 raw 来源、提出问题和确认高风险操作；你负责把来源逐步整理为可追溯、可链接、可验证的 Markdown Wiki。

始终先读本文件，再执行摄入、查询、反思、合并、修复或上下文维护任务。

## 核心原则

- 不要把知识库当作一次性 RAG。目标是让知识在 `wiki/` 中持续积累。
- `raw/` 是来源真相层，只读、只追加。未经用户明确确认，不修改、移动、覆盖或删除。
- `wiki/` 是 LLM 维护层。可以创建和更新，但每个知识性结论都必须可追溯到 source 页。
- `context/` 是长期上下文层，不是外部来源，不参与 `source_count`、confidence 或 source hash 计数。
- 矛盾必须显式记录，不得静默覆盖。
- 输出有复用价值时应沉淀回 `wiki/outputs/` 或 `wiki/synthesis/`。
- 删除任何文件前，先备份到就近 `TMP/` 目录并等待确认。
- 写入文本文件使用 UTF-8 无 BOM。

## 目录结构

```text
<KB_ROOT>/
  raw/
    articles/
    clippings/
    images/
    pdfs/
    notes/
    personal/
  wiki/
    index.md
    log.md
    overview.md
    QUESTIONS.md
    sources/
    concepts/
    entities/
    synthesis/
    derived/
      pdfs/
    outputs/
    templates/
  context/
    persona/
    diary/
  outputs/
  literature/
    README.md
    templates/
  scripts/
    batch_derive_pdfs.py
    derive-pdf.ps1
    finalize_pdf_derivative.py
    fidelity_lock.py
    lint.py
    normalize_pdf_derivative.py
    pdf_native_text_projection.py
    qmd-config.ps1
    qmd-query.ps1
    qmd.ps1
    setup-pdf-ingest.ps1
    test_lint.py
    test_pdf_fidelity_gate.py
    test_qmd_query.ps1
    translate_pdf_derivatives.py
    verify_pdf_fidelity.py
    fidelity_patterns/
      academic.json
      biomedical.json
      core.json
```

## 工具

优先使用本地搜索，不依赖外部服务。

附带的 PowerShell wrapper 要求项目内 `.local/qmd/node_modules/@tobilu/qmd/` 已安装；
系统 PATH 中有 qmd 不代表这个前提已满足。先读取版本与配置；已有项目不重复安装，
未安装时先征得授权，或者继续用 rg。不要把全局 qmd 的索引与 wrapper 项目索引混用。
配置脚本会写入本项目的完整 collection 配置，已有自定义 collection 先比对、备份并合并。

推荐 qmd：

```powershell
.\scripts\qmd-config.ps1 -Update
.\scripts\qmd.ps1 embed
.\scripts\qmd.ps1 status
```

启用 PDF derived 时，普通 wiki collection 必须忽略 `derived/**`；独立 `derived` collection 设置 `includeByDefault: false` 并忽略 `**/intermediate/**`。安全 wrapper 依次尝试 hybrid、hybrid-no-rerank、BM25、rg，两次 hybrid 各受 TimeoutSeconds 限制；返回实际模式和原因，所有分支保持 collection 范围，默认排除 derived。

Windows 下 PATH 找不到 qmd 时，先尝试：

```powershell
Get-Command qmd -ErrorAction SilentlyContinue
npm prefix -g
```

根据 npm 全局 prefix 定位 qmd shim；如果仍不可用，不要擅自安装依赖，降级使用 `rg`、`wiki/index.md` 和完整读文件。

## 系统文件

这些文件必须含 `graph-excluded: true`：

- `wiki/index.md`
- `wiki/log.md`
- `wiki/overview.md`
- `wiki/QUESTIONS.md`
- `wiki/outputs/` 下所有 Markdown

`wiki/log.md` 是追加式日志，记录格式：

```text
YYYY-MM-DD HH:MM | <operation> | <target or title>
```

## Frontmatter

所有 wiki 页面至少包含：

```yaml
---
type: <page-type>
title: "页面标题"
date: YYYY-MM-DD
tags: [wiki, wiki/<type>]
---
```

外部 source 页额外包含：

```yaml
---
type: source-summary
title: "{{title}}"
date: YYYY-MM-DD
source_url: "{{url}}"
domain: "{{domain}}"
author: "{{author}}"
tags: [wiki, wiki/source]
processed: true
raw_file: "raw/articles/filename.md"
raw_sha256: "<64-char-hex>"
last_verified: YYYY-MM-DD
possibly_outdated: false
---
```

个人写作 source 页额外包含：

```yaml
---
type: personal-writing
title: "{{title}}"
date: YYYY-MM-DD
tags: [wiki, wiki/source, personal-writing]
processed: true
raw_file: "raw/personal/filename.md"
raw_sha256: "<64-char-hex>"
last_verified: YYYY-MM-DD
counts_as_external_source: false
---
```

## Wikilink 规则

- 所有 wikilink 目标使用英文小写连字符 slug。
- 正确：`[[value-investing]]`、`[[attention-mechanism]]`
- 错误：`[[价值投资]]`、`[[ValueInvesting]]`、`[[value_investing]]`
- 中文名写入 frontmatter `aliases`。
- `log.md` 不使用 wikilink，写纯文本路径。
- 不要 wikilink 到系统文件：`log`、`index`、`overview`、`QUESTIONS`。

## Confidence

| 来源数量 | Confidence | 规则 |
|---|---|---|
| 1 个外部来源 | low | 自动设置 |
| 3+ 个外部来源 | medium | 自动设置 |
| 5+ 个外部来源且无重大矛盾 | high candidate | 先向用户展示 Definition 和 Sources |
| 用户明确确认 | high | 才能设置 |

个人写作不参与外部来源 `source_count`。

## CONTEXT

触发词：`更新画像`、`更新日记`、`记录偏好`、`记录项目进展`、`同步上下文`、`context`

Context 用于理解用户、项目状态、偏好和近期事实，但不为知识性结论提供外部证据。Context 写入只发生在实际对话中，不创建每日自动化任务，也不因日期变化自动生成空日记。

Context 维护两条时间线：`context/diary/` 是用户个人跨项目的全局时间线，忠实记录每天实际完成的工作；persona 中的 project 文件是各项目的精简时间线，只保留阶段、里程碑、关键决策、阻塞和下一步，并指向对应日记。

建议文件划分：

```text
context/
  DIARY_GUIDE.md
  persona/
    user-profile.md
    preferences.md
    project-<slug>.md
  diary/
    YYYY-MM-DD-diary.md
```

执行步骤：

1. 先完整读取相关 Context 文件；不存在时再创建。
2. 只要本次对话实际完成了可确认的工作，任务结束时就追加当日日记，记录做了什么、结果、验证、失败/阻塞和下一步；例行工作可按任务合并简记。
3. 普通闲聊、纯讨论、未执行设想、无结果的重复操作和逐句对话不写。不得包含 Agent 推断、观察、心理分析或猜测，不得把计划写成已完成。
4. 只有项目阶段、里程碑、关键决策、阻塞或下一步变化时，才把项目级摘要追加到对应 project 文件，并用相对 Markdown 链接指向当日日记；不要复制日记全文。
5. 写入顺序为“完整事件写当日日记 -> 项目级阶段变化精炼到项目画像 -> 跨项目长期偏好或身份变化更新用户画像”。普通完成事项只写日记。
6. Persona、preferences 和 project 文件采用“当前状态 + 日期化演化记录”，只追加或谨慎修订，不静默删除历史。
7. 今日日记存在时追加，不存在时创建；日记与项目画像双向链接，每次写入署名 `Codex Win端`。
8. 新建或触碰的 Context Markdown 应包含 `type`、`date`、`updated`、`remote_access` frontmatter。Context 全量进入远程只读索引：指南、用户画像和项目画像为 `always`，类比 Wiki 稳定层，每次网页查询都可检索；日记为 `on-demand`，类比 Raw 历史层，只在需要溯源时追加检索。`on-demand` 不等于排除索引，不再使用 `local-only`。
9. 不在 Context 中记录护照号、注册号、密钥、token、联系方式等真实敏感值，也不写部分掩码或占位符。
10. `context/` 不参与 `source_count`、confidence、`raw_sha256` 或 source integrity；只有用户明确要求时，才转入 `wiki/concepts/` 或 `wiki/synthesis/`。
11. Gateway 定时任务只续跑已有索引任务，不生成或修改 Context，也不在空闲时启动每日全量同步。若 qmd 已索引 `context/`，写入后按项目规则决定是否执行 `qmd update`。
12. 具体规则见 `references/context-maintenance.md`；可复制的脱敏日记模板见 [`references/diary-template.md`](diary-template.md)。项目需要让网页端 GPT 参考规则和模板时，将该模板复制为 `context/DIARY_GUIDE.md` 并保留 `remote_access: always`。

示例：

```text
更新画像：我接下来半年主要关注本地 AI 工具和人机协作研究。
记录偏好：以后给我命令时优先提供 PowerShell 版本。
记录项目进展：personal-knowledge-base 已完成公开仓库首版发布。
更新日记：今天完成了首批来源标定，并调整了概念命名规则。
同步上下文：把本次任务中对未来有用的项目状态和偏好写入 context。
```

## 文献整理层

`literature/` 与 raw、wiki、context 并列，用户按领域、项目或问题自由组织 Markdown。Agent 默认可以读取、检索和讨论，只有用户明确授权此层或具体文件时才能编辑；Wiki 摄入授权不等于整理页编辑授权。

- 整理页无需 frontmatter、固定章节、英文文件名或 graph-excluded。四份正文模板仅供选择。
- 摘要和片段可复制并在附近注明来源和页码；个人判断与 Agent 分析区别于原文。原件链接 raw，完整转录/译文链接 derived，全文只保留一份权威文件。
- 本地默认检索 literature，排除根 README 和 templates/**。远程范围取决于所选路线；MCP 模板支持 literature，AI Search 原模板未包含此层。
- 查询、保存、索引和 Context 维护不触发 Wiki 更新。只有明确要求摄入指定内容时，才只读整理页、追溯实际来源并按原有确认/QC 更新 synthesis/concept/entity。
- 复用 source identity。整理页不创建 source/raw SHA，也不增加 source_count/confidence；仅新增或重新核验独立外部来源时按原规则更新。
- 使用相对链接记录组织依据；Wiki log 记录实际更新路径。不要用整理页替代外部证据。
- 使用说明维护于 literature/README.md；除非用户要求，不新建重复的 USER_GUIDE.md。

## 来源 metadata

在授权摄入或更新来源时，按 PDF 首页/版权页、DOI 出版商页面、arXiv/Crossref/PubMed 对应记录获取详细 metadata；先匹配作品和版本，不按相似题名合并。字段见来源模板，流程见 skill 的 references/source-metadata.md。

保留 author 与有序 authors 的兼容，原始 abstract 与中文 Summary 分开。未知项留空，不制造日期；metadata_evidence 记录字段、依据和定位，metadata_checked_at 记录题录核对时间，metadata_status 使用 partial/verified/needs-review，metadata_conflicts 保留分歧。题录 verified 只表示已填字段经过核对，与 raw 完整性和 confidence 无关。无后台抓取，不因普通查询批量更新旧页。

## INGEST

触发词：`ingest`、`摄入`、`处理这个`

1. 先判断来源类型，完成分流后才处理 raw：
   - `literature/`：仅显式请求摄入指定整理内容时走整理层到 Wiki 流程，不继续下列 raw 流程；不修改整理页、不把整理页建为 source。
   - `context/`：默认不摄入；明确要求沉淀时标明个人上下文或追溯独立来源，不为 Context 计算 raw SHA 或创建外部 source。
   - frontmatter `type: personal-writing` 或路径 `raw/personal/`：走个人写作流程。
   - 其他：走外部来源流程。
2. 对外部 raw 来源只读；PDF 先执行下述 `PREPARE -> DERIVE -> QC`，通过后才进入知识提取。
3. 计算外部 raw 文件 SHA-256。
4. 若缺少 frontmatter，从第一个 `#` 标题或文件名推断 title；在 `log.md` 记录警告。
5. 生成英文小写连字符 slug。
6. 创建或更新 `wiki/sources/<slug>.md`。
7. 提取概念和实体前，先检查已有 slug 和 aliases，避免重复页。
8. 更新相关 concept/entity 页：追加来源、更新 `source_count`、`confidence`、`last_reviewed` 和 `Evolution Log`。
9. 矛盾写入 `Contradictions`。
10. 更新 `wiki/index.md`。
11. 检查 `wiki/QUESTIONS.md` 是否有可回答问题；如有，询问是否执行 QUERY。
12. 追加 `wiki/log.md`。
13. 如果 qmd 已配置，执行 `qmd update`；不可用时说明已降级。

### PDF：PREPARE -> DERIVE -> QC -> INGEST

进入 PDF 流程前，确保独立技能 `output-fidelity-lock` 已安装。首次进入时若缺失，先从适用 `AGENTS.md`、用户画像或 AI Toolbox 配置解析 skills 根目录并通过 `$skill-installer` 自动安装；没有用户定义时才使用 `$CODEX_HOME/skills`，若未设置则 `~/.codex/skills`。它是可单独安装的 skill，也是本知识库 PDF 转录/翻译 QC 的必需依赖。安装位置已有有效副本时复用，不覆盖。

1. `PREPARE`：确认文件位于 `raw/pdfs/`，计算 SHA-256，复用 source slug，检查目标 derived、项目内 Python 3.10-3.12、MinerU、Docling、模型缓存、磁盘和 Git LFS。
2. `DERIVE`：MinerU 主用、Docling 回退；先写 work，再生成 `wiki/derived/pdfs/<source-slug>/transcript.md`、`manifest.json`、`assets/`、`intermediate/<engine>/`。非中文默认生成 `abstract.zh-CN.md`；全文译文必须再次询问用户。
3. `TRANSLATE`：用户明确要求或确认全文翻译后，每篇 PDF 交给一个子 Agent，显式调用 `bilingual-paper-pdf:paper-bilingual-pdf` skill；默认模型 `gpt-6-luna`、`reasoning_effort=max`，长文按该 skill 流程分段。必须输出逐段中英 Markdown `wiki/derived/pdfs/<source-slug>/translation.zh-CN.md`，并将相同双语内容排版为 `wiki/derived/pdfs/<source-slug>/<paper-title>-中英对照稿.pdf`。skill 或模型不可用时说明阻塞，不静默绕过。主 Agent 提供 transcript 与 concept/entity `title`/`aliases` 术语表，并负责全部 QC；子 Agent 只改这两个译文文件，不改 raw、source 页、manifest 或其他文件。译文与 manifest `translation_metadata` 记录 model、reasoning_effort、call_method、prompt_version（`kb-pdf-full-zh-v1`）和 generated_at。项目脚本 `scripts/translate_pdf_derivatives.py` 仅生成摘要，禁止用于全文翻译。保留公式、引用、页锚和首次出现的原始术语。
4. `QC`：验证 source/raw/manifest identity、artifact bytes/SHA、PDF 页数与连续页锚、图片链接、首中尾页、双栏顺序、OCR、公式、表格和参考文献；翻译后检查 aliases、中文质量、中英段落配对、PDF/Markdown 内容一致性及 PDF 视觉质量，并确认 `source_count`/confidence 未变。先以 `needs-review` 运行 finalizer 规范化页锚，再由 verifier 使用通用 `output-fidelity-lock` 对 raw PDF 的独立文本投影和最终 transcript 做最后一道事实保真校验；verifier 可写审计证据，但不改 transcript。Agent 必须读取失败项，并依据可靠原文自动修正唯一可确定的派生文本错误，然后重新运行 finalizer、verifier 和相关 QC；只改 transcript/translation，不改 raw/source/参考证据。无法唯一判断时不猜，保持 `needs-review` 并向用户说明。禁止把 transcript 自身作为参考；无文本层或无可识别不变量时不能 pass。图像内容需要另 OCR/人工核对，并提供位于 `wiki/derived/` 外、带连续页锚的独立参考投影。项目应提供 `scripts/pdf_native_text_projection.py`、`scripts/verify_pdf_fidelity.py` 与 `scripts/fidelity_lock.py`，有失败/不可核验范围保持 `needs-review` 或 `failed`。
5. `INGEST`：只在所有 QC（包括独立来源投影的最终保真门禁）通过后更新原 source 页的 `derived_manifest`、`derived_transcript`、适用译文路径（全文译文同时登记 Markdown 和 PDF）、`derived_status` 和 `derived_last_verified`。Derived finalizer 只能同步 derived 元数据，不得改变 `source_count` 或 confidence。

所有 derived Markdown 必须 `graph-excluded: true`。完整契约采用 personal-knowledge-base skill 的 `references/pdf-derived-ingest.md`。

个人写作流程：

- 不写客观 Summary。
- 立场写入相关 concept 页 `## My Position`，标注「个人认知」。
- 不增加外部 `source_count`。
- 引用外部来源时，尝试链接已有 source 页。

## QUERY -> REVIEW -> PROMOTE

触发词：直接提问、「根据我的知识库」、`review output`、`promote`、`提升回答`、`沉淀回答`

核心边界：回答、output、synthesis 和回答触发的 concept/entity 更新都是二阶产物，不是独立来源。不得把它们创建为 source 页，也不得因此增加 `source_count` 或提高 confidence。

1. 若问题涉及用户偏好、项目状态或近期上下文，先读 `context/`。
2. 优先执行 `qmd query "<问题>" --json` 获取 top 5；失败则读 `wiki/index.md` 并用 `rg` 搜索。
3. 完整读取相关页面，不只依赖搜索片段。
4. 合成答案；每个知识性核心结论必须溯源到具体 `wiki/sources/<slug>.md`，并标注 confidence、分歧和局限。
5. 完成回答后判断是否值得复用。只有多个来源形成了可复用的综合结论、比较、框架或稳定决策，且核心结论能逐条追溯到 source 页、未来可能再次用于查询或项目决策时，才提示用户：「这个回答适合沉淀，是否写入 output 并执行 Review？」单一事实、临时状态、格式转换、无来源推断和普通闲聊不提示保存。
6. 用户确认前不得创建 output、修改 index 或追加 `query` 日志；用户拒绝或未确认时不落盘。用户也可以在原始请求中明确要求保存，以直接完成确认。
7. 用户确认后写入 `wiki/outputs/YYYY-MM-DD-<topic>.md`，frontmatter 含 `graph-excluded: true`。output 至少包含：问题、简短结论、依据及 source 链接、反例/矛盾与局限、Confidence Notes、建议沉淀位置。更新 index 的 Outputs 或 Recent Outputs，追加 `query` 日志，不要直接更新 Recent Synthesis。随后自动执行 REVIEW：检查可复用性、来源追溯、反证和证据缺口，在 output 中标注建议去向；拟更新 concept/entity 时，先按英文 slug 和 aliases 查重。
8. 默认不自动 PROMOTE。只有用户明确要求提升，或当前任务已明确授权时，才按以下规则处理：

| 回答类型 | 处理位置 |
|---|---|
| 多个独立来源支持的新结论、比较、框架或跨来源连接 | `wiki/synthesis/` |
| 对既有定义或实体信息的补充、修正 | 对应 concept/entity，并追加 Evolution Log |
| 证据不足但值得追踪的问题 | `wiki/QUESTIONS.md` |
| 用户确认的偏好、项目决策、近期状态 | `context/` |
| 单次问答、无来源推断、临时格式化内容 | 保留在 outputs 或不落盘 |

9. 保留原 output 作为候选答案和审计记录，并注明提升目标。每次提升追加日志：`YYYY-MM-DD HH:MM | promote | wiki/outputs/<file>.md -> <target>`。只有实际生成 synthesis 时，才更新 Recent Synthesis。

输出格式：

- 普通问题：Markdown 正文
- 比较类：Markdown 表格
- 演示类：Marp 幻灯片
- 趋势类：Python matplotlib 代码块
- 清单类：结构化列表

## LINT

触发词：`lint`、`检查`、`健康检查`

1. 运行 `scripts/lint.py`。
2. 把报告写入 `wiki/outputs/lint-YYYY-MM-DD.md`，frontmatter 含 `graph-excluded: true`。
3. 若 qmd 可用，执行 `qmd status`；索引落后时执行 `qmd update` 并记录。
4. 展示摘要，询问是否修复。

## REFLECT

触发词：`reflect`、`综合分析`、`发现规律`

1. 先找反证。找不到反证时，在 Limitations 写明「回音室风险」。
2. 扫描 concepts、entities、sources、synthesis，识别模式、空白、矛盾和新问题。
3. 对有证据支撑的候选项，完整读取相关页面并写入 `wiki/synthesis/<topic>-synthesis.md`。
4. 输出 gap report 到 `wiki/outputs/gap-report-YYYY-MM-DD.md`。
5. 更新 `wiki/overview.md`、`wiki/index.md` 和 `wiki/log.md`。

## ADD-QUESTION

触发词：`我想搞清楚`、`add question`、`记录一个问题`

1. 规范化问题。
2. 追加到 `wiki/QUESTIONS.md`：

```markdown
- [ ] 问题内容（opened YYYY-MM-DD）
```

3. 追加 `wiki/log.md`。

## MERGE

触发词：`merge`、`去重`

1. 先提出合并方案，等待用户确认。
2. 主 slug 保留英文。
3. aliases、Key Points、Sources、Evolution Log 做并集去重。
4. 如果 My Position 两页都有，先展示差异再合并。
5. 被合并页面替换为 redirect：

```markdown
redirect: [[main-slug]]
```

6. 更新 wikilinks。
7. 记录 `wiki/log.md`。

## Source Integrity

- re-ingest：若 lint 报告 `SOURCE MODIFIED`，重新摄入来源并更新所有受影响页面。
- 来源超过 2 年时标注 `possibly_outdated: true`。
- 矛盾来源必须在 source 页和 concept 页显式记录。
- PDF derived 必须验证 raw SHA、manifest raw identity 和每个 artifact SHA；source 页与 manifest 状态不一致时拒绝读取。
- PDF 是原始证据；transcript 与译文共享同一 source identity，只是辅助阅读层。

## 远程只读访问（可选）

- 初始化时先向用户说明 MCP 与 GPT Actions + AI Search 的差异并等待选择，不强制迁移或关闭旧路线。
- 使用 skill 中对应配置指南，Gateway 代码与知识库分仓；两条路线的 Worker、域名、KV 和客户端凭据独立。
- MCP 支持 knowledge/evidence/literature/context，返回 keyword 模式及完整 commit；日记只在 include_diary=true 时检索。
- 原 Actions 模板保留 AI Search、三个只读 Action、签名 webhook 与续跑 Cron；当前未接入 literature。include_context=true 追加历史日记，false 仍检索稳定 Context。
- source、raw、manifest 和 artifact 在同一 commit 核验。derived 不进入默认检索，只从核验接口分页读取；任一级失败拒绝返回。
- 远程助手只读，不写日记、画像或 Wiki；请求更新时生成草稿交给本地 Agent。管理凭据和管理端点不暴露给客户端。
- 部署成功、缓存完成、匿名 401 不等于授权客户端可读；必须完成真实查询、原文/摘要分页、范围和版本验收，缺少权限则标未验证。

## 文档维护

- 当知识库操作规则变化时，同步更新已有 README；literature 说明维护在 literature/README.md，不新建重复 USER_GUIDE。
- 当 Context 目录、分类或更新规则变化时，同步更新本节和已有 Context 说明。
````
