"""Kiểm thử giả, không cần simulator hoặc API."""
import io
import json
import unittest
import zipfile
from unittest.mock import patch

import numpy as np
from . import dev14_H as h


def fixture(bad=False):
    f = io.BytesIO()
    with zipfile.ZipFile(f,"w") as z:
        for c in ("b/w","c/w"):
            for a,score in zip(h.ARMS,(10,8,9,6,9,6)):
                k = c.replace("/","__")+"_"+a
                r = dict(case=c,arm=a,seed=71004,steps=2,version="fake",initial_sha="x",
                         occupancy_sha="x",zone_sha="y" if bad and a=="AD" else "x",
                         score=score,energy=score,comfort=0,carbon=0,action_sha=a,
                         lead_changes=1,margin_changes=2)
                z.writestr(k+".json",json.dumps(r))
                buf = io.BytesIO()
                np.savez(buf,score=[0,2*score],energy=[0,2*score],comfort=[0,0],carbon=[0,0],
                         hour=[5.99,6],weekday=[1,1],people=[0,1])
                z.writestr(k+".npz",buf.getvalue())
    f.seek(0)
    return f


class TestDev14(unittest.TestCase):
    @patch.object(h,"N",2)
    def test_paired(self):
        data = h.read_pair(fixture(),["b/w","c/w"],"fake")
        rows = h.aggregate(data)
        self.assertEqual(rows[0]["I_score"],-1)
        self.assertEqual(rows[0]["wins_both"],2)
        self.assertEqual(rows[0]["AD_A_score"],-2)
        self.assertEqual(rows[0]["AD_D1_score"],-3)
        self.assertEqual(rows[0]["AD_v23c_score"],-4)
        self.assertEqual(rows[1]["I_score"],0)
        self.assertEqual(rows[2]["I_score"],-1)
        self.assertEqual(rows[11]["I_score"],-1)
        with self.assertRaises(AssertionError):
            h.read_pair(fixture(True),["b/w","c/w"],"fake")

    def test_negative_interaction_is_not_a_win(self):
        x = np.repeat(np.array([[[10],[8],[13],[9]]]),4,axis=2)
        r = h.summarize("case","test","full",x)
        self.assertLess(r["I_score"],0)
        self.assertFalse(r["mean_beats_both"])

    def test_additive(self):
        self.assertEqual(h.effects(np.array([10,8,9,7]))["I"],0)
