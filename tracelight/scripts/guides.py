"""Render per-shot geometry on a transparent canvas; never connect separate paths."""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw

from check_plan import check


def layout(graph, plan):
    w, h = plan.get("canvas", [1920, 1080])
    fill = plan.get("fill", 0.8)
    if not all(type(v) is int and v > 0 and v % 2 == 0 for v in (w, h)) or not 0 < fill <= 1:
        raise ValueError("Expected positive even canvas dimensions and 0 < fill <= 1")
    paths = {s["chain"]: s["points"] for s in graph["strokes"] if s["layer"] == "mark"}
    xs, ys = zip(*(point for path in paths.values() for point in path))
    cx, cy = (max(xs)+min(xs))/2, (max(ys)+min(ys))/2
    scale = fill * min(w/max(1, max(xs)-min(xs)), h/max(1, max(ys)-min(ys)))
    if "box" in plan:
        # Optional source-space bounds include the full thickness of the mark.
        x, y, width, height = plan["box"]
        if width <= 0 or height <= 0:
            raise ValueError("Invalid source box")
        cx, cy = x+width/2, y+height/2
        scale = fill * min(w/width, h/height)
    tx, ty = w/2-scale*cx, h/2-scale*cy
    mapped = {i: [(x*scale+tx, y*scale+ty) for x, y in pts] for i, pts in paths.items()}
    if any(not (0 <= x < w and 0 <= y < h) for pts in mapped.values() for x,y in pts):
        raise ValueError("Path outside canvas")
    return (w, h), mapped, [scale, 0, tx, 0, scale, ty]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("graph", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--canvas", nargs=2, type=int)
    parser.add_argument("--fill", type=float)
    args = parser.parse_args()
    graph, plan = [json.loads(p.read_text(encoding="utf-8")) for p in (args.graph, args.plan)]
    print(check(plan, graph))
    if args.canvas:
        plan["canvas"] = args.canvas
    if args.fill is not None:
        plan["fill"] = args.fill
    (w, h), paths, matrix = layout(graph, plan)
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output/"transform.json").write_text(json.dumps(matrix), encoding="utf-8")
    for i, shot in enumerate(plan["shots"], 1):
        if not shot["pens"]:
            continue
        layer = Image.new("RGBA", (w, h))
        draw = ImageDraw.Draw(layer)
        for pen in shot["pens"]:
            for chain in pen["chains"]:
                points = paths[abs(chain)][:]
                if chain < 0:
                    points.reverse()
                draw.line(points, fill="#19DBD1", width=3)
                x, y = points[0]
                draw.ellipse((x-3, y-3, x+3, y+3), fill="#FFBC40")
        layer.save(args.output/f"shot-{i:02}.png")


if __name__ == "__main__":
    main()
