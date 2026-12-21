import unittest
import tempfile
from pathlib import Path
import ezdxf
from archai.layout.drawing_pipeline import build_drawing

class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.rooms=[dict(id='living',type='living_room',x=3,z=3,width=12,length=14),dict(id='bed',type='bedroom',x=15.375,z=3,width=10,length=14)]
        self.kw=dict(entrance_room='living',road_side='south',connections=[('living','bed')],window_requests={'living':4,'bed':4},private_rooms=['bed'],furniture_requests=[dict(id='bed1',room_id='bed',kind='bed',width=5,length=6.5),dict(id='sofa1',room_id='living',kind='sofa',width=6,length=2.5)])
    def test_full(self):
        with tempfile.TemporaryDirectory() as d:
            r=build_drawing(30,40,self.rooms,d,**self.kw)
            self.assertEqual(len(r['openings']),4)
            self.assertEqual(len(r['furniture']['placed']),2)
            self.assertTrue(r['dxf_check']['valid'])
            self.assertEqual(r['collisions'],[])
            self.assertEqual(r['circulation']['unreachable_rooms'],[])
            self.assertEqual(r['optimization']['score'],(0,0,0))
            self.assertFalse(r['quality']['requires_review'])
            self.assertTrue(r['ventilation']['requires_review'])
            self.assertTrue(r['requires_review'])
            for f in ('floorplan.dxf','floorplan.svg','floorplan.html','report.json'): self.assertTrue((Path(d)/f).is_file())
            doc=ezdxf.readfile(Path(d)/'floorplan.dxf')
            for layer in ('DOORS','WINDOWS','FURNITURE'): self.assertTrue(any(e.dxf.layer==layer for e in doc.modelspace()))
    def test_disconnected(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): build_drawing(30,40,self.rooms,d,**{**self.kw,'connections':[]})
    def test_unplaced_report(self):
        with tempfile.TemporaryDirectory() as d:
            r=build_drawing(30,40,self.rooms,d,**{**self.kw,'furniture_requests':[dict(id='huge',room_id='bed',kind='bed',width=100,length=100)]})
            self.assertTrue(r['requires_review']); self.assertEqual(r['furniture']['unplaced'],['huge'])
if __name__=='__main__': unittest.main()
