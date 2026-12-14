"""Kiểm tra ngưỡng, đối chiếu cặp và lỗi ZIP bằng số liệu giả."""
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

import numpy as np

if __package__:
    from . import dev14_E as e
else:
    import dev14_E as e


class DevTest(unittest.TestCase):
    def test_limits(self):
        t = np.array([272.,273.15,278.15,281.15,272.,271.])
        ref = np.array([282.,272.,281.15,281.15,281.,272.])
        axis = np.array([[1,2,3,6,7,19],[0]*6,[0,0,1,1,1,0]])
        r = e.measure(t,ref,axis)
        self.assertEqual([round(r[f"hours_{n}"]*12) for n in e.LIMITS],[3,4,5])
        self.assertEqual(r["longest_h_0"],2/12)
        self.assertEqual(r["new_h_0"],2/12)
        self.assertEqual(r["avoided_h_0"],1/12)
        self.assertEqual(r["night_19_06_h_0"],2/12)
        self.assertEqual(r["building_occupied_h_0"],1/12)
        self.assertEqual(r["min_step_1based"],6)
        self.assertAlmostEqual(r["tmin_c"],-2.15)

    def test_zip(self):
        with TemporaryDirectory(dir=Path(__file__).parent) as folder:
            path=Path(folder)/"sample.zip"
            cases=["b1/minneapolis_4","b2/fairbanks_6"]
            arr=np.zeros(e.STEPS)
            stream=io.BytesIO()
            np.savez_compressed(stream,tmin=arr+274.15,hour=arr,people=arr,score=arr,weekday=arr)
            with zipfile.ZipFile(path,"w") as z:
                for c in cases:
                    for a in e.ARMS:
                        key=c.replace("/","__")+"_"+a
                        r=dict(case=c,arm=a,steps=e.STEPS,seed=71004,version="x",
                               tmin=1,score=0,initial_sha="a",occupancy_sha="b",zone_sha="c")
                        z.writestr(key+".json",json.dumps(r))
                        z.writestr(key+".npz",stream.getvalue())
            self.assertEqual(len(e.read_zip(path,cases,"x")),12)
            with self.assertRaises(ValueError):
                e.read_zip(path,cases,"y")
            path.write_bytes(path.read_bytes()[:-22])
            with self.assertRaises((zipfile.BadZipFile,ValueError)):
                e.read_zip(path,cases,"x")
