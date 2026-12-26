"""Draft a one-shot preview plan for an extracted, unedited graph."""
import argparse
import json
from pathlib import Path

from check_plan import check


def draft(graph, fps, frames, canvas):
    marks = [s for s in graph["strokes"] if s["layer"] == "mark"]
    if not marks or fps < 1 or frames < 1:
        raise ValueError("Provide a graph with marks and a positive fps and frame count")
    w, h = graph["size"]
    # Reserve time for short strokes, including isolated points. Do not infer brand order.
    weights = [max(float(s.get("length", 0)), max(w,h)*.025) for s in marks]
    total = sum(weights)
    pens = []
    cursor = 0.
    for s, weight in zip(marks, weights):
        start = min(frames-1, int(frames*cursor/total))
        cursor += weight
        end = min(frames, max(start+1, round(frames*cursor/total)))
        pens.append({"span": [start, end], "chains": [s["chain"]]})
    return {"canvas": canvas, "fps": fps, "frames": frames+fps, "draw_until": frames,
            "box": [0,0,w,h], "shots": [{"scene": "Preview", "end": frames+fps, "pens": pens}]}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("graph", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--frames", type=int, default=150, help="Drawing frames before one second hold")
    p.add_argument("--canvas", type=int, nargs=2, default=[1280,720])
    p.add_argument("--mask", help="Dark mark only, relative to the OUTPUT plan")
    args = p.parse_args()
    graph = json.loads(args.graph.read_text(encoding="utf-8"))
    plan = draft(graph, args.fps, args.frames, args.canvas)
    if args.mask:
        plan["mask"] = args.mask
    print(check(plan, graph))
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(plan, f, indent=2)
