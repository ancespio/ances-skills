# PDF Derived 摄入规范

## 目录

1. [目标与证据边界](#目标与证据边界)
2. [摄入前向用户确认](#摄入前向用户确认)
3. [目录与文件契约](#目录与文件契约)
4. [工具选择](#工具选择)
5. [PREPARE -> DERIVE -> QC -> INGEST](#prepare---derive---qc---ingest)
6. [转录与翻译规则](#转录与翻译规则)
7. [质量门槛](#质量门槛)
8. [最终事实保真门禁](#最终事实保真门禁)
9. [检索与 Gateway](#检索与-gateway)
10. [失败与回退](#失败与回退)

## 目标与证据边界

PDF 仍是唯一原始证据。`transcript.md` 是方便 LLM 阅读、引用和定位的主要全文层；中文摘要和全文译文只是辅助阅读层。PDF、转录和译文共享同一个 source identity：

- 不为转录或译文新建 source 页。
- 不因转录、OCR、翻译或回答次数增加 `source_count` 或 confidence。
- source 页继续指向 raw PDF，同时登记 derived 路径和状态。
- 所有 derived Markdown 必须 `graph-excluded: true`。
- 只有 raw 哈希、manifest identity 和目标 artifact 哈希全部一致，才可把 derived 视为可用阅读层。

## 摄入前向用户确认

用户给出 PDF 或要求批量摄入 PDF 时，先说明并确认：

1. **文件与权限**：PDF 已放入 `raw/pdfs/`，raw 保持只读；若文件受密码保护，要求用户先提供可读取副本，不尝试绕过保护。
2. **代表性与版式**：首次配置准备 2-3 份代表性 PDF，至少覆盖常见单栏、双栏、扫描/OCR 或复杂表格中的实际类型。
3. **语言策略**：所有文章默认生成中文辅助摘要；中文原文只生成摘要，非中文 PDF 写入 `abstract.zh-CN.md`。全文译文会显著增加成本和审校量；不超过 80,000 字符且不超过 30 页的短篇或常规篇均询问并建议翻译，超长篇（超过任一阈值）建议只保留摘要，只有用户明确坚持才全文翻译。
4. **术语偏好**：询问是否有固定译法；若无，先读取现有 concept/entity 的 `title` 与 `aliases` 生成术语表。
5. **存储成本**：完整解析产物、页面图片和中间文件可能明显大于原 PDF。若启用 Git，同用户确认 Git LFS 和仓库容量。
6. **运行环境**：优先使用项目内 Python 3.10-3.12 环境；先检测 MinerU、Docling、OCR 与模型缓存，不全局安装，不重复安装已有依赖。

低风险默认值：MinerU 主用、Docling 回退、自动判断 OCR、只生成摘要译文、保留完整解析产物。

## 目录与文件契约

```text
wiki/derived/pdfs/<source-slug>/
├── transcript.md
├── abstract.zh-CN.md
├── translation.zh-CN.md
├── <paper-title>-中英对照稿.pdf
├── manifest.json
├── assets/
└── intermediate/<engine>/
```

- `transcript.md`：规范化全文，保留标题层级、公式、表格、引用、图片链接和 `<!-- page: N -->` 页锚。
- `abstract.zh-CN.md`：非中文来源的摘要译文；中文来源不创建。
- `translation.zh-CN.md`：只有用户明确授权后才创建的逐段中英对照全文稿。
- `<paper-title>-中英对照稿.pdf`：文件名使用 source 页论文标题；与 Markdown 内容一致、经逐页视觉检查的双语 PDF 成品。旧 `translation.zh-CN.pdf` 仅兼容既有目录。
- `manifest.json`：记录 raw identity、解析器、页数、语言、质量状态、翻译状态、warnings 和所有 artifact 的 SHA-256。
- `assets/`：转录实际引用的图片和图表。
- `intermediate/<engine>/`：解析器的可审计输出，不作为主要阅读入口。

推荐把运行环境和缓存放在 `.local/pdf-ingest/`，并忽略 `.venv/`、`cache/`、`work/`。若项目使用 Git，`assets/`、`intermediate/` 和较大的翻译 PDF 使用 Git LFS；模型、缓存、日志和临时 work 不进 Git。

### `transcript.md` 最小 frontmatter

```yaml
---
type: derived-transcript
date: YYYY-MM-DD
source_slug: "source-slug"
raw_file: "raw/pdfs/source.pdf"
raw_sha256: "<64-char-hex>"
language: "en"
generator: "mineru"
generator_version: "<version>"
generated_at: "<ISO-8601>"
ocr_used: true | false | unknown
quality_status: needs-review | pass | failed
graph-excluded: true
---
```

### 译文最小 frontmatter

```yaml
---
type: derived-translation
date: YYYY-MM-DD
source_slug: "source-slug"
derived_from: "transcript.md"
raw_file: "raw/pdfs/source.pdf"
raw_sha256: "<64-char-hex>"
source_language: "en"
target_language: "zh-CN"
translation_scope: "abstract" # 或 full
translator: "llm-agent"
generated_at: "<ISO-8601>"
glossary_sources:
  - "wiki/concepts/example.md"
quality_status: needs-review | pass | failed
graph-excluded: true
---
```

## 工具选择

| 顺序 | 工具 | 适用场景 | 处理方式 |
|---|---|---|---|
| 1 | MinerU | 论文、单栏/双栏、公式、表格、混合文本与图片 | 默认主流程，优先使用本地 pipeline 与自动 OCR |
| 2 | Docling | MinerU 失败、结构严重错乱、特定表格或版式表现更好 | 使用 Markdown/JSON 输出作为回退 |
| 3 | 人工/视觉复核 | 两个解析器都无法可靠恢复文字，或关键公式/表格不可判定 | 标记 failed/needs-review，停止知识提升并向用户报告 |

先检查已有项目依赖。不要因为 CLI 不在 PATH 就重复安装：先检查项目 venv、局部 npm/Python 目录和 wrapper。新建环境时固定依赖版本并保存 lock/requirements 记录。

## PREPARE -> DERIVE -> QC -> INGEST

### 1. PREPARE

1. 确认 PDF 位于 `raw/pdfs/` 且只读。
2. 读取或创建对应 source slug；重摄入时复用已有 slug。
3. 计算 raw SHA-256，并与已有 source 页核对。
4. 检查目标 `wiki/derived/pdfs/<slug>/` 是否已存在。不得静默覆盖；先比较 raw hash、manifest 和生成版本，再提出重建方案。
5. 检测 Python、MinerU、Docling、模型缓存、磁盘空间和 Git LFS。

### 2. DERIVE

1. 在临时 work 目录运行 MinerU，不直接写最终目录。
2. 失败或关键结构不可用时改用 Docling；保留实际使用引擎和版本。
3. 规范化输出：清理非法控制字符，重写图片相对链接，注入连续页锚，复制完整 engine 产物。
4. 检测语言。所有文章默认生成中文辅助摘要；非中文 PDF 写入 `abstract.zh-CN.md`，中文原文生成同语言摘要。生成全文译文前，按短篇、常规篇、超长篇规则给出对应建议并询问用户。
5. 生成 manifest，逐个记录除 manifest 自身外的 artifact path、bytes 和 SHA-256。

### 3. QC

1. raw SHA 必须与 PREPARE 记录一致。
2. PDF 页数必须与 manifest `page_count` 一致，页锚必须从 1 连续到末页。
3. 检查所有本地图片链接存在，公式与表格不是空占位。
4. 每份文档至少抽查首、中、尾页面；双栏论文检查阅读顺序，扫描件检查 OCR 错字和乱码。
5. 比较标题、作者、摘要、章节、参考文献和关键数字；译文抽查术语一致性与否定关系。
6. 执行[最终事实保真门禁](#最终事实保真门禁)。只有人工/结构检查和最终门禁都通过才设置 `quality_status: pass`；否则保持 `needs-review` 或 `failed`。MinerU 与 Docling 均失败时停止 INGEST 的知识提升部分。

## 最终事实保真门禁

`output-fidelity-lock` 是本流程的必需依赖，同时保持独立安装能力。进入首次 PDF DERIVE/QC 时若缺失，按 skill 的依赖规则从 `$skill-installer` 自动安装为 sibling skill。安装目标优先使用当前用户或项目规则已声明的 skills 根目录，必要时解析 AI Toolbox 的运行镜像到正式管理目录；没有任何用户定义时才回退至 `$CODEX_HOME/skills`，未设置时为 `~/.codex/skills`。本 skill 同时附带项目门禁脚本与 `fidelity_patterns/`，新建知识库时应复制到目标仓库的 `scripts/`；已有知识库优先复用其经过验证的项目版本。脚本将所在 `scripts/` 的父目录解析为知识库根目录，不要从 skill 安装目录直接运行。

使用通用 `output-fidelity-lock` skill 的不变量识别与绑定校验能力，但以 KnowledgeBase 项目包装脚本固定参考来源、profile、raw identity 和放行状态。门禁只检查可识别的编号、数据、单位、名称及绑定，不证明全文 OCR 准确、语义完整或 PDF 原件正确，不能替代首/中/尾页目视抽查、双栏顺序、图片链接、公式、表格、引用和译文语义检查。

先在 `transcript.md` 最终落盘后执行 finalizer 的 `needs-review` 阶段，使页锚和 frontmatter 规范化；随后 verifier 检查 transcript 但不修补或重写它。这样校验器不会在核验时静默改动待检内容。verifier 会写入审计报告和 manifest 证据：

```powershell
& .\.local\pdf-ingest\.venv\Scripts\python.exe scripts\finalize_pdf_derivative.py wiki\derived\pdfs\<source-slug> --quality-status needs-review
& .\.local\pdf-ingest\.venv\Scripts\python.exe scripts\verify_pdf_fidelity.py wiki\derived\pdfs\<source-slug>
```

脚本从 raw PDF 的原生文本层独立生成参考投影（pypdf），分别保存投影元数据、事实清单、校验报告和 gate 报告；不会使用 `transcript.md` 生成参考事实。默认加载学术与通用 profile；仅生物医学文献需要时附加 `--profile biomedical`。返回码：`0` 为门禁通过，`1` 为发现错误，`3` 为有无法核验范围。出现后二者时不能设 `quality_status: pass`。Agent 不得停在报告错误：应逐项对照独立参考投影，自动修正能唯一确定的 `transcript.md` 错误（如误抄数字、单位、名称或字段绑定），然后按下方重跑流程复验；只改 derived 输出，不改 raw、source 页、参考投影或事实清单来消除差异。若来源投影自身有疑问、可能有多个正确值或 OCR 区域无法辨认，不猜改，保持 `needs-review` 并标出问题。扫描页、图像代码或其他原生文本未覆盖的内容，可从 raw PDF 使用另一 OCR 引擎或经人工逐页核验生成独立 UTF-8 Markdown，带连续 `<!-- page: N -->` 页锚后重跑：

```powershell
& .\.local\pdf-ingest\.venv\Scripts\python.exe scripts\verify_pdf_fidelity.py wiki\derived\pdfs\<source-slug> --reference-projection .local\pdf-ingest\work\<independent-reference>.md
```

外部参考文件必须位于 `wiki/derived/` 之外，不能与 transcript 相同或字节相同；脚本将其复制到审计包并记录 basename、raw SHA、页数与投影 SHA。它不能证明文件真实来自独立 OCR/人工复核，执行者必须确认其依据是 raw PDF，而不是从候选 transcript 回抄。参考页锚缺失、乱序、空白，或可识别不变量为空时仍不能 pass。

修正后须重新读取 transcript，并重新执行 `needs-review` 规范化与 verifier。既有 fidelity 报告会阻止覆盖；按项目备份/审计规则保留上一轮报告后，再在复验命令中使用 `--overwrite`。若仍有可确定的错误，继续修正并复验。只有门禁返回 0 且其余人工/结构 QC 通过后，才运行 finalizer 放行：

```powershell
& .\.local\pdf-ingest\.venv\Scripts\python.exe scripts\finalize_pdf_derivative.py wiki\derived\pdfs\<source-slug> --quality-status pass
```

`finalize_pdf_derivative.py` 会复核报告、投影、事实清单、raw 与 transcript 的 SHA-256 绑定，并拒绝过期或不完整报告。已有报告默认不覆盖；只有检查旧报告并确认重跑后才使用 `verify_pdf_fidelity.py --overwrite`。finalizer 只同步 source 页的 derived 路径与状态，并强制保护 `source_count` 和 confidence 不变。之后由 `scripts/lint.py` 再验证完整证据包与 artifact 清单。

### 4. INGEST

1. 创建或更新原 source 页，不新建 derived source。
2. 追加 `derived_manifest`、`derived_transcript`、适用的译文路径、`derived_status` 和 `derived_last_verified`。若由维护脚本处理，finalizer 在核验 raw SHA-256 后同步这些可验证路径和状态；仅修复历史元数据时使用 `--sync-source-only`。
3. 以 raw PDF 为证据提取或更新 concept/entity；derived 仅作为读取层。
4. 不因 derived 改变任何 `source_count` 或 confidence。
5. 更新索引、日志和 qmd；默认 collection 排除 derived，独立 collection 仅供显式全文读取。

## 转录与翻译规则

- 优先忠实保留原文，不在 transcript 中“润色”作者表达。
- 保留公式、脚注、引用编号、表格标题、图注、原始术语和页锚。
- 翻译前扫描 `wiki/concepts/*.md` 与 `wiki/entities/*.md` 的 `title`/`aliases`，生成术语表并在译文 frontmatter 记录来源。
- 用户明确要求或确认全文翻译后，按每篇 PDF 派发一个子 Agent，并显式附加 `bilingual-paper-pdf:paper-bilingual-pdf` skill。默认模型为 `gpt-6-luna`，`reasoning_effort=max`；这是快速/低成本模型档，不另设未受工具支持的“快速模式”参数。长文按该 skill 的 PDF 流程分段处理。skill 或模型不可用、或无法可靠完成时停止并说明，不静默改用主 Agent、Codex CLI 或其他模型。
- 子 Agent 输入包括 raw PDF、规范化 `transcript.md`、concept/entity 术语表和两个明确目标路径：`wiki/derived/pdfs/<source-slug>/translation.zh-CN.md` 与 `wiki/derived/pdfs/<source-slug>/<paper-title>-中英对照稿.pdf`。Markdown 按原文段落后紧跟对应中文译文的方式逐段对照；PDF 必须由同一双语内容排版。保留章节顺序、`<!-- page: N -->` 锚、公式、表格结构与数值、图片相对链接、图注、引用编号和参考文献原文；首次出现关键术语采用“中文译名（Original Term）”。
- 提示词版本固定为 `kb-pdf-full-zh-v1`。子 Agent 仅创建或修改上述两份译文文件，不修改 raw、source 页、manifest、concept/entity 或其他文件；主 Agent 在翻译完成后登记两个 artifact 的 SHA 与元数据并运行全部 QC。Markdown frontmatter 和 manifest `translation_metadata` 记录 `model: gpt-6-luna`、`reasoning_effort: max`、`call_method: subagent+bilingual-paper-pdf`、`prompt_version: kb-pdf-full-zh-v1` 和 ISO 8601 `generated_at`。若实际调用参数不同，必须记录实际值，不得伪报默认值。
- 子 Agent 任务提示词必须注明：本次是用户明确授权的 `bilingual-paper-pdf` 工作流任务；附加并遵循该 skill 的论文 PDF 流程；将实际 raw/transcript/glossary 路径、source slug、raw SHA、生成时间和两个目标文件路径传入；两份译文先标为 `needs-review`，不得自行宣称 `quality_status: pass`。提示词版本号对应本规则与上述输出契约；规则变化时递增版本。
- 项目脚本 `scripts/translate_pdf_derivatives.py` 仅生成中文摘要；全文翻译入口已禁用，`--full-translation` 会明确报错并指向子 Agent 工作流。

子 Agent 执行提示词至少明确：

```text
你是 KnowledgeBase PDF 全文翻译子 Agent。义人已明确要求使用 bilingual-paper-pdf 工作流；请执行已附加的 paper-bilingual-pdf skill，并同时交付知识库要求的中英对照 Markdown 与 PDF。

源 PDF：<raw PDF path>
规范化转录：<transcript.md path>
术语表：<concept/entity title 与 aliases>
Markdown 目标：wiki/derived/pdfs/<source-slug>/translation.zh-CN.md
PDF 目标：wiki/derived/pdfs/<source-slug>/<paper-title>-中英对照稿.pdf

完整翻译 transcript，不得总结或删减。Markdown 按“每个原文段落后紧跟对应中文译文”逐段配对；PDF 必须与 Markdown 使用相同的双语内容和顺序。严格保留章节及段落顺序、页锚、公式、表格结构与数据、图片相对链接、图注、引用编号和参考文献原文；术语按术语表统一，重要术语首次出现时保留英文原词。只创建或修改这两个目标译文文件，不改 raw、source 页、manifest 或其他知识页，不得标记 quality_status: pass。Markdown frontmatter 写入实际的 model、reasoning_effort、call_method、prompt_version=kb-pdf-full-zh-v1、generated_at、raw_sha256、source_slug、`paired_pdf: <paper-title>-中英对照稿.pdf` 和 graph-excluded: true。完成后报告两个实际产物路径与未能确定的部分，不声称项目级 QC 已通过。
```
- 首次出现的关键术语采用“中文译名（Original Term）”；技术名、量表名、模型名可保留英文。
- 译文不得消除原文的不确定性、否定、条件或分歧。
- 回答引用仍指向 source 页和 raw identity；可附 derived 路径帮助定位，但不能把译文当作新证据。

## 质量门槛

通过状态至少满足：

- raw、source、manifest 的 SHA identity 一致。
- manifest 记录的所有 artifact 均存在，bytes 与 SHA-256 一致，且没有未登记产物。
- derived Markdown 均 `graph-excluded: true`。
- 页锚数量和顺序与 PDF 页数一致。
- 独立原文投影与 transcript 的最终保真 gate 为 pass，原文、投影、manifest、校验报告和最终 transcript 的 SHA-256 链完整；无不变量覆盖或不可核验页面时不能 pass。
- 图片链接无断裂；关键表格、公式、章节和参考文献可读。
- source 页 derived 状态与 manifest 一致。
- lint 包含正常和篡改回归测试。

## 检索与 Gateway

本地 qmd 推荐配置：

- 普通 `wiki` collection 忽略 `derived/**`。
- 建立 `derived` collection，设置 `includeByDefault: false`，并忽略 `**/intermediate/**`。
- 默认 Query 只检索 source/concept/entity/synthesis/context；需要逐行核对 PDF 时显式选择 `derived`。
- 安全查询入口在 hybrid 超时或失败后降级到 BM25，再降级到 `rg`；每次返回实际模式和原因。默认 `rg` 同样排除 derived。

两条远程路线都不把 derived 放进默认检索。先调用 `getVerifiedSource` 查看 `availableTextVariants`。
GitHub MCP 使用 `getVerifiedSourceText` 工具，传 slug、variant、from_line、max_lines
及查询返回的完整 commit；原 GPT Actions 使用下面 HTTP 接口。MCP 返回 keyword
检索模式，不是语义索引。完整配置流程见 [远程路线选择](remote-access.md)。

```http
GET /v1/sources/{slug}/text
    ?variant=original|zh-abstract|zh-full
    &from_line=1
    &max_lines=200
```

Worker 必须在同一个 synced commit 校验 source raw SHA、manifest raw identity 和目标 artifact SHA，分页响应返回 raw/derived 路径与哈希、生成时间、commit、warnings 和下一行位置。

## 失败与回退

- **模型或依赖缺失**：报告缺失项和预计影响，获得授权后只安装到项目内环境。
- **MinerU 失败**：保留诊断信息，使用 Docling 重试。
- **两者均失败**：manifest 标记 failed，source 页记录状态，不创建/更新知识结论。
- **页锚、表格或图片不完整**：保持 needs-review，不以“有大部分文字”为由通过。
- **译文不确定**：保留原始术语并标记待审，不自造确定译名。
- **已有 derived 与 raw hash 不同**：视为需要重建，不覆盖旧产物，先按项目备份和确认规则执行。
