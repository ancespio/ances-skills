"""Render a local TraceLight project. No remote services or model imports."""
import argparse
import json
import subprocess
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image, ImageColor

from check_plan import check
from guides import layout


def color(value):
    return ImageColor.getcolor(value, "RGB")[::-1]


def read_image(path, size):
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB").resize(size, Image.Resampling.LANCZOS))[:, :, ::-1].copy()


def sample(points, count):
    """Interpolate a single chain by distance. Never interpolate between chains."""
    xy = np.asarray(points, dtype=float)
    length = np.r_[0., np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    times = np.linspace(0, length[-1], count)
    return np.column_stack([np.interp(times, length, axis) for axis in xy.T])


def prepare(graph, plan, base):
    print(check(plan, graph))
    (w, h), paths, matrix = layout(graph, plan)
    timelines = []
    seeds = np.full((h, w), plan["frames"], np.int32)
    for shot in plan["shots"]:
        for pen in shot["pens"]:
            a, b = pen["span"]
            for chain in pen["chains"]:
                points = paths[abs(chain)][::1 if chain > 0 else -1]
                length = np.linalg.norm(np.diff(points, axis=0), axis=1).sum()
                count = max(2, int(length*2)+1, b-a)
                xy = sample(points, count)
                x, y = xy.astype(int).T
                np.minimum.at(seeds, (y, x), a+np.arange(count)*(b-a)//count)
                timelines.append((a, b, sample(points, b-a+1)[1:]))
    # Assign each ink pixel to the time of the closest path sample.
    empty = np.uint8(seeds == plan["frames"])
    distance, labels = cv.distanceTransformWithLabels(
        empty, cv.DIST_L2, 5, labelType=cv.DIST_LABEL_PIXEL)
    lookup = np.zeros(labels.max()+1, dtype=np.int32)
    lookup[labels[empty == 0]] = seeds[empty == 0]
    if plan.get("mask"):
        with Image.open(base/plan["mask"]) as im:
            if list(im.size) != graph["size"]:
                raise ValueError("Mask and graph must use identical source dimensions")
            rgba = im.convert("RGBA")
            gray = Image.alpha_composite(Image.new("RGBA", im.size, "white"), rgba).convert("L")
            src = 255-np.asarray(gray)
        mat = np.array(matrix).reshape(2, 3)
        mat[:, 2] += (matrix[0]-1)/2
        alpha = cv.warpAffine(src, mat, (w, h)).astype("float32")/255
        if not np.any(alpha) or any(np.any(edge > 0) for edge in (alpha[0], alpha[-1], alpha[:,0], alpha[:,-1])):
            raise ValueError("Empty or cropped mask: check mask, box and fill")
    else:
        width = plan.get("width", 5)
        if width <= 0:
            raise ValueError("Expected positive stroke width")
        alpha = np.clip(width/2+.5-distance, 0, 1)
    return (w, h), timelines, lookup[labels], alpha


def motion_weight(alpha, lock, feather):
    if lock < 0 or feather <= 0:
        raise ValueError("Invalid lock or feather in pixels")
    distance = cv.distanceTransform(np.uint8(alpha < .01), cv.DIST_L2, 5)
    u = np.clip((distance-lock)/feather, 0, 1)
    return u*u*(3-2*u)


def shot_weight(shot, base, alpha):
    weight = motion_weight(alpha, shot.get("lock", 4), shot.get("feather", 24))
    if "motion_mask" in shot:
        with Image.open(base/shot["motion_mask"]) as im:
            region = im.convert("L").resize(alpha.shape[::-1], Image.Resampling.BILINEAR)
            weight *= np.asarray(region, dtype=np.float32)/255
    return weight


def backgrounds(shot, base, size, count, alpha):
    still = (read_image(base/shot["image"], size) if "image" in shot else
             np.full(alpha.shape+(3,), color(shot.get("background", "#10151B")), np.uint8))
    if "video" not in shot:
        for _ in range(count):
            yield still
        return
    strength = shot.get("strength", 1.)
    if not 0 <= strength <= 1 or ("image" not in shot and
            ("lock" in shot or "motion_mask" in shot or strength != 1)):
        raise ValueError("Protected motion needs an image and strength in [0,1]")
    weight = None
    if "image" in shot:
        weight = strength*shot_weight(shot, base, alpha)
    cap = cv.VideoCapture(str(base/shot["video"]))
    try:
        total = int(cap.get(cv.CAP_PROP_FRAME_COUNT))
        if total < 1:
            raise ValueError(f"Unreadable video: {shot['video']}")
        def read():
            ok, frame = cap.read()
            if not ok:
                raise ValueError("Video ended before advertised frame count")
            return cv.resize(frame, size, interpolation=cv.INTER_CUBIC)
        left = read()
        right = read() if total > 1 else left
        cursor = 0
        for pos in np.linspace(0, total-1, count):
            while cursor+1 < pos:
                left, right = right, read()
                cursor += 1
            f = pos-cursor
            moving = cv.addWeighted(left, 1-f, right, f, 0)
            if weight is not None:
                moving = cv.blendLinear(still, moving, 1-weight, weight)
            yield moving
    finally:
        cap.release()


def frames(plan, base, prepared):
    size, timelines, arrival, alpha = prepared
    paint = np.full(alpha.shape+(3,), color(plan.get("ink", "#FFE6AB")), np.uint8)
    radius = plan.get("glow", 12)
    if radius < 0 or radius > min(size):
        raise ValueError("Invalid glow radius")
    if radius:
        r = int(np.ceil(3*radius))
        y, x = np.mgrid[-r:r+1,-r:r+1]
        q = (x*x+y*y)/radius**2
        glow = np.uint8(np.clip((np.exp(-q)*.6+np.exp(-q*16))[:,:,None]*[170,225,255],0,255))
    start, previous, previous_bg = 0, None, None
    for shot in plan["shots"]:
        count = shot["end"]-start
        fade = shot.get("fade", 0)
        if type(fade) is not int or not 0 <= fade <= count:
            raise ValueError("fade must fit inside the shot")
        for j, bg in enumerate(backgrounds(shot, base, size, count, alpha)):
            t = start+j
            if j < fade and previous_bg is not None and not shot.get("card"):
                u = (j+1)/fade
                bg = cv.addWeighted(previous_bg, 1-u, bg, u, 0)
            if shot.get("card", False):
                if t < plan["draw_until"]:
                    raise ValueError("End card overlaps active drawing")
                out = bg.copy()
            else:
                mask = alpha*(arrival <= t)
                out = cv.blendLinear(bg, paint, 1-mask, mask)
                if radius:
                    for a,b,tips in timelines:
                        if a <= t < b:
                            x, y = tips[t-a].astype(int)
                            l, top = max(0,x-r), max(0,y-r)
                            patch = out[top:y+r+1,l:x+r+1]
                            cv.add(patch, glow[top-y+r:top-y+r+len(patch),l-x+r:l-x+r+patch.shape[1]], dst=patch)
            if j < fade and previous is not None and shot.get("card"):
                u = (j+1)/fade
                out = cv.addWeighted(previous, 1-u, out, u, 0)
            yield out
        previous, previous_bg = out, bg
        start = shot["end"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("graph", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists() or args.output.suffix.lower() != ".mp4":
        parser.error("Provide a new .mp4 output")
    graph, plan = [json.loads(f.read_text(encoding="utf-8")) for f in (args.graph, args.plan)]
    base = args.plan.parent
    prepared = prepare(graph, plan, base)
    w, h = prepared[0]
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-n", "-f", "rawvideo", "-pix_fmt",
           "bgr24", "-s", f"{w}x{h}", "-r", str(plan["fps"]), "-i", "-"]
    if plan.get("audio"):
        cmd += ["-i", str(base/plan["audio"]), "-map", "0:v", "-map", "1:a:0",
                "-af", f"apad,atrim=duration={plan['frames']/plan['fps']:.9f}",
                "-c:a", "aac", "-b:a", "256k"]
    cmd += ["-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    with subprocess.Popen(cmd+[str(args.output)], stdin=subprocess.PIPE) as proc:
        for frame in frames(plan, base, prepared):
            proc.stdin.write(frame.tobytes())
    if proc.returncode:
        raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
