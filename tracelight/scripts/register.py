"""Suggest a bounded translation and uniform zoom for one clean still."""
import argparse
import json
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

from check_plan import check
from guides import layout
from render import read_image, sample


def fit(edges, points, shift, zoom):
    """Search in source coordinates. Return a map from image to fixed target."""
    h,w = edges.shape
    if not edges.any() or edges.all():
        raise ValueError("No usable edge contrast")
    if not 0 <= shift < min(w,h)/2 or not 0 <= zoom <= .3:
        raise ValueError("Check search bounds")
    center = np.array([(w-1)/2, (h-1)/2])
    dist = cv.distanceTransform(np.uint8(~edges.astype(bool)), cv.DIST_L2, 5)
    cap = float(max(8, shift*1.5))
    padded = cv.copyMakeBorder(np.minimum(dist,cap),shift,shift,shift,shift,
                               cv.BORDER_CONSTANT,value=cap)

    def stats(xy):
        x,y = np.rint(xy).astype(int).T
        valid = (x>=0)&(x<w)&(y>=0)&(y<h)
        delta = np.full(len(x),np.hypot(w,h))
        delta[valid] = dist[y[valid],x[valid]]
        return {"mean":float(delta.mean()), "p95":float(np.percentile(delta,95)),
                "max":float(delta.max())}

    before = stats(points)
    best = before["mean"]
    transform = np.eye(2,3)
    after = before
    for scale in (np.linspace(1-zoom,1+zoom,9) if zoom else [1.]):
        probe = center+(points-center)/scale
        cells = np.rint(probe).astype(int)
        lo,hi = cells.min(axis=0),cells.max(axis=0)
        if min(lo)<0 or hi[0]>=w or hi[1]>=h:
            continue
        template = np.zeros(tuple((hi-lo+1)[::-1]),np.float32)
        x,y = (cells-lo).T
        np.add.at(template,(y,x),1/len(points))
        region = padded[lo[1]:hi[1]+1+2*shift,lo[0]:hi[0]+1+2*shift]
        costs = cv.matchTemplate(region,template,cv.TM_CCORR)
        yy,xx = np.indices(costs.shape)
        # On long straight edges, prefer the smallest tangential motion.
        costs += .0001*((xx-shift)**2+(yy-shift)**2)
        delta = np.array(cv.minMaxLoc(costs)[2])-shift
        measured = {k:v*scale for k,v in stats(probe+delta).items()}
        score = measured["mean"] + 2*abs(scale-1)
        if score < best-.01 and measured["p95"] <= before["p95"]+.25:
            best, after = score, measured
            transform = np.eye(2,3)*scale
            transform[:,2] = center*(1-scale)-delta*scale
    return transform, before, after


def register(graph, plan, index, base, dest, shift, zoom, edge_path=None):
    check(plan,graph)
    if not 1 <= index <= len(plan["shots"]):
        raise ValueError("Shot index starts at 1")
    shot = plan["shots"][index-1]
    if not shot["pens"] or "image" not in shot:
        raise ValueError("Select a shot with an image and active paths")
    size, paths, _ = layout(graph,plan)
    still = read_image(base/shot["image"],size)
    if edge_path:
        with Image.open(edge_path) as im:
            edges = np.asarray(im.convert("L").resize(size,Image.Resampling.NEAREST))>127
    else:
        gray = cv.cvtColor(still,cv.COLOR_BGR2GRAY)
        edges = cv.Canny(cv.GaussianBlur(gray,(5,5),1),35,100)>0
    samples = []
    for pen in shot["pens"]:
        for chain in pen["chains"]:
            path = paths[abs(chain)][::1 if chain > 0 else -1]
            count = max(1, int(np.linalg.norm(np.diff(path,axis=0),axis=1).sum()))
            samples.append(sample(path,count))
    points = np.concatenate(samples)
    if not edge_path and (all(len(p) == 1 for p in samples)
                          or len(np.unique(np.rint(points),axis=0)) < 3):
        raise ValueError("Isolated point targets: supply a target edge mask or align manually")
    matrix, before, after = fit(edges,points,shift,zoom)
    fixed = cv.warpAffine(still,matrix,size,flags=cv.INTER_CUBIC,borderMode=cv.BORDER_REFLECT_101)
    dest.mkdir(parents=True,exist_ok=False)
    Image.fromarray(fixed[:,:,::-1]).save(dest/"aligned.png")
    Image.fromarray(np.uint8(edges)*255).save(dest/"edges.png")
    for name, src in [("before",still),("after",fixed)]:
        overlay = src.copy()
        for path in samples:
            cv.polylines(overlay,[np.rint(path).astype(np.int32)],False,(40,207,255),2,cv.LINE_AA)
            cv.circle(overlay,tuple(np.rint(path[0]).astype(int)),3,(255,224,40),-1)
        Image.fromarray(overlay[:,:,::-1]).save(dest/(name+".png"))
    report = {"shot":index, "canvas":size, "image_to_canvas":matrix.tolist(),
              "reference":"mask" if edge_path else "Canny", "before_px":before,
              "after_px":after, "samples":len(points), "review_required":True}
    (dest/"metrics.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("graph",type=Path)
    p.add_argument("plan",type=Path)
    p.add_argument("shot",type=int)
    p.add_argument("output",type=Path)
    p.add_argument("--shift",type=int,default=32)
    p.add_argument("--zoom",type=float,default=0.)
    p.add_argument("--edges",type=Path)
    args=p.parse_args()
    graph,plan=(json.loads(f.read_text(encoding="utf-8")) for f in (args.graph,args.plan))
    print(json.dumps(register(graph,plan,args.shot,args.plan.parent,args.output,
                              args.shift,args.zoom,args.edges),indent=2))
