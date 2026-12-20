import unittest
from unittest.mock import patch
from archai.layout.furniture_optimizer import optimize_furniture
from archai.layout.wall_generator import generate_walls
from archai.layout.opening_geometry import cut_openings
from archai.layout.entrance_placement import place_entrance

class Tests(unittest.TestCase):
    def setUp(self):
        self.rooms=[dict(id='a',x=3,z=3,width=12,length=14)]
        w=generate_walls(self.rooms,30,40)
        self.walls=cut_openings(w,[place_entrance(self.rooms,w,'a','south',30,40)])
        self.requests=[dict(id='bed',room_id='a',kind='bed',width=5,length=6),dict(id='table',room_id='a',kind='table',width=2,length=3)]
    def test_real_geometry(self):
        r=optimize_furniture(self.rooms,self.walls,self.requests)
        self.assertEqual(r['score'],(0,0,0))
    def test_unplaced(self):
        r=optimize_furniture(self.rooms,self.walls,[{**self.requests[0],'width':100}]); self.assertTrue(r['requires_review'])
    def test_budget(self):
        r=optimize_furniture(self.rooms,self.walls,self.requests,max_attempts=1); self.assertEqual(len(r['attempts']),1)
    def test_invalid(self):
        with self.assertRaises(ValueError): optimize_furniture(self.rooms,self.walls,self.requests,max_attempts=0)
    def test_improvement_selection(self):
        with patch('archai.layout.furniture_optimizer.place_furniture',side_effect=[dict(placed=[],unplaced=['bed']),dict(placed=[],unplaced=[])]):
            r=optimize_furniture(self.rooms,self.walls,self.requests)
        self.assertTrue(r['improved']); self.assertEqual(r['score'],(0,0,0))
if __name__=='__main__': unittest.main()
