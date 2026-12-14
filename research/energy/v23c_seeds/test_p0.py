import unittest
from datetime import time

from p0 import penalties, window


class TestP0(unittest.TestCase):
    def test_clock(self):
        self.assertEqual([window(time(h,m)) for h,m in [(2,55),(3,0),(10,0),(10,5)]],
                         [False,True,True,False])

    def test_reward(self):
        self.assertEqual(penalties(292,294,297,0,0),(2,0,0))
        self.assertAlmostEqual(penalties(292,294,297,1,2)[2],.12)
        self.assertAlmostEqual(penalties(298,294,297,2,2)[2],.12)
        self.assertAlmostEqual(penalties(287,294,297,1,1)[2],.696)
