---
name: tracelight
description: 从用户提供的 Logo 制作跨场景连续描线的品牌短片。用于中心线提取、意象与笔画配对、反向构图、轨迹约束图生视频、星轨跟笔、分轨试听、光学排版与视频定场封面。也适用于只修某一幕并保护已确认片段。
---

# TraceLight

[English quickstart and worked example](references/quickstart.en.md) · [本地引擎](references/engine.md)

从用户提供的标志、品牌原意和样片出发。优先沿用已确认的叙事。把创意推断标作提案，避免把个人素材、设备地址或生成产物放进 Skill 源码。

## 选择入口

先找最新确认的画面、配乐、标志源文件和变更范围。只改封面直接走第 9 步。只改局部，从受影响的最早步骤开始，给已确认的片段、图层和音轨列出保留清单。每轮使用新输出路径。

- 需要借用其他工具时查[上游清单](references/upstreams.md)，先探测依赖。缺少外部服务时完成可执行的阶段并说明限制。
- 需要直接出片时查[本地引擎与项目格式](references/engine.md)。先用独立示例确认依赖，再替换路径、素材和时间表。默认使用本地文件，不自动下载模型或连接服务器。
- 执行合成时查[制作与验收](references/production.md)，时间轴从[最小示例](references/example.json)派生。脚本按本目录为当前目录举例，素材和产物放在项目工作区。

## 制作顺序

1. 用一句话讲清主角经历了什么变化。逐镜说明意象为何出现、与前后镜头的因果关系。去掉标志仍应能读懂故事。
2. 固定输出画布和标志变换，分开图案与字标。保留原图作为落版和比对基准。检查 SVG 的填充轮廓、裁切带与真实笔画中心线，必要时另画运动路径。
3. 为每镜记录起止帧、意象、路径编号与方向、起止坐标、场景中贴合的边缘、允许运动的区域。断笔时让光点熄灭或越过留白，禁止画出多余连线。
4. 仅将本镜路径扩展为物体轮廓和透视草图。先用 GPT Image 或可用的受控生成工具制作关键帧。叠加路径检查转折、端点与主体边缘，偏差明显时调整构图。保留干净背景，光点与笔迹在合成阶段加入。
5. 先试相邻两镜。用同一时间轴驱动光点和笔迹显现，背景切换时延续进度。用原图遮罩约束线宽与缺口，保留已完成笔迹。检查切点前后帧与落版，再扩展全片。
6. 先锁定静态版的路径，再做微动。将路径附近设为保护区，优先生成远离路径的自然运动。用户指定视频模型时记录实际模型、分辨率、推理日志和原片，区分模型生成、程序动画和最终合成。
7. 配乐、环境、笔尖分轨保存。按用户取舍静音或移除音轨。定场节拍要以实际音乐重音为准，核查尾音。
8. 字标独立落版。只许位移时逐层整像素平移并回读验证。允许重排时再改变字号、字距和层级。定场和方形头像分别验收。
9. 定稿后运行 `python scripts/cover.py film.mp4 release.mp4`。FFmpeg 和 ffprobe 需在 PATH。输出同名 PNG 和带封面的 MP4。默认取实际最后一帧，先确认其非黑场、字标完整且已停稳。平台忽略附件时另传 PNG。

## 中心线初稿

已有 Python、NumPy、Pillow、OpenCV 时，运行 `python scripts/extract_paths.py logo.png graph.json`。输入为白底或透明底深色标志，输出坐标以原图左上角为原点，单位为像素。输出文件须使用新路径。

按 `chain` 检查分叉之间的线段。单点单独保留。可用 `--join -3 4` 反向遍历第 3 段后接第 4 段，仅允许端点重合。下方字标可用 `--text-y` 指定分界行。骨架分段不代表作者笔顺，路径编号仅适用于同一输入与提取环境。

## 低成本预检

用户已经给出场景顺序时，优先用 `python scripts/storyboard.py graph.json brief.json plan.json` 自动分配笔画和时长。先征集或拟定有因果关系的场景说明，再把叙事输入脚本。检查生成的分组是否切开了同一物件。用 `python scripts/register.py graph.json plan.json 1 fit` 对单张底图试配准，在叠图确认后才引用新文件。具体限制见[分镜与配准](references/engine.md#分镜与配准)。

要先验证工具链时用 `python scripts/demo.py ../ridge` 生成独立测试项目。对新标志运行 `python scripts/draft.py graph.json draft.json` 获得可预演的单镜时间表。模型推理前先用 `scripts/vace.py` 的 `--prepare-only` 查看条件图与保护区。完整命令见[本地引擎](references/engine.md)。

1. `python scripts/check_plan.py references/example.json` 检查时间连续性。复制示例并按当前图形重写分组，随后运行 `python scripts/check_plan.py plan.json --graph graph.json` 核对漏笔、误用文字和空档。
2. `python scripts/guides.py graph.json plan.json guides --canvas 1920 1080 --fill 0.8` 生成透明分镜引导层和统一变换。青色为路径，金色为起点。引导层只用于构图和复核。独立输入素材的干净版本进入成片。
3. 计划检查只验证声明的活动区间。渲染前后仍要检查实际亮点、边缘和最后累计结果。

## 交付边界

运行 `python scripts/render.py graph.json plan.json film.mp4` 合成。可用已有视频或通过 `scripts/vace.py` 单镜生成。分别报告素材来源、预检、模型运行、渲染和回读范围。未试跑的后端不要标为已验证。参见[上游技能与版本](references/upstreams.md)。
