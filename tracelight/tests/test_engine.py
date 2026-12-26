"""Run with python -B -m unittest discover -s tests from the skill root."""
import json
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1]/"scripts"
sys.path.insert(0, str(SCRIPTS))
from check_plan import check
from demo import create
from draft import draft
from render import backgrounds, frames, prepare
from vace import conditions


def run(script, *args):
    subprocess.run([sys.executable, "-B", SCRIPTS/(script+".py"), *args], check=True)


class Engine(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)/"demo"
        create(self.base)
        self.graph, self.plan = [json.loads((self.base/f"{name}.json").read_text(encoding="utf8"))
                                 for name in ("graph", "plan")]

    def test_invalid_timing(self):
        self.plan["shots"][1]["pens"][0]["span"][0] = 65
        with self.assertRaisesRegex(ValueError, "No active pen"):
            check(self.plan, self.graph)

    def test_missing_chain(self):
        self.plan["shots"][1]["pens"][0]["chains"] = [1]
        with self.assertRaisesRegex(ValueError, "Missing marks"):
            check(self.plan, self.graph)

    def test_extraction_to_draft(self):
        d = self.base
        run("extract_paths", d/"mark.png", d/"auto.json")
        graph = json.loads((d/"auto.json").read_text())
        plan = draft(graph, 25, 75, [180,320])
        plan["mask"] = "mark.png"
        prepared = prepare(graph, plan, d)
        self.assertEqual(plan["frames"], 100)
        self.assertEqual(len(prepared[1]), len(graph["strokes"]))
        self.assertTrue(np.all(prepared[2][prepared[3] > 0] < 75))

    def test_ink_and_mask(self):
        prepared = prepare(self.graph, self.plan, self.base)
        _, pens, arrival, alpha = prepared
        self.assertGreater(pens[1][2][0,0], pens[1][2][-1,0])
        self.assertTrue((arrival[alpha > 0] < self.plan["draw_until"]).all())
        self.assertEqual(alpha[270, 480], 0)
        _, mask, _ = conditions(self.graph, self.plan, self.base, 1, (480, 272))
        self.assertEqual(mask.getextrema(), (0, 255))
        self.assertEqual(len(pens), 3)

    def test_portrait_video_lock(self):
        self.plan["canvas"] = [180, 320]
        prepared = prepare(self.graph, self.plan, self.base)
        size, _, _, alpha = prepared
        shot = self.plan["shots"][0]
        clip = self.base/"input.mp4"
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
                        "color=white:s=180x320:r=12:d=0.5","-c:v","libx264",clip], check=True)
        still = next(backgrounds(shot, self.base, size, 1, alpha))
        shot["video"] = clip.name
        moving = list(backgrounds(shot, self.base, size, 9, alpha))
        self.assertEqual(len(moving), 9)
        self.assertTrue(np.array_equal(still[alpha>.5], moving[-1][alpha>.5]))
        self.assertFalse(np.array_equal(still, moving[-1]))
        self.assertEqual(next(frames(self.plan,self.base,prepared)).shape, (320,180,3))

    def test_motion_region_is_shared(self):
        self.plan["canvas"] = [320,180]
        size, _, _, alpha = prepare(self.graph, self.plan, self.base)
        shot = self.plan["shots"][0]
        region = np.zeros((180,320), np.uint8)
        region[:, :45] = 255
        Image.fromarray(region).save(self.base/"region.png")
        shot["motion_mask"] = "region.png"
        _, mask, _ = conditions(self.graph,self.plan,self.base,1,size)
        self.assertEqual(np.asarray(mask)[:,45:].max(),0)
        still = next(backgrounds(shot,self.base,size,1,alpha))
        shot["video"] = "input.mp4"
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",
                        "color=white:s=320x180:r=12:d=0.5","-c:v","libx264",
                        self.base/shot["video"]],check=True)
        out = next(backgrounds(shot,self.base,size,1,alpha))
        self.assertTrue(np.array_equal(still[:,45:],out[:,45:]))
        self.assertFalse(np.array_equal(still[:,:45],out[:,:45]))

    def test_delivery(self):
        d = self.base
        with wave.open(str(d/"silent.wav"), "wb") as wav:
            wav.setparams((1, 2, 48000, 0, "NONE", ""))
            wav.writeframes(bytes(48000))
        self.plan.update(canvas=[320,180], audio="silent.wav")
        (d/"test.json").write_text(json.dumps(self.plan), encoding="utf8")
        run("guides",d/"graph.json",d/"test.json",d/"guides")
        run("render",d/"graph.json",d/"test.json",d/"film.mp4")
        run("cover", d/"film.mp4", d/"release.mp4")
        with Image.open(d/"release.png") as poster:
            self.assertEqual(poster.size, (320,180))
        streams = json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams",
                                                      "-of","json",d/"release.mp4"]))["streams"]
        self.assertEqual([s["codec_type"] for s in streams], ["video","audio","video"])
        self.assertEqual(int(streams[0]["nb_frames"]), 144)
        self.assertAlmostEqual(float(streams[1]["duration"]), 6, delta=.04)


if __name__ == "__main__":
    unittest.main()
