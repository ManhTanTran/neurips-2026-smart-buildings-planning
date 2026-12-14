import unittest
from benchmark import *
from test_v23c_margin import meta

class Test(unittest.TestCase):
    def test_combo(self):
        from lead import PARAMS as a
        from risk import PARAMS as b
        self.assertEqual(PARAMS,a)
        self.assertEqual(PARAMS,b)
        for arm in ARMS:
            p=make(arm,meta())
            for i in range(120):
                x=np.array([300.-i%10*.2,299.,int(i>=36),2*int(i>=36),302.])
                y=p.get_action(x)
                self.assertTrue(all(np.isfinite(v).all() for v in y.values()))
                self.assertFalse(p.stats.get('guarded_steps'))
            p.reset()
            if arm in ('A','AD','ADB'):self.assertEqual(p.mode,'early')
            if arm in ('AD','ADB','AM','D1'):self.assertEqual(p.arm,'D1')
    def test_dev(self):
        data=Path(__file__).parent
        for case,r in json.loads((data/'cases.json').read_text()).items():
            for f in ('floor_plan.npy','zone_map.npy'):
                self.assertEqual(hashlib.sha256((data/'data'/case/f).read_bytes()).hexdigest(),r['hashes'][f])
    def test_morning(self):
        for hour in (10.,15.):
            p=make('AM',meta());p.seen=np.array([299.,300.]);p.noise[:]=.03
            p._targets(np.array([299.,300.,1.,2.,300.]),p.seen,hour,1)
            self.assertAlmostEqual(p.offset[0],.01 if hour==10 else 0.)
