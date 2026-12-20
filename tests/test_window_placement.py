import unittest
from archai.layout.wall_generator import generate_walls
from archai.layout.opening_geometry import cut_openings
from archai.layout.window_placement import place_windows

class WindowTests(unittest.TestCase):
    def setUp(self):
        self.rooms=[dict(id='living',x=3,z=3,width=12,length=14),dict(id='bed',x=15.375,z=3,width=10,length=14)]
        self.walls=generate_walls(self.rooms,30,40)
    def test_two_windows(self):
        specs=place_windows(self.rooms,self.walls,{'living':4,'bed':4})
        result=cut_openings(self.walls,specs)
        self.assertEqual(len(result['openings']),2)
        self.assertTrue(all(s['wall_id'] not in {p['id'] for p in self.walls['partitions']} for s in specs))
    def test_oversize(self):
        with self.assertRaises(ValueError): place_windows(self.rooms,self.walls,{'living':30})
    def test_unknown_room(self):
        with self.assertRaises(ValueError): place_windows(self.rooms,self.walls,{'unknown':4})
    def test_existing_opening(self):
        first=place_windows(self.rooms,self.walls,{'living':4})[0]
        door={**first,'id':'entrance','kind':'door'}
        second=place_windows(self.rooms,self.walls,{'living':4},existing_openings=[door])
        self.assertEqual(len(cut_openings(self.walls,[door]+second)['openings']),2)
    def test_invalid_width(self):
        with self.assertRaises(ValueError): place_windows(self.rooms,self.walls,{'living':float('nan')})
if __name__=='__main__': unittest.main()
