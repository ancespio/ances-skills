# TraceLight M5.3 · 本地制作引擎

所有命令均从解压后的 tracelight 目录运行。Python 3.10+、NumPy、Pillow 9.1+、OpenCV 和带 libx264 的 FFmpeg、ffprobe 用于基本工作流。仅图生视频需要额外推理环境。先探测已有依赖，安装前按所在项目权限处理。

```sh
python -c "import numpy, cv2, PIL; print(numpy.__version__, cv2.__version__, PIL.__version__)"
ffmpeg -version
ffprobe -version
python -B -m unittest discover -s tests -v
```

## 从零到带封面的演示

以下示例在一个新目录合成山峰、湖面和太阳，不需要字体、外部素材、网络或 GPU。实际项目应把工作目录放到 Skill 源码树外。所有输出使用新名称。

```sh
python scripts/demo.py ../ridge
python scripts/check_plan.py ../ridge/plan.json --graph ../ridge/graph.json
python scripts/guides.py ../ridge/graph.json ../ridge/plan.json ../ridge/guides
python scripts/render.py ../ridge/graph.json ../ridge/plan.json ../ridge/film.mp4
python scripts/cover.py ../ridge/film.mp4 ../ridge/release.mp4
```

打开 release.mp4 检查三段独立轨迹、从右往左的倒序横线、镜头重叠和结尾白底定场。release.png 与内嵌封面来自同一帧。示例只生成静帧底图。需要真实模型运动时接着执行下方单镜示例。

## 分镜与配准

M5.4 增加可选的 `group_sizes`。它按 order 顺序锁定每个镜头的链数，长度须等于场景数，各项为正整数，总和须等于图案链数。例如 order 为 [1,3,-2]、group_sizes 为 [2,1] 时，第一镜画两条支腿，第二镜反向画主干。省略时按路径长度自动分组。

离散点组成的镜头必须传入 `--edges`，白点标在目标光源的中心。密集星空中，最近纹理边缘的距离可能接近零，即使笔尖落在错误的星点上。对目标掩膜拟合后的残差只反映对该标注的贴合度。人工标注、自动匹配和生成后抽检须分开报告。

演示程序额外生成 brief.json 和故意偏移的 offset.png。复制已有项目时，计划与 brief 建议放在同一目录，素材路径始终相对计划文件解析。

```sh
python scripts/storyboard.py ../ridge/graph.json ../ridge/brief.json ../ridge/planned.json
python scripts/guides.py ../ridge/graph.json ../ridge/planned.json ../ridge/planned-guides
python scripts/register.py ../ridge/graph.json ../ridge/planned.json 1 ../ridge/fit --shift 32 --zoom 0.04
```

**自动分镜**　brief 指定 fps、draw_until、scenes，按需添加 order、overlap、min_scene、hold 和 card。scenes 是带 scene 描述的有序对象列表，可沿用镜头的素材字段和提示词。order 是含每条图案链一次的有符号编号列表，默认沿用图文件顺序。脚本按弧长与短笔权重连续分组，先保证每镜至少 min_scene 帧（默认约半秒）和每链至少一帧，再分配余量。overlap 指相邻笔画可提前的帧数，上限为前一笔正常时长的一半。hold 默认一秒。card 在停留期单独成镜。source_bounds 记录原始路径点的最小 x、最小 y、最大 x、最大 y，可用于构图提示。没有足够的链时应先拆分长弧。脚本不会推断品牌含义或识别图片内容。

**单镜配准**　输入序号从 1 开始。以固定路径为目标，在画布上搜索背景平移，允许范围为每轴正负 shift 像素。zoom 为可选的等比缩放幅度，0.04 表示 96%–104% 共九档，默认只平移。图像边缘用镜像填充，注意边缘重复。只处理静帧，优先在生成视频之前执行。替换已有视频的底图时应同步变换或重新生成运动层。

检查 fit/before.png 与 fit/after.png 中的起点、轮廓、拐点，再看干净的 aligned.png。metrics.json 记录变换矩阵和路径采样点至最近边缘的平均、95 分位及最大距离，单位为画布像素。该值由原始边缘图估计，不能证明选中了正确物体。纹理密集时使用 `--edges contour.png` 指定与底图同构图的黑底白色目标边缘。只有孤点时需要显式边缘或人工配准。脚本不进行透视、局部形变和旋转。

保留 planned.json，另存同目录下的 approved.json，只把首镜 image 改成 `fit/aligned.png`。随后以 approved.json 运行 render.py。示例中故意加入了向右 17 像素、向上 11 像素的偏差，配准后校正量应接近左 17、下 11。抗锯齿与边缘检测允许少量误差。

## 换成自己的标志

在项目目录放入深色图案、白底或透明底的 mark.png。下面也可直接使用演示生成的 mark.png，比较自动提取结果和手工分组的区别。

```sh
python scripts/extract_paths.py ../ridge/mark.png ../ridge/auto.json
python scripts/draft.py ../ridge/auto.json ../ridge/draft.json --canvas 720 1280 --fps 25 --frames 100 --mask mark.png
python scripts/render.py ../ridge/auto.json ../ridge/draft.json ../ridge/portrait.mp4
```

