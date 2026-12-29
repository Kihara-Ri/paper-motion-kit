"""Run with the isolated experiment dependencies, without network or weights."""
import unittest

import numpy as np
from quality import cases, ray_map, similarity, animation


class QualityCheck(unittest.TestCase):
    def test_identity_and_opposites(self):
        x = animation(1)[0]
        np.testing.assert_allclose(similarity(x,x), (0,1),atol=1e-9)
        a = np.zeros((40,40),dtype=np.uint8)
        np.testing.assert_allclose(similarity(a,255-a),(1,.0001/1.0001),atol=1e-9)

    def test_all_centered_rays(self):
        params=list(cases())
        self.assertEqual(sum(n*m for n,m,*_ in params),157)
        for n,m,w,d,g,correct in params:
            for index in range(n*m):
                yy,xx,ids,y,x=ray_map(n,m,w,index,d,g,correct)
                self.assertGreater(len(ids),30000)
                if correct:
                    self.assertTrue(np.all(ids==index))
                else:
                    self.assertTrue(np.any(ids!=index))
                # Check the horizontal projection even for a vertical-only sequence.
                shift=(index%m)*w*(1+g/d)
                expected=np.floor((xx-299.5)*(1+g/d)+300+shift)
                self.assertLessEqual(np.max(np.abs(x-expected)),1)

    def test_coverage(self):
        for n,m in ((4,1),(2,2),(3,3)):
            ids=ray_map(n,m,2,0,20,0,True)[2]
            self.assertEqual(len(ids),600*600//(n*m))


if __name__=="__main__":
    unittest.main()
