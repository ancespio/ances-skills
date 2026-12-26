"""Validate a shot plan and continuous pen coverage before expensive generation."""
import argparse
import json
from pathlib import Path


def check(plan, graph=None):
    def require(ok, message):
        if not ok:
            raise ValueError(message)

    fps, frames, stop = (plan[key] for key in ("fps", "frames", "draw_until"))
    require(all(type(n) is int and n > 0 for n in (fps, frames, stop))
            and stop <= frames, "Invalid fps, frames or draw_until")
    marks = None
    if graph is not None:
        marks = {s["chain"] for s in graph["strokes"] if s["layer"] == "mark"}
    seen, ranges, cursor = set(), [], 0
    for shot in plan["shots"]:
        end = shot["end"]
        require(type(end) is int and cursor < end <= frames, f"Invalid cut at {end}")
        require(shot["scene"].strip(), f"Missing scene at {cursor}")
        for pen in shot["pens"]:
            a, b = pen["span"]
            require(type(a) is int and type(b) is int and 0 <= a < b <= stop
                    and a < end and b > cursor, f"Invalid pen span {a}..{b}")
            ids = pen["chains"]
            require(ids and all(type(i) is int and i != 0 for i in ids), "Invalid chains")
            seen.update(map(abs, ids))
            ranges.append((a, b))
        cursor = end
    require(cursor == frames, f"Shots end at {cursor}, expected {frames}")
    if marks is not None:
        require(seen == marks, f"Missing marks {sorted(marks-seen)}, unknown/text {sorted(seen-marks)}")
    covered = 0
    for a, b in sorted(ranges):
        require(a <= covered, f"No active pen at frames {covered}..{a-1}")
        covered = max(covered, b)
    require(covered == stop, f"Drawing ends early at {covered}")
    return f"{len(plan['shots'])} shots, {len(seen)} marks, coverage [0,{stop}), {frames/fps:g}s"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--graph", type=Path)
    args = parser.parse_args()
    try:
        print(check(json.loads(args.plan.read_text(encoding="utf-8")),
                    json.loads(args.graph.read_text(encoding="utf-8")) if args.graph else None))
    except (ValueError, TypeError, KeyError, OSError, AttributeError) as e:
        parser.error(str(e))
