"""Allocate an ordered stroke graph to scene beats without inventing brand meaning."""
import argparse
import json
from pathlib import Path

import numpy as np

from check_plan import check


def storyboard(graph, brief):
    marks = {s["chain"]: s["points"] for s in graph["strokes"] if s["layer"] == "mark"}
    order = brief.get("order", list(marks))
    if sorted(map(abs, order)) != sorted(marks):
        raise ValueError("order must contain each mark exactly once")
    scenes = brief["scenes"]
    fps, duration = brief["fps"], brief["draw_until"]
    hold = brief.get("hold", fps)
    overlap = brief.get("overlap", 0)
    minimum = brief.get("min_scene", max(1, fps//2))
    if not 1 <= len(scenes) <= len(order):
        raise ValueError("Need at least one chain per scene; split long paths first")
    if any(type(n) is not int or n < 0 for n in (fps, duration, hold, overlap, minimum)) or not fps:
        raise ValueError("Expected integer frame settings and positive fps")
    if duration < len(order):
        raise ValueError("Allow at least one drawing frame per chain")
    paths = [np.asarray(marks[abs(i)], dtype=float) for i in order]
    lengths = [np.linalg.norm(np.diff(p, axis=0), axis=1).sum() for p in paths]
    # Keep short marks visible. Choose contiguous groups close to equal drawing effort.
    work = np.cumsum(np.maximum(lengths, max(graph["size"])*.03))
    cuts = [0]
    for j in range(1, len(scenes)):
        ideal = work[-1]*j/len(scenes)
        end = len(order)-(len(scenes)-j)
        cuts.append(min(range(cuts[-1]+1, end+1), key=lambda k: abs(work[k-1]-ideal)))
    cuts.append(len(order))
    # For named objects (e.g. both legs of a tripod), respect authored boundaries.
    if "group_sizes" in brief:
        sizes = brief["group_sizes"]
        if (not isinstance(sizes, list) or len(sizes) != len(scenes)
                or any(type(v) is not int or v < 1 for v in sizes)
                or sum(sizes) != len(order)):
            raise ValueError("group_sizes must partition the ordered chains across scenes")
        cuts = [0, *np.cumsum(sizes).tolist()]
    reserved = [max(minimum,b-a) for a,b in zip(cuts,cuts[1:])]
    spare = duration-sum(reserved)
    if spare < 0:
        raise ValueError("Increase draw_until or reduce min_scene")
    work = np.r_[0., work]
    bounds = [0]
    for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
        start = bounds[-1]
        end = sum(reserved[:i+1])+round(spare*work[b]/work[-1])
        for k in range(a+1,b+1):
            fraction = (work[k]-work[a])/(work[b]-work[a])
            bounds.append(start+k-a+round((end-start-b+a)*fraction))
    plan = {k:brief[k] for k in ("canvas","box","fill","mask","width","ink","glow","audio") if k in brief}
    plan.update(fps=fps, draw_until=duration, frames=duration+hold, shots=[])
    for scene, a, b in zip(scenes, cuts, cuts[1:]):
        pens = []
        for k in range(a,b):
            # Cap overlap so a tiny mark cannot launch several scenes early.
            lead = min(overlap, (bounds[k]-bounds[k-1])//2) if k else 0
            pens.append({"span":[bounds[k]-lead, bounds[k+1]], "chains":[order[k]]})
        pts = np.concatenate(paths[a:b])
        low, high = pts.min(axis=0), pts.max(axis=0)
        shot = dict(scene)
        if shot.get("fade",0) > bounds[b]-bounds[a]:
            raise ValueError("Scene fade exceeds its duration")
        shot.update(end=bounds[b], pens=pens, source_bounds=[*low.tolist(),*high.tolist()])
        plan["shots"].append(shot)
    if "card" in brief:
        if not hold:
            raise ValueError("A card requires a positive hold")
        plan["shots"].append(dict(brief["card"], card=True, end=duration+hold, pens=[]))
    else:
        plan["shots"][-1]["end"] += hold
    check(plan,graph)
    return plan


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("graph", type=Path)
    cli.add_argument("brief", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    graph, brief = (json.loads(p.read_text(encoding="utf-8")) for p in (args.graph, args.brief))
    plan = storyboard(graph,brief)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)
    print(check(plan,graph))
