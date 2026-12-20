import unittest
from archai.layout.door_collision import swing_bounds, detect_collisions
from archai.layout.wall_generator import generate_walls
from archai.layout.opening_geometry import cut_openings

class CollisionTests(unittest.TestCase):
    def setUp(self):
        self.d=dict(id='d',kind='door',origin=(0,0),rotation=0,width_ft=3,wall_thickness=.375,swing=1)
    def test_clear(self):
        self.assertEqual(detect_collisions(dict(walls=[],openings=[self.d])),[])
    def test_furniture(self):
        self.assertEqual(detect_collisions(dict(walls=[],openings=[self.d]),[dict(id='bed',bounds=(1,1,2,2))])[0]['obstacle_type'],'furniture')
    def test_rotated_wall(self):
        d={**self.d,'rotation':90}
        self.assertEqual(detect_collisions(dict(walls=[dict(id='w',bounds=(-2,1,-1,2))],openings=[d]))[0]['obstacle_type'],'wall')
    def test_door_pair(self):
        self.assertEqual(detect_collisions(dict(walls=[],openings=[self.d,{**self.d,'id':'e','origin':(1,0)}]))[0]['obstacle_type'],'door')
    def test_sliding(self):
        self.assertEqual(swing_bounds({**self.d,'style':'sliding'}),[])
    def test_real_partition(self):
        rooms=[dict(id='a',x=3,z=3,width=12,length=14),dict(id='b',x=15.375,z=3,width=10,length=14)]
        walls=generate_walls(rooms,30,40)
        cut=cut_openings(walls,[dict(id='d',wall_id=walls['partitions'][0]['id'],kind='door',offset_ft=5.5,width_ft=3)])
        self.assertEqual(detect_collisions(cut),[])
if __name__=='__main__': unittest.main()
