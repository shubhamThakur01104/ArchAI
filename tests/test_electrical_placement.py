import unittest
from archai.layout.electrical_placement import place_electrical

class Tests(unittest.TestCase):
    def setUp(self): self.rooms=[dict(id='a',x=3,z=3,width=12,length=14)]
    def test_lights(self): self.assertEqual(len(place_electrical(self.rooms)['fixtures']),2)
    def test_fan(self):
        f=place_electrical(self.rooms,fan_rooms=['a'])['fixtures']; self.assertEqual(f[0]['origin'],(9,10)); self.assertEqual(len({x['origin'] for x in f}),len(f))
    def test_inside(self):
        for f in place_electrical(self.rooms,fan_rooms=['a'])['fixtures']:
            x,z=f['origin']; self.assertTrue(3<x<15 and 3<z<17)
    def test_invalid(self):
        with self.assertRaises(ValueError): place_electrical(self.rooms,light_area_ft2=0)
    def test_unknown(self):
        with self.assertRaises(ValueError): place_electrical(self.rooms,fan_rooms=['b'])
if __name__=='__main__': unittest.main()
