"""Prepare a protected shot or run a local Diffusers Wan VACE checkpoint."""
import argparse
import json
import subprocess
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

from render import prepare, shot_weight


def conditions(graph, plan, base, index, size):
    if not 1 <= index <= len(plan["shots"]):
        raise ValueError("Shot numbers start at 1")
    shot = plan["shots"][index-1]
    if "image" not in shot or shot.get("card"):
        raise ValueError("Select a non-card shot with a clean image")
    _, _, _, alpha = prepare(graph, plan, base)
    with Image.open(base/shot["image"]) as im:
        still = im.convert("RGB").resize(size, Image.Resampling.LANCZOS)
    weight = shot_weight(shot, base, alpha)
    mask = cv.resize(weight, size, interpolation=cv.INTER_AREA)
    mask = Image.fromarray(np.uint8(mask >= .5)*255)
    if not mask.getbbox():
        raise ValueError("No moving region remains after applying protection")
    return still, mask, shot


def generate(args, still, mask, shot):
    import torch
    from diffusers import AutoencoderKLWan, UniPCMultistepScheduler, WanVACEPipeline

    device = torch.device(args.device)
    dtype = getattr(torch, args.dtype)
    vae = AutoencoderKLWan.from_pretrained(str(args.model/"vae"), local_files_only=True,
                                           torch_dtype=torch.float32)
    pipe = WanVACEPipeline.from_pretrained(str(args.model), vae=vae, torch_dtype=dtype,
                                          local_files_only=True)
    pipe.scheduler = UniPCMultistepScheduler.from_config(pipe.scheduler.config, flow_shift=args.shift)
    if args.offload:
        if device.type != "cuda":
            raise ValueError("Model CPU offload requires a CUDA target")
        pipe.enable_model_cpu_offload(gpu_id=device.index)
    else:
        pipe.to(device)
    with torch.inference_mode():
        result = pipe(prompt=shot["prompt"], negative_prompt=shot.get("negative", ""),
                      video=[still]*args.frames,
                      mask=[Image.new("L", still.size, 0)]+[mask]*(args.frames-1),
                      width=still.width, height=still.height, num_frames=args.frames,
                      num_inference_steps=args.steps, guidance_scale=args.guidance,
                      generator=torch.Generator("cpu").manual_seed(args.seed),
                      output_type="np").frames[0]
    if result.shape != (args.frames, still.height, still.width, 3) or not np.isfinite(result).all():
        raise ValueError("Invalid generated clip")
    frames = np.ascontiguousarray(np.clip(result*255, 0, 255), dtype=np.uint8)
    np.save(args.output/"frames.npy", frames)
    subprocess.run(["ffmpeg", "-v", "error", "-n", "-f", "rawvideo", "-pix_fmt", "rgb24",
                    "-s", f"{still.width}x{still.height}", "-r", str(args.fps), "-i", "-",
                    "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p",
                    str(args.output/"motion.mp4")], input=frames.tobytes(), check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("graph", type=Path)
    p.add_argument("plan", type=Path)
    p.add_argument("shot", type=int)
    p.add_argument("output", type=Path)
    modes = p.add_mutually_exclusive_group(required=True)
    modes.add_argument("--prepare-only", action="store_true")
    modes.add_argument("--model", type=Path, help="Local Diffusers model directory")
    p.add_argument("--device", help="Explicit PyTorch device, required for inference")
    p.add_argument("--dtype", choices=["float32","float16","bfloat16"], default="bfloat16")
    p.add_argument("--offload", action="store_true")
    p.add_argument("--size", type=int, nargs=2, required=True)
    p.add_argument("--frames", type=int, default=33)
    p.add_argument("--fps", type=int, default=16)
    p.add_argument("--steps", type=int, default=22)
    p.add_argument("--guidance", type=float, default=5)
    p.add_argument("--shift", type=float, default=5)
    p.add_argument("--seed", type=int, default=0)
    args = p.parse_args()
    if any(n < 16 or n % 16 for n in args.size) or args.frames < 5 or (args.frames-1)%4:
        p.error("Use multiples of 16 for width/height and 4k+1 frames")
    if min(args.steps, args.fps) < 1:
        p.error("Expected positive steps and fps")
    if args.model and (not args.device or not (args.model/"model_index.json").is_file()):
        p.error("Explicit device and local model_index.json required")
    graph, plan = [json.loads(f.read_text(encoding="utf-8")) for f in (args.graph,args.plan)]
    still, mask, shot = conditions(graph, plan, args.plan.parent, args.shot, tuple(args.size))
    if args.model and not shot.get("prompt"):
        p.error("Add a prompt to the selected shot")
    args.output.mkdir(parents=True, exist_ok=False)
    still.save(args.output/"input.png")
    mask.save(args.output/"mask.png")
    settings = {k:v for k,v in vars(args).items() if not isinstance(v,Path)}
    settings.update(prompt=shot.get("prompt",""), negative=shot.get("negative",""))
    (args.output/"settings.json").write_text(json.dumps(settings, ensure_ascii=False, indent=2),
                                             encoding="utf-8")
    if args.model:
        generate(args, still, mask, shot)


if __name__ == "__main__":
    main()
