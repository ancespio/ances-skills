# 可选上游技能

链接固定到核对过的提交。按任务读取所需入口，保留各自的相对目录。下列项目独立分发，使用前检查对应运行环境与授权。技能文档本身不提供模型、服务凭据或渲染器。

| 入口 | 使用时机 | 仓库许可信息 |
| --- | --- | --- |
| [comfy-director](https://github.com/Comfy-Org/comfy-cli/tree/b3d0a96d902a305e3471bcba50fbcf691440936c/comfy_cli/skills/comfy-director) | 多镜头叙事、连续性规划 | GPL v3，见上游 LICENSE |
| [comfy](https://github.com/Comfy-Org/comfy-cli/tree/b3d0a96d902a305e3471bcba50fbcf691440936c/comfy_cli/skills/comfy) | 需要 ComfyUI 工作流时 | 同上 |
| [pixel2motion](https://github.com/nolangz/pixel2motion/tree/ac0077c429d44b415ad16fe8ab463f892d00d413) | 栅格标志重建和视觉校验 | MIT |
| [remotion-best-practices](https://github.com/remotion-dev/skills/tree/2d814248b8204fd4ee081ec67a8d334f020a3b88/skills/remotion-best-practices) | React 时间轴、路径与逐帧合成 | 此提交未见根目录 LICENSE，勿假定允许再分发 |
| [hyperframes](https://github.com/heygen-com/hyperframes/tree/c2ba85df19ff84b7581aa8d787fb58ca1100131c/skills/hyperframes) | 选用 HTML 合成时 | Apache 2.0，字体等资产另查 |

这五项是项目启动时留存的上游 Skill。目录链接中的 40 位提交号就是快照版本，各目录以 `SKILL.md` 为入口。先查看所选入口及其相对引用。ComfyUI、Remotion 和 HTML 是不同制作路线，无须同时安装。本地合成器使用 Python 与 FFmpeg，无需复制任何上游 Skill 文件。

## 服务和运行环境

下列为访问入口，和上方的独立 Skill 仓库分开管理。系统内置能力优先通过宿主列出的 Skill 名称读取，服务页面不等于源码。

| 能力 | 入口 | 用途 |
| --- | --- | --- |
| 参考片 | `video-tool:video-understanding`，宿主提供 | 对照画面、声音和切点 |
| 关键帧 | `imagegen` · [OpenAI Skills](https://github.com/openai/skills) | 依据几何引导生成、局部修改 |
| 原创声音 | `audiogen:generate-audio`，宿主提供 | 器乐与独立拟音 |
| 工作流封装 | `skill-creator` · [OpenAI Skills](https://github.com/openai/skills) | 校验技能结构 |
| 视频控制 | [VACE](https://github.com/ali-vilab/VACE) · [Diffusers](https://github.com/huggingface/diffusers) | 条件视频、遮罩、参考图 |
| 案例权重 | [1.3B](https://modelscope.cn/models/Wan-AI/Wan2.1-VACE-1.3B-diffusers) · [14B](https://modelscope.cn/models/Wan-AI/Wan2.1-VACE-14B-diffusers) | 按显存和任务选择 |
| 合成与回读 | [OpenCV](https://github.com/opencv/opencv) · [Pillow](https://github.com/python-pillow/Pillow) · [NumPy](https://github.com/numpy/numpy) · [FFmpeg](https://ffmpeg.org/) | 图层、骨架、视频和封面 |
