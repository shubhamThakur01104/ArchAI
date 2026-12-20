import unittest
from archai.layout.wall_generator import generate_walls
from archai.layout.opening_geometry import cut_openings
from archai.layout.entrance_placement import place_entrance
from archai.layout.window_placement import place_windows

class EntranceTests(unittest.TestCase):
    def setUp(self):
        self.rooms=[dict(id='living',x=3,z=3,width=12,length=14),dict(id='bed',x=15.375,z=3,width=10,length=14)]
        self.walls=generate_walls(self.rooms,30,40)
    def place(self,side='south',**kw):
        return place_entrance(self.rooms,self.walls,'living',side,30,40,**kw)
    def test_south(self):
        o=cut_openings(self.walls,[self.place()])['openings'][0]
        self.assertAlmostEqual(o['bounds'][3],3)
        self.assertEqual(o['width_ft'],3.5)
    def test_west(self):
        o=cut_openings(self.walls,[self.place('west')])['openings'][0]
        self.assertAlmostEqual(o['bounds'][2],3)
    def test_blocked_east(self):
        with self.assertRaises(ValueError): self.place('east')
    def test_oversized(self):
        with self.assertRaises(ValueError): self.place(width_ft=30)
    def test_window_conflict(self):
        first=self.place(); window={**first,'id':'existing','kind':'window','width_ft':2.0}
        second=self.place(existing_openings=[window])
        self.assertEqual(len(cut_openings(self.walls,[window,second])['openings']),2)
    def test_combined(self):
        door=self.place(); windows=place_windows(self.rooms,self.walls,{'living':4,'bed':4},existing_openings=[door])
        self.assertEqual(len(cut_openings(self.walls,[door]+windows)['openings']),3)
if __name__=='__main__': unittest.main()
