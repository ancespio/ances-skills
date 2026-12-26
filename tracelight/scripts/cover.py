"""Attach the final displayed frame to a single-video MP4 without re-encoding."""
import argparse
import json
import subprocess
from pathlib import Path


def ff(*args):
    return subprocess.check_output(["ffmpeg", "-v", "error", "-nostdin", "-n", *args])


def streams(path):
    info = subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
                                    "-of", "json", path])
    return json.loads(info)["streams"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    src, dst = args.source, args.output
    poster = dst.with_suffix(".png")
    if dst.suffix.lower() != ".mp4" or dst.exists() or poster.exists():
        p.error("Choose unused .mp4 and matching .png paths")
    tracks = [s for s in streams(src) if not s["disposition"]["attached_pic"]]
    if sum(s["codec_type"] == "video" for s in tracks) != 1:
        p.error("Expected one moving video stream")
    index = next(s["index"] for s in tracks if s["codec_type"] == "video")
    count = int(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", str(index), "-count_frames",
        "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", src]))
    ff("-i", src, "-map", f"0:{index}", "-vf", f"select=eq(n\\,{count-1})",
       "-frames:v", "1", poster)
    maps = [arg for s in tracks for arg in ("-map", f"0:{s['index']}")]
    ff("-i", src, "-i", poster, *maps, "-map", "1:v:0", "-c", "copy",
       "-disposition:v:1", "attached_pic", "-movflags", "+faststart", dst)
    pictures = [s for s in streams(dst) if s["disposition"]["attached_pic"]]
    if len(pictures) != 1 or ff("-i", dst, "-map", "0:v:1", "-c", "copy",
                               "-f", "image2pipe", "-") != poster.read_bytes():
        raise RuntimeError("Embedded cover mismatch")
    for i, s in enumerate(tracks):
        if s["codec_type"] not in ("video", "audio"):
            continue
        def digest(path, index):
            return ff("-i", path, "-map", f"0:{index}", "-c", "copy",
                      "-f", "hash", "-hash", "sha256", "-")
        if digest(src, s["index"]) != digest(dst, i):
            raise RuntimeError(f"Stream {i} changed")
    print(f"Verified cover and audio/video payloads: {dst}")


if __name__ == "__main__":
    main()
