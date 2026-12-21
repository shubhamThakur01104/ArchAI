import unittest
from archai.layout.wall_electrical import place_wall_electrical

class Tests(unittest.TestCase):
    def setUp(self):
        self.rooms=[dict(id='a',x=0,z=0,width=10,length=12)]
        self.doors=[dict(kind='door',bounds=(3,-.75,6,0))]
    def test_switch(self):
        p=place_wall_electrical(self.rooms,self.doors,switch_rooms=['a'])['fixtures'][0]
        self.assertEqual(p['origin'][1],.25); self.assertIn(p['origin'][0],(2.5,6.5))
    def test_sockets(self):
        r=place_wall_electrical(self.rooms,self.doors,socket_requests={'a':4}); self.assertEqual(len(r['fixtures']),4); self.assertEqual(len({p['origin'] for p in r['fixtures']}),4)
    def test_furniture(self):
        r=place_wall_electrical(self.rooms,self.doors,[dict(room_id='a',bounds=(0,0,10,2))],socket_requests={'a':4}); self.assertTrue(all(p['origin'][1]>2 for p in r['fixtures']))
    def test_no_door(self):
        self.assertEqual(len(place_wall_electrical(self.rooms,[],switch_rooms=['a'])['unplaced']),1)
    def test_invalid(self):
        with self.assertRaises(ValueError): place_wall_electrical(self.rooms,[],socket_requests={'b':2})
if __name__=='__main__': unittest.main()
