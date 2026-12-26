# TraceLight · English quickstart

TraceLight turns a logo into a drawing that continues across shots. A project separates the mark, the story, the motion of each pen and the final lockup. The basic renderer runs locally on CPU. The optional video adapter accepts a local Wan VACE Diffusers model. No account, network connection or specific GPU is needed for the example.

## Prerequisites

Use Python 3.10+, NumPy, Pillow 9.1+, OpenCV and an FFmpeg build with libx264. Put ffmpeg and ffprobe on PATH. Check the environment before changing it. Run commands from the tracelight folder and use new output paths.

```sh
python -c "import numpy, cv2, PIL; print(numpy.__version__, cv2.__version__, PIL.__version__)"
ffmpeg -version
ffprobe -version
python -B -m unittest discover -s tests -v
```

## Worked example · a ridge, a reflection and the sun

The bundled generator draws three original backgrounds and a simple geometric mark. The angular stroke follows the skyline. A second stroke runs in reverse across the water. An isolated dot catches the sun. The last shot replaces the drawing with a clean brand card. The six-second clip is silent by design.

### 1. Render the reference cut

```sh
python scripts/demo.py ../ridge
python scripts/check_plan.py ../ridge/plan.json --graph ../ridge/graph.json
python scripts/render.py ../ridge/graph.json ../ridge/plan.json ../ridge/reference.mp4
```

### 2. Schedule a new cut

The generator also creates a short creative brief. Its first scene deliberately uses a shifted image. The planner assigns consecutive chains to scenes by arc length, reserves a minimum duration per shot and schedules pen overlaps. It leaves meaning and shot order to the author.

```sh
python scripts/storyboard.py ../ridge/graph.json ../ridge/brief.json ../ridge/planned.json
python scripts/guides.py ../ridge/graph.json ../ridge/planned.json ../ridge/guides
python scripts/register.py ../ridge/graph.json ../ridge/planned.json 1 ../ridge/fit --shift 32 --zoom 0.04
```

Compare fit/before.png and fit/after.png. Gold shows the fixed path and cyan marks its start. The source was offset 17 px right and 11 px up. Expect a correction close to 17 px left and 11 px down. Inspect the two peaks, the valley and the edges of the frame. A low distance can also indicate a match to the wrong edge in a busy photograph.

### 3. Approve the still and deliver

If the review looks right, run the next commands. The first command writes a separate plan alongside the original so all relative paths keep working.

```sh
python -c "import json; p=json.load(open('../ridge/planned.json',encoding='utf8')); p['shots'][0]['image']='fit/aligned.png'; json.dump(p,open('../ridge/approved.json','x',encoding='utf8'),indent=2)"
python scripts/render.py ../ridge/graph.json ../ridge/approved.json ../ridge/cut.mp4
python scripts/cover.py ../ridge/cut.mp4 ../ridge/release.mp4
```

Expect a 960 × 540 video with 144 frames at 24 fps and a matching PNG. The cover utility checks the embedded PNG and verifies the compressed audio and video payloads. Some players ignore embedded posters.

## Use a different logo

Prepare a dark mark on white or transparent pixels. Keep the wordmark separate for the end card. For a light or multicolored mark use a monochrome working copy and keep the original artwork for the reveal.

```sh
python scripts/extract_paths.py ../ridge/mark.png ../ridge/auto.json
python scripts/draft.py ../ridge/auto.json ../ridge/draft.json --mask mark.png --canvas 720 1280 --fps 25 --frames 100
python scripts/render.py ../ridge/auto.json ../ridge/draft.json ../ridge/portrait.mp4
```

Replace mark.png with your own asset in a new project. Review junctions and dots before editing the plan. The skeleton can split into several chains at a corner. Use signed chain IDs for direction. Only join chains that share an endpoint. A sequential draft gives a geometry preview. Design the creative cut separately.

## Project contract

| File | Fields |
| --- | --- |
| Graph | size is [width, height]. Each stroke has a positive chain ID, a layer (mark or text) and source-space points. The origin is top left. |
| Brief | fps, draw_until and ordered scenes are required. Each scene needs a scene description. Optional order uses each mark once. Negative IDs reverse direction. min_scene, overlap and hold use frames. Optional card consumes hold. |
| Plan | canvas uses even dimensions. box is [x, y, width, height] in source units. fill is a fraction of the canvas. mask is a mark-only image matching graph dimensions. Without a mask the renderer uses a constant width. ink accepts a hex color. glow is a radius in pixels. |
| Shot | end is exclusive. Each pen lists chains and a global span [start, end). Chains within a pen run concurrently. fade affects the start of the shot. A card replaces accumulated ink. |
| Media | image and video paths resolve relative to the plan. Match aspect ratios before rendering. With both inputs set, lock and feather protect the path in output pixels. strength controls the moving contribution. Audio uses the first track of the optional audio file, padded or trimmed to duration. |

The example brief produces editable timing and source-space bounds. Never reuse chain IDs from another extraction. A long arc crossing multiple shots needs separate subpaths if each shot must guide a distinct segment. Validate the plan after editing.

## Registration limits

For a branched mark, add `"group_sizes": [2, 1]` to a two-scene brief to keep the first two ordered chains together and reserve the last chain for the second scene. Each size must be a positive integer. The sizes must cover all chains in order. Omit this field for automatic grouping.

Shots made entirely of disconnected dots require an explicit target mask even when there are many dots. Mark the intended light centers in white. Nearby unrelated texture can otherwise produce a deceptively low edge distance. Report errors against the fitting mask as residuals, not independent validation.

Registration searches translations and optionally nine uniform zoom levels around the canvas center. The default edge detector is Canny. Use --edges with a white contour on black to isolate the intended object. The mask must match the unadjusted image. For isolated points provide that mask or align manually. Borders are reflected. Inspect cropping and duplicated edges. Rotation, perspective correction, semantic matching and video stabilization are outside this tool.

metrics.json reports an image-to-canvas affine matrix and estimated nearest-edge distances in canvas pixels. The estimate samples the input edge map before resampling the output. The tool writes a separate aligned.png and keeps your plan unchanged.

## Optional video model

Set motion_mask to a grayscale file relative to the plan to restrict both inference and final compositing. For the final blend, black retains the original still, gray allows partial motion and white permits the shot's configured strength. The path protection remains active. Inspect the rest of the frame for unstable structures even if the stroke itself looks steady.

Run the CPU preparation first. The selected scene needs an image. White mask pixels may move. Black pixels are protected.

```sh
python scripts/vace.py ../ridge/graph.json ../ridge/plan.json 1 ../ridge/preview --prepare-only --size 512 288
```

For inference, prepare an environment with PyTorch, Diffusers, Transformers, Accelerate, SentencePiece and ftfy. A tested combination uses Diffusers 0.36.0 and Transformers 4.57.3. Supply a local Wan VACE Diffusers directory and an explicit PyTorch device. Choose precision and memory settings for that device. Replace both placeholders before running.

```sh
python scripts/vace.py ../ridge/graph.json ../ridge/plan.json 1 ../ridge/take --model "<local-model-dir>" --device "<torch-device>" --size 512 288 --frames 17 --steps 10
```

Set the shot's video to take/motion.mp4 in a copy of plan.json and retain image. The renderer fits the clip to the shot's duration. Other video generators can supply the same file input. Keep weights, prompts, credentials and generated clips outside the published skill. Check the [upstream links and licenses](upstreams.md) before redistribution.
