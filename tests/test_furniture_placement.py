import unittest
from archai.layout.furniture_placement import place_furniture
from archai.layout.opening_geometry import intersection

class FurnitureTests(unittest.TestCase):
    def setUp(self):
        self.rooms=[dict(id='bedroom',x=0,z=0,width=12,length=14)]
        self.bed=dict(id='bed',room_id='bedroom',kind='bed',width=5,length=6.5)
    def test_fit(self):
        r=place_furniture(self.rooms,[self.bed]); self.assertEqual(len(r['placed']),1)
        x,z,X,Z=r['placed'][0]['bounds']; self.assertTrue(0<=x<X<=12 and 0<=z<Z<=14)
    def test_overlap(self):
        r=place_furniture(self.rooms,[self.bed,{**self.bed,'id':'wardrobe','kind':'wardrobe','width':2,'length':5}]); self.assertEqual(len(r['placed']),2)
        self.assertFalse(intersection(*(p['bounds'] for p in r['placed'])))
    def test_door(self):
        r=place_furniture(self.rooms,[self.bed],openings=[dict(kind='door',bounds=(0,0,3,.375),width_ft=3)])
        self.assertEqual(len(r['placed']),1); self.assertFalse(intersection(r['placed'][0]['bounds'],(-3.5,-3.5,6.5,3.875)))
    def test_oversize(self):
        self.assertEqual(place_furniture(self.rooms,[{**self.bed,'width':20}])['unplaced'],['bed'])
    def test_invalid(self):
        with self.assertRaises(ValueError): place_furniture(self.rooms,[{**self.bed,'room_id':'unknown'}])
if __name__=='__main__': unittest.main()
