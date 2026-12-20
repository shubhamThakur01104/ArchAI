import unittest
from archai.layout.wall_generator import generate_walls
from archai.layout.opening_geometry import cut_openings,area,intersection

class OpeningTests(unittest.TestCase):
    def setUp(self):
        self.data=generate_walls([dict(id='living',x=3,z=3,width=12,length=14),dict(id='bed',x=15.375,z=3,width=10,length=14)],30,40)
        self.spec=dict(id='door1',wall_id=self.data['partitions'][0]['id'],offset_ft=4,width_ft=3,kind='door')
    def test_partition(self):
        out=cut_openings(self.data,[self.spec]); c=out['openings'][0]
        self.assertEqual(c['bounds'],(15,7,15.375,10)); self.assertEqual(c['rotation'],90)
        self.assertAlmostEqual(sum(area(r['bounds']) for r in self.data['walls'])-sum(area(r['bounds']) for r in out['walls']),1.125)
        self.assertFalse(any(intersection(r['bounds'],c['bounds']) for r in out['walls']))
        self.assertNotIn('openings',self.data)
    def test_overlap(self):
        with self.assertRaises(ValueError): cut_openings(self.data,[self.spec,{**self.spec,'id':'door2','offset_ft':5}])
    def test_outside(self):
        with self.assertRaises(ValueError): cut_openings(self.data,[{**self.spec,'offset_ft':13}])
    def test_horizontal(self):
        data=generate_walls([dict(id='a',x=3,z=3,width=12,length=10),dict(id='b',x=3,z=13.375,width=12,length=10)],30,40)
        out=cut_openings(data,[{**self.spec,'wall_id':data['partitions'][0]['id']}]); self.assertEqual(out['openings'][0]['rotation'],0)
    def test_exterior(self):
        r=next(r for r in self.data['walls'] if r['kind']=='exterior' and abs(r['bounds'][3]-r['bounds'][1]-.75)<1e-7 and r['bounds'][2]-r['bounds'][0]>5)
        out=cut_openings(self.data,[{**self.spec,'wall_id':r['id'],'kind':'window','offset_ft':1}]); self.assertEqual(out['openings'][0]['kind'],'window')
if __name__=='__main__': unittest.main()
