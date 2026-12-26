"""Synthetic planning and alignment regressions, independent of any model."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from check_plan import check
from demo import create
from register import fit, register
from storyboard import storyboard


class Planning(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)/"project"
        create(self.folder)
        self.graph,self.brief = [json.loads((self.folder/f"{s}.json").read_text())
                                 for s in ("graph","brief")]

    def test_groups_and_minimum(self):
        plan = storyboard(self.graph,self.brief)
        check(plan,self.graph)
        shots = plan["shots"]
        self.assertEqual(shots[1]["pens"][0]["chains"],[-2])
        self.assertGreaterEqual(shots[2]["end"]-shots[1]["end"],12)
        self.assertEqual(shots[-1]["end"],144)
        self.brief["scenes"] = self.brief["scenes"][:2]
        plan = storyboard(self.graph,self.brief)
        self.assertEqual(len(plan["shots"]),3)
        self.assertEqual(sum(len(s["pens"]) for s in plan["shots"]),3)

    def test_infeasible_brief(self):
        for change in (dict(order=[1,-1,3]), dict(min_scene=60), dict(hold=0)):
            with self.assertRaises(ValueError):
                storyboard(self.graph,dict(self.brief,**change))

    def test_authored_group_boundaries(self):
        brief = dict(self.brief, scenes=self.brief["scenes"][:2], group_sizes=[2,1])
        plan = storyboard(self.graph, brief)
        self.assertEqual([p["chains"] for p in plan["shots"][0]["pens"]], [[1],[-2]])
        for sizes in ([1,1],[1,2,0],[0,3],[1.5,1.5]):
            with self.assertRaisesRegex(ValueError, "group_sizes"):
                storyboard(self.graph, dict(brief,group_sizes=sizes))

    def test_disconnected_points_need_target(self):
        plan = storyboard(self.graph, self.brief)
        plan["shots"][0]["pens"][0]["chains"] = [1,2,3]
        for stroke in self.graph["strokes"]:
            stroke["points"] = stroke["points"][:1]
        with self.assertRaisesRegex(ValueError, "Isolated point"):
            register(self.graph,plan,1,self.folder,self.folder/"sparse",30,0)

    def test_shift_and_point_guard(self):
        plan = storyboard(self.graph,self.brief)
        result = register(self.graph,plan,1,self.folder,self.folder/"fit",32,.04)
        np.testing.assert_allclose(np.array(result["image_to_canvas"])[:,2],[-17,11],atol=2)
        self.assertLess(result["after_px"]["mean"],result["before_px"]["mean"]*.2)
        self.assertLessEqual(result["after_px"]["p95"],2)
        with self.assertRaisesRegex(ValueError,"Isolated point"):
            register(self.graph,plan,3,self.folder,self.folder/"point",32,0)

    def test_scale_and_identity(self):
        pts = np.array([[30,80],[40,40],[80,60],[90,30],[100,90]],float)
        edges = np.zeros((121,121),np.uint8)
        for x,y in pts.astype(int):
            edges[y,x]=255
        mat,_,_ = fit(edges,pts,10,.2)
        np.testing.assert_allclose(mat,np.eye(2,3))
        mat,_,after = fit(edges,60+(pts-60)*1.1,10,.2)
        self.assertAlmostEqual(mat[0,0],1.1)
        self.assertLess(after["mean"],.1)
        with self.assertRaises(ValueError):
            fit(np.zeros_like(edges),pts,10,0)


if __name__=="__main__":
    unittest.main()