draft 按图中的记录顺序分配时长，另留一秒停顿。短笔可能并行。该版本用于检查几何和缺口。设计正式分镜时人工调整顺序、方向、起止帧和重叠区。抽取后勿沿用旧图的路径编号。对浅色、彩色或非连续材质先准备对应的黑白遮罩，定场用完整彩色成稿。

## 文件约定

- 图文件的 size 是原图宽高，strokes 中每项包含唯一正整数 chain、layer 和非空像素点序列 points。原点在左上。mark 参与描线，text 留给定场。length 为可选弧长。曲线可由其他矢量工具采样后导入。
- 计划的相对路径以计划文件所在目录为准。只用本地文件，避免将私有路径写入共享计划。请仅运行已检查的项目文件。想换后端，只需提供可解码的视频文件。
- 全局 canvas 是正偶数宽高。box 是原图坐标的 [左, 上, 宽, 高]。默认按图案中心线范围居中。厚线或单点建议用完整原图作为 box。fill 控制等比缩放，取值大于零且不超过 1。引导图与成片共用同一变换，命令行对 guides 单独覆盖参数时也要更新计划。
- mask 为可选的原尺寸深色图案遮罩，只能含参与描线的图形。遮罩按亮度转换为不透明度。每个墨迹像素归属于最近的中心线样点，按样点时间显现。交叉、平行密线和路径自交处需人工复核。无 mask 时按 width 固定像素宽度预演。ink 为 #RRGGBB，glow 为光晕半径像素，0 关闭。
- fps、frames、draw_until、shots、pens 和 span 见[制作与验收](production.md)。同一个 pen 的多条链各自走完相同时间区间，负编号反向。先后绘制请分成多个 pen。重复描过同一像素保留最早到达时间。
- 镜头支持 background 纯色、image 静帧、video 视频。请预先匹配构图，输入自动缩放至画布；视频按总帧数线性重采样到本镜时长，忽略素材音轨。并存 image 和 video 时，lock 为图案外静止距离，feather 为静止区之外的羽化距离，单位均为输出像素。strength 为运动混合比例 0–1。只有 video 时整镜使用视频。
- fade 取本镜开头参与过渡的帧数。普通镜头从上一镜末帧背景淡入当前背景，笔迹按全局时钟继续。card 为 true 时停止叠加墨迹，淡入整张定场图。定场必须在 draw_until 或之后开始。需要分拍字标时直接使用预制落版视频。
- 全局 audio 可指定单个完成混音的本地文件，取第一条音轨，短则补静音、长则截尾。需提前编排音乐起点和尾音。省略 audio 则输出无声影片。交付前运行 cover，另检查视频阅读器对封面附件的支持。

## 可选的单镜视频生成

从 M5.4 起，motion_mask 同时用于推理条件和最终视频合成。与静帧搭配时，黑色保持原图，灰色按比例混合，纯白区域仍受 lock 和 feather 限制。第三方生成的视频也能应用同一张遮罩。逐镜检查构图和非目标区域，即使笔画附近静止，也要排查远处的结构漂移。

先在普通电脑预检输入和遮罩。镜头序号从 1 开始。原始 image 必填。motion_mask 可另给灰度图限制可动区域，白色为允许，黑色为保护。路径保护区与该图取交集后的可动范围见输出 mask.png。

```sh
python scripts/vace.py ../ridge/graph.json ../ridge/plan.json 1 ../ridge/preview --prepare-only --size 512 288
```

实际推理使用用户选择的本地 Wan VACE Diffusers 目录。要求能读取 model_index.json、vae、文本编码器和变换器。参考运行组合为 PyTorch、Diffusers 0.36.0、Transformers 4.57.3、Accelerate、SentencePiece 和 ftfy。模型与依赖由操作者按设备、授权和已有环境准备。未内置地址、设备选择、权重下载或 SSH。下例把占位符换成本机路径和 PyTorch 设备名称。

```sh
python scripts/vace.py ../ridge/graph.json ../ridge/plan.json 1 ../ridge/take --model "<local-model-dir>" --device "<torch-device>" --size 512 288 --frames 17 --steps 10 --seed 0
```

- 输出宽高为 16 的倍数，帧数为 4k+1。示例参数用于检查接线。优先保持画幅比例。根据显存选择 dtype、尺寸、步数和帧数。CUDA 显存不足可评估 --offload。多卡可在不同设备分别运行不同镜头，输出目录必须独立。脚本不分片单个模型。
- 镜头 prompt 必填，negative 可选。默认 BF16，VAE 使用 FP32。输入首帧保留，后续帧按遮罩生成。输出 input.png、mask.png、settings.json、连续 RGB 帧 frames.npy 和 motion.mp4。settings 不记录设备连接凭据；用户自行记录模型版本和校验值。含提示词的运行目录属于项目资料。
- 复制 plan.json 为同目录的 animated.json，在第一镜增加 `"video": "take/motion.mp4", "strength": 0.7, "lock": 6, "feather": 30`，保留 image。运行 `python scripts/render.py ../ridge/graph.json ../ridge/animated.json ../ridge/animated.mp4`。先看单镜原片，再看合成。模型偏移过大先调整生成范围。
- 换其他服务时保留预检图和相同机位，用其视频输出填入 video。当前没有通用远程任务调度器。生成、脚本合成和原创音频分开记录。
