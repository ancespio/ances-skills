"""Create a self-contained, synthetic example project. No downloads."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def create(folder):
    folder.mkdir(parents=True, exist_ok=False)
    image = Image.new("L", (512, 320), "white")
    draw = ImageDraw.Draw(image)
    paths = [
        [(64, 230), (150, 94), (210, 177), (310, 48), (446, 230)],
        [(100, 261), (410, 261)],
        [(388, 90)],
    ]
    for points, radius in zip(paths, [11, 5, 18]):
        draw.line(points, fill=0, width=radius*2+1)
        for x, y in points:
            draw.ellipse((x-radius,y-radius,x+radius,y+radius), fill=0)
    image.save(folder/"mark.png")
    graph = {"size": list(image.size), "strokes": [
        {"chain": i, "points": points, "layer": "mark"}
        for i, points in enumerate(paths, 1)]}
    plan = {
        "canvas": [960, 540], "fps": 24, "frames": 144, "draw_until": 108,
        "mask": "mark.png", "box": [50, 30, 410, 245], "fill": .72,
        "ink": "#FFE2A2", "glow": 14,
        "shots": [
            {"scene": "Ridge", "end": 58, "image": "dawn.png",
             "prompt": "Locked camera. High wisps of cloud drift slowly across the dawn sky. Still mountains.",
             "pens": [{"span": [0, 64], "chains": [1]}]},
            {"scene": "Reflection", "end": 94, "fade": 8, "image": "lake.png",
             "pens": [{"span": [58, 96], "chains": [-2]}]},
            {"scene": "Sun", "end": 114, "fade": 6, "image": "night.png",
             "pens": [{"span": [94, 108], "chains": [3]}]},
            {"scene": "Lockup", "end": 144, "fade": 10, "card": True,
             "image": "end.png", "pens": []}
        ]
    }
    # Align the illustration with the example's source box.
    scale = 540 * .72 / 245
    def project(x, y):
        return round(480+(x-255)*scale), round(270+(y-152.5)*scale)

    y, x = np.mgrid[:540, :960]
    sx, sy = project(388, 90)
    rng = np.random.default_rng(42)
    for file, sky, light in [
        ("dawn", [24,42,70], [237,142,89]),
        ("lake", [17,48,73], [101,166,170]),
        ("night", [8,15,36], [50,65,96]),
    ]:
        horizon = project(100, 261)[1]
        z = (1-abs(horizon-y)/horizon)**1.7
        glow = np.exp(-((x-sx)**2+(y-sy)**2)/29000)
        field = np.array(sky)+(np.subtract(light, sky)*z[...,None])
        field += glow[...,None]*[54,30,12]
        field += rng.normal(0, 1.6, z.shape)[...,None]
        scene = Image.fromarray(np.uint8(np.clip(field, 0, 255)))
        brush = ImageDraw.Draw(scene)
        for _ in range(75):
            brush.point((rng.integers(960), rng.integers(185)), fill="#CECBD0")
        brush.ellipse((sx-29,sy-29,sx+29,sy+29), fill="#FFDF99")
        brush.polygon([(0,370),(190,225),(435,373),(730,244),(960,353),
                       (960,horizon),(0,horizon)], fill="#354F63")
        brush.polygon([(0,horizon), *(project(*p) for p in paths[0]),
                       (960,334),(960,horizon)], fill="#122435")
        brush.rectangle((0,horizon,960,540), fill="#152F43")
        for _ in range(130):
            u,v = int(rng.integers(960)),int(rng.integers(horizon,540))
            brush.line((u,v,u+int(rng.integers(4,96)),v), fill="#305266")
        scene.save(folder/(file+".png"))
        if file == "dawn":
            # A known translation for the independent registration exercise.
            padded = np.pad(np.asarray(scene), ((0,11),(17,0),(0,0)), mode="reflect")
            Image.fromarray(padded[11:,:960]).save(folder/"offset.png")
    card = Image.new("RGB", (960, 540), "#FFF9EA")
    card.paste("#142E39", (216, 105, 744, 435), image.resize((528, 330)).point(lambda v: 255-v))
    card.save(folder/"end.png")
    brief = {k:plan[k] for k in ("canvas","fps","draw_until","mask","box","fill","ink","glow")}
    brief.update(order=[1,-2,3], overlap=4, hold=36, scenes=[
        {"scene":"Ridge","image":"offset.png"},
        {"scene":"Reflection","image":"lake.png","fade":5},
        {"scene":"Sun","image":"night.png","fade":2}],
        card={"scene":"Lockup","image":"end.png","fade":10})
    for name, value in [("plan", plan), ("graph", graph), ("brief", brief)]:
        (folder/f"{name}.json").write_text(json.dumps(value, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    create(parser.parse_args().folder)
