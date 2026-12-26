# Ances Skills

我在真实工作流中持续使用和迭代的一组 AI Skills。每个 skill 都是可独立安装的结构化指令集，尽量把复杂任务变成可重复、可审查、可验证的工作流。

[![License](https://img.shields.io/badge/License-MIT-3B82F6?style=for-the-badge)](./LICENSE)
[![Skills](https://img.shields.io/badge/Skills-6-10B981?style=for-the-badge)](#skills)
[![Codex](https://img.shields.io/badge/Codex-Skills-111827?style=flat-square&logo=openai&logoColor=white)](https://developers.openai.com/codex/)

这些 skill 主要面向 Codex；核心规则和参考资料采用 Markdown，也便于迁移到其他支持 `SKILL.md` 的 Agent 环境。

## 目录

| Skill                                              | 一句话说明                                               | 文档                                         |
| -------------------------------------------------- | -------------------------------------------------------- | -------------------------------------------- |
| [personal-knowledge-base](./personal-knowledge-base/) | 可追溯知识库、文献整理和个人时间线；可选 MCP 或 GPT Actions 远程只读接入 | [使用说明](./personal-knowledge-base/README.md) |
| [output-fidelity-lock](./output-fidelity-lock/) | 校验并自动修正有明确来源依据的转写、译文和数据事实偏差 | [SKILL.md](./output-fidelity-lock/SKILL.md) |
| [local-video-subtitle](./local-video-subtitle/) | 本地 Whisper 转写、人工校订、硬字幕压制与可选合并 | [SKILL.md](./local-video-subtitle/SKILL.md) |
| [multimodal-evidence](./multimodal-evidence/) | 统一多模态证据提取与独立外部核验协议 | [SKILL.md](./multimodal-evidence/SKILL.md) |
| [pptx-workshop](./pptx-workshop/) | 策划并制作图片版 PPT，以及模板填充、严格重建和续写修改可编辑 PowerPoint | [SKILL.md](./pptx-workshop/SKILL.md) |
| [tracelight](./tracelight/) | 从 Logo 笔画反推分镜，配准实拍背景并合成跨场景连续描线短片 | [中文指南](./tracelight/references/engine.md) · [English](./tracelight/references/quickstart.en.md) |

## 安装方式

安装前先检查适用的项目/全局 `AGENTS.md`、用户画像或 AI Toolbox 设置，按其中明确指定的 skills 根目录安装；未定义时才使用 `$CODEX_HOME/skills`，若未设置则使用 `~/.codex/skills/`。

新设备安装个人知识库时，建议在同一次安装中把两个目录作为独立 skills 安装：

```text
使用 $skill-installer 从 ancespio/ances-skills 安装 personal-knowledge-base 和 output-fidelity-lock 两个目录，放在刚才解析出的 skills 根目录中。
```

如果只安装 `personal-knowledge-base`，它会在首次 PDF 转录/翻译流程开始前自动补装 `output-fidelity-lock`。用户配置的集中目录优先于 Codex 默认目录；安装器不会自动猜测 AI Toolbox 路径。

也可以单独安装 `personal-knowledge-base`：

```text
使用 $skill-installer 安装：https://github.com/ancespio/ances-skills/tree/main/personal-knowledge-base
```

安装多模态证据 skill：

```text
帮我安装这个 skill：https://github.com/ancespio/ances-skills/tree/main/multimodal-evidence
```

也可以显式指定：

```text
使用 $skill-installer 安装：https://github.com/ancespio/ances-skills/tree/main/multimodal-evidence
```

安装输出保真校验 skill：

```text
帮我安装这个 skill：https://github.com/ancespio/ances-skills/tree/main/output-fidelity-lock
```

`output-fidelity-lock` 也可以独立安装和调用：

安装 PPTX Workshop：

```text
帮我安装这个 skill：https://github.com/ancespio/ances-skills/tree/main/pptx-workshop
```

安装本地视频字幕：

```text
帮我安装这个 skill：https://github.com/ancespio/ances-skills/tree/main/local-video-subtitle
```

安装 TraceLight

```text
使用 $skill-installer 安装 https://github.com/ancespio/ances-skills/tree/main/tracelight
```

## Skills

### tracelight（Logo 跨场景描线动画）

TraceLight 将标志拆成笔画，按故事节奏分配到镜头，再将照片中的物体轮廓对齐笔画。镜头切换时保留已经画出的线条，结尾可淡入完整字标并将最后一帧嵌入 MP4 封面。

```text
使用 $tracelight 为我的 Logo 设计一段跨场景连续描线动画。
先给出意象与笔画的对应关系，再用叠图检查对齐，最后合成带定场的短片。
```

内置山峰、湖面与太阳的六秒示例。准备 Python 3.10+、NumPy、Pillow、OpenCV、FFmpeg 和 ffprobe 后，在仓库根目录运行以下命令。请为输出选择未使用的目录。

```sh
python tracelight/scripts/demo.py ../ridge
python tracelight/scripts/render.py ../ridge/graph.json ../ridge/plan.json ../ridge/film.mp4
python tracelight/scripts/cover.py ../ridge/film.mp4 ../ridge/release.mp4
```

基础示例可在 CPU 上离线运行。图生视频可选用本地 Wan VACE 权重或导入已有视频。复杂纹理需人工复核，纯点阵配准需提供目标点位。

[Skill 入口](./tracelight/SKILL.md) · [项目格式与配准](./tracelight/references/engine.md) · [English quickstart](./tracelight/references/quickstart.en.md) · [上游项目与许可](./tracelight/references/upstreams.md)

### pptx-workshop（策划与演示文稿工作台）

用户只需说明“根据资料从 0 制作”“按原生模板填充”“图片/PDF 重建”“参考稿制作新稿”或“续写/修改已有 PPT”中的一种场景。场景 1 和场景 3 先各做一次覆盖全量页面的无风格版式预览并确认，随后分别原样执行内置 GordenImagePPTGen A1–A5 或 GordenImage2PPTX B0–B9；不再叠加父流程自己的 A/B/C 风格或逐区域重建门。内置 27 项完整素材库仍保留为可选参考。场景 1 交付逐页 PNG 与图片型 PPTX；若还需要可编辑版本，再以这些 PNG 单独启动场景 3。每个生成的 PPTX 都必须真实渲染、逐页检查并绑定 `visual_qa.json`。

→ [SKILL.md](./pptx-workshop/SKILL.md)

### multimodal-evidence（多模态证据）

定义“客观证据提取”和“独立外部核验”的统一能力协议，并通过 runtime router 选择宿主原生视觉能力、Gemini CLI、Antigravity CLI 或其他兼容后端。

它支持：

- 从图片、截图、PDF 指定页面、图表、流程图和设计稿中提取原文、布局、表格和不确定项。
- 使用统一 `EvidencePackage` 结构，让主 Agent 不依赖具体后端的输出格式。
- 将文件提取（`extraction`）与联网核验（`verification`）分开，普通 OCR 默认不联网。
- 在主 Agent 已具备可靠原生多模态能力时避免重复调用。
- 对 Gemini CLI、agy 的认证、权限、空输出、超时和降级路径进行明确约束。
- 对网络核验设置公共 HTTPS、来源优先级、查询脱敏和搜索/抓取预算。

当前账号路由注意：个人 Google AI Pro/Ultra 和 Gemini Code Assist Individuals 的 Gemini CLI OAuth 已迁移到 Antigravity；这类账号应先在交互式终端运行 `agy` 完成登录，再使用 agy 的无头适配器。Gemini CLI 仍可通过 Gemini API Key、Vertex AI 或受支持的企业账号使用。

常见触发方式：

```text
使用 $multimodal-evidence 提取这张图片中的客观证据
再用另一个视觉后端独立复核这页 PDF
核对截图中的公开版本号和官方出处
```

→ [SKILL.md](./multimodal-evidence/SKILL.md)

### personal-knowledge-base（个人知识库）

> 依照Karpathy的[LLM wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)思想，把散落的原始材料变成可追溯、可链接、可持续维护的个人 Wiki。

这个 skill 把个人知识库视为长期积累的持久化产物：人负责收集来源和提出问题，Agent 负责维护结构化 Wiki、来源账本、概念链接、综合分析和健康检查；同时用日记维护个人跨项目的全局时间线，用项目画像维护链接到日记的精简项目时间线。

希望将LLM作为编译器而非仅仅作为查询器来构建知识库，而不是直接切分向量化（甚至不需要向量化），模型越智能，Prompt越合理，编译出来的wiki就越有用。

它支持：

- 从零建立 raw、wiki、context 与用户主导的 literature 整理层。
- 设计项目级 `AGENTS.md` 或 `CLAUDE.md` 操作契约。
- 摄入文章、剪藏、PDF 摘要和个人写作，同时保留来源哈希。
- 将单栏、双栏、扫描版和复杂版式 PDF 转录为可校验的 `wiki/derived/` Markdown，MinerU 主用、Docling 回退。
- 为非中文 PDF 生成中文摘要；用户确认全文翻译后，由 `gpt-6-luna` / `max` 子 Agent 使用 `bilingual-paper-pdf` 工作流生成逐段中英对照 `translation.zh-CN.md` 与对应 PDF，并执行完整 QC。转录和译文不增加来源计数。
- 根据本地 Wiki 查询并输出可追溯答案。
- 执行 LINT、REFLECT、ADD-QUESTION 和 MERGE 工作流。
- 使用 qmd 搜索，并在不可用时降级到 `rg` 和索引文件。
- 隔离普通知识检索与 derived 全文读取，支持 hybrid -> BM25 -> `rg` 的安全降级。
- 管理 source integrity、矛盾记录和 confidence。
- 在 literature 中自由整理多篇文献；Agent 编辑须明确授权，只有指定摄入才更新 Wiki。
- 核验来源的作者、版本、摘要与详细 metadata，保留依据和冲突，不凭空补全。
- （可选）自主选择 GitHub 单仓只读 MCP 或原有 GPT Actions + Cloudflare AI Search，两条路线均附逐步部署与验收指南。
- （可选）通过只读 Gateway 按需分页读取经过 raw、manifest 和 artifact 哈希校验的 PDF 转录与译文。

常见触发方式：

```text
帮我创建一个个人知识库
摄入 raw/clippings/example.md
摄入 raw/pdfs/example-paper.pdf，先转录并质检，只生成中文摘要
根据我的知识库回答这个问题
检查一下知识库健康状况
综合分析已有笔记，寻找矛盾和知识空白
Ask to GPTs：我最近关注的内容有什么新的进展吗？跟知识库已有内容有冲突吗？
```

→ [项目说明](./personal-knowledge-base/README.md) · [SKILL.md](./personal-knowledge-base/SKILL.md)

### output-fidelity-lock（输出保真校验）

在 PDF/文档转写、翻译、改写、表格搬运和结构化输出时，保护可识别的不变量并校验它们是否丢失、改动、错绑或被凭空新增。支持通用与学术、生物医学 profile，也可先保护标记、生成后恢复并核对绑定。

它用于检查具体事实，不代替来源真实性判断、全文语义校对或视觉 OCR 检查。PDF 必须以独立于候选转写的原文投影为参考；没有可核验的原文范围时不得报告完全通过。

```text
使用 $output-fidelity-lock 检查这份译文中的编号、关键数字、单位和表格值是否与原文一致。
先保护输入中的标识符和数据，完成改写后恢复并校验实体和值的绑定。
```

→ [SKILL.md](./output-fidelity-lock/SKILL.md)

### local-video-subtitle（本地视频字幕）

对本地视频执行 Whisper 转写，生成带时间码的可编辑校订稿；人工核对后自动生成 SRT、烧录硬字幕、检查输出规格，并可按需合并成片。源媒体默认只在本地处理；模型缓存缺失时，下载权重前需获得用户授权，不自动安装依赖。

```text
使用 $local-video-subtitle 给本地视频转写并压制字幕，先生成待校订稿。
```

→ [SKILL.md](./local-video-subtitle/SKILL.md)

## 设计原则

- 原始来源默认只读，知识层由 Agent 维护。
- 重要结论必须能够追溯到来源。
- 个人观点与外部证据分开记录。
- 先报告再执行大范围修复、合并、删除或重写。
- 使用渐进式披露：核心流程放在 `SKILL.md`，详细模板放在 `references/等附属文件夹`。

## 许可证

仓库自有内容采用 [MIT License](./LICENSE)。`pptx-workshop` 直接嵌入的第三方 Gorden 原版流程与风格参考保留各自授权和署名边界，不纳入本仓库的统一 MIT 再授权；复用或公开再发布前必须阅读 [Gorden NOTICE](./pptx-workshop/GORDEN_NOTICE.md) 与 [风格库 NOTICE](./pptx-workshop/assets/style-library/NOTICE.md)。

Made by [@ancespio](https://github.com/ancespio)
