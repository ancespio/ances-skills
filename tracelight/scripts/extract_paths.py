"""Extract a stroke graph from a transparent or white-background logo."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def skeleton(mask):
    # Zhang-Suen thinning, with a zero border to keep image edges independent.
    a = np.pad(mask.astype(np.uint8), 1)
    while True:
        before = a.sum()
        for phase in (0, 1):
            n, ne, e, se, s, sw, w, nw = ring = [
                a[1+y:1+y+mask.shape[0], 1+x:1+x+mask.shape[1]]
                for x, y in [(0,-1),(1,-1),(1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1)]
            ]
            turns = sum((1-u)*v for u, v in zip(ring, ring[1:] + ring[:1]))
            count = sum(ring)
            keep = (n*e*w | n*s*w) if phase else (n*e*s | e*s*w)
            a[1:-1, 1:-1][(turns == 1) & (count >= 2) & (count <= 6) & (keep == 0)] = 0
        if a.sum() == before:
            return a[1:-1, 1:-1]


def chains(mask):
    pixels = set(zip(*np.where(skeleton(mask))[::-1]))
    graph = {}
    for x, y in pixels:
        graph[x,y] = {(x+i, y+j) for i in (-1,0,1) for j in (-1,0,1)
                      if (i or j) and (x+i,y+j) in pixels
                      and not (i*j and ((x+i,y) in pixels or (x,y+j) in pixels))}
    nodes = {p for p in pixels if len(graph[p]) != 2}
    for start in sorted(nodes) + sorted(pixels - nodes):
        while graph[start]:
            path = [start]
            p = start
            while graph[p]:
                q = min(graph[p])
                graph[p].remove(q)
                graph[q].remove(p)
                path.append(q)
                p = q
                if p in nodes:
                    break
            yield np.array(path, dtype=float)

def extract(mask):
    _, labels, stats, centers = cv2.connectedComponentsWithStats(mask.astype(np.uint8))
    for i, (x, y, w, h, _) in enumerate(stats[1:], 1):
        region = labels[y:y+h, x:x+w] == i
        lines = list(chains(region))
        if not lines:
            yield i, centers[i:i+1] + .5
        for p in lines:
            if len(p) > 6:
                # Smooth raster steps, keeping graph junctions exactly shared.
                p[1:-1] = cv2.GaussianBlur(p, (1,7), 1.4, borderType=cv2.BORDER_REPLICATE)[1:-1]
                p = cv2.approxPolyDP(p.astype('float32'), .22, False).reshape(-1,2)
            yield i, p + [x+.5, y+.5]


def join(parts, order):
    # Signed, one-based chain indices. A negative index reverses traversal.
    merged = []
    for index in order:
        if not index:
            raise ValueError('Chain indices start at 1')
        component, line = parts.pop(abs(index))
        if index < 0:
            line = line[::-1]
        if merged and not np.array_equal(merged[-1], line[0]):
            raise ValueError(f'Disconnected chain {index}')
        merged.extend(line[1:] if merged else line)
    parts[abs(order[0])] = component, np.array(merged)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--text-y', type=int, help='Separate components starting at this row or below')
    parser.add_argument('--join', type=int, nargs='+', action='append', default=[])
    args = parser.parse_args()
    im = Image.open(args.source).convert('RGBA')
    gray = np.array(Image.alpha_composite(Image.new('RGBA', im.size, 'white'), im).convert('L'))
    mask = gray < 128
    parts = dict(enumerate(extract(mask), 1))
    for order in args.join:
        join(parts, order)
    strokes = []
    for index, (component, p) in sorted(parts.items()):
        layer = 'text' if args.text_y and p[:,1].min() >= args.text_y else 'mark'
        length = np.linalg.norm(np.diff(p, axis=0), axis=1).sum()
        strokes.append(dict(chain=index, component=component, layer=layer,
                            length=round(float(length), 2), points=p.round(2).tolist()))
    with args.output.open('x', encoding='utf-8') as f:
        json.dump(dict(size=im.size, strokes=strokes), f, separators=(',', ':'))


if __name__ == '__main__':
    main()
