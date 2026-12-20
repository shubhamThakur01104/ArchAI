import unittest, tempfile
from pathlib import Path
import ezdxf
from archai.layout.architectural_symbols import *

class Tests(unittest.TestCase):
    def test_all(self):
        doc=ezdxf.new('R2010'); m=doc.modelspace(); doc.units=ezdxf.units.FT
        for i,k in enumerate(('single','double','sliding')): self.assertTrue(draw_door(m,(i*6,0),kind=k,rotation=90 if i==1 else 0))
        for i,k in enumerate(('fixed','sliding')): self.assertTrue(draw_window(m,(i*6,7),kind=k))
        for i,k in enumerate(('bed','sofa','table','wardrobe','counter')): self.assertTrue(draw_furniture(m,(i*7,12),4,5,kind=k))
        for i,k in enumerate(('light','fan','socket','switch')): self.assertTrue(draw_electrical(m,(i*3,20),kind=k))
        for i,k in enumerate(('sink','toilet','shower')): self.assertTrue(draw_plumbing(m,(i*5,24),2,3,kind=k))
        draw_route(m,[(0,30),(5,30),(5,32)]); draw_route(m,[(8,30),(12,30)],'plumbing'); draw_north_arrow(m,(20,24))
        self.assertFalse(doc.audit().errors)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'test.dxf'; doc.saveas(p); loaded=ezdxf.readfile(p); self.assertFalse(loaded.audit().errors); self.assertEqual(len(m),len(loaded.modelspace()))
    def test_rotation(self):
        m=ezdxf.new().modelspace(); e=draw_window(m,(10,20),4,.75,90)[0]; pts=list(e.get_points('xy')); self.assertAlmostEqual(pts[1][0],10); self.assertAlmostEqual(pts[1][1],24)
    def test_invalid(self):
        m=ezdxf.new().modelspace()
        with self.assertRaises(ValueError): draw_door(m,(0,0),width=-1)
        with self.assertRaises(ValueError): draw_window(m,(0,0),kind='unknown')
        self.assertEqual(len(m),0)
if __name__=='__main__': unittest.main()
