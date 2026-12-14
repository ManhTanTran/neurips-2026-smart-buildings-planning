"""Kiểm thử F với dữ liệu tự tạo, không sử dụng simulator."""
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import numpy as np
import pandas as pd

import dev14_f as f


class TestF(unittest.TestCase):
    def test_exact(self):
        cnt,w=f.clusters(3)
        v=np.array([.3,2.,4.])
        brute=np.array([np.mean(t) for t in f.itertools.product(v,repeat=3)])
        self.assertAlmostEqual((cnt@v/3)@w,brute.mean())
        self.assertAlmostEqual(((cnt@v/3)**2)@w,(brute**2).mean())
        self.assertEqual(len(f.clusters(8)[0]),6435)

    def test_unequal(self):
        cases=["x/1","x/2","y/1","z/1"]
        df=pd.DataFrame([dict(case=c,arm=a,score=10.+(0 if i==0 else
              [-3.,-3.,2.,2.][j] if i==1 else float(i))) for i,a in enumerate(f.ARMS)
              for j,c in enumerate(cases)])
        result=f.statistics(df)
        p=result["pairs"].query("base=='v23c' and arm=='D1'").set_index("weight")
        self.assertAlmostEqual(p.loc["case","delta"],-.5)
        self.assertAlmostEqual(p.loc["building","delta"],1/3)
        self.assertEqual(p.loc["case","omit_max"],"x")
        self.assertAlmostEqual(p.loc["case","drop_max"],2)
        self.assertTrue((result["pairs"].holm_p>=result["pairs"].signflip_p).all())
        with self.assertRaises(ValueError):
            f.statistics(df.iloc[:-1])

    def test_ties(self):
        rank,first=f.ranks(np.array([[1.,1.,3.],[4.,3.,2.]]))
        np.testing.assert_allclose(rank,[[1.5,1.5,3],[3,2,1]])
        np.testing.assert_allclose(first,[[.5,.5,0],[0,0,1]])

    def test_pairing(self):
        v=np.ones(f.N)
        buf=io.BytesIO()
        np.savez_compressed(buf,score=v*3,energy=v,carbon=v,comfort=v,tmin=v*300,
                            people=v,hour=v,weekday=v,cold=v,hot=v)
        cases=["a/1","b/2"]
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"x.zip"
            for corrupt in [False,True]:
                with zipfile.ZipFile(path,"w") as z:
                    for c in cases:
                        for a in f.ARMS:
                            name=c.replace("/","__")+"_"+a
                            r=dict(case=c,arm=a,steps=f.N,seed=71004,version="1",action_sha="a"*64,
                                initial_sha="b"*64,occupancy_sha="c"*64,zone_sha="d"*64,
                                score=3.,comfort=1.,energy=1.,carbon=1.,cold=f.N,hot=f.N,tmin=26.85)
                            if corrupt and a=="AM":
                                r["zone_sha"]="e"*64
                            z.writestr(name+".json",json.dumps(r))
                            z.writestr(name+".npz",buf.getvalue())
                if not corrupt:
                    self.assertEqual(len(f.verify_zip(path,cases,"1")),12)
                else:
                    with self.assertRaisesRegex(ValueError,"Lệch cặp"):
                        f.verify_zip(path,cases,"1")


if __name__=="__main__":
    unittest.main()
