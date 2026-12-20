import unittest
from archai.layout.wall_generator import generate_walls
from archai.layout.opening_geometry import cut_openings
from archai.layout.door_placement import place_doors

class DoorTests(unittest.TestCase):
    def setUp(self):
        self.rooms=[dict(id='living',x=3,z=3,width=12,length=14),dict(id='bed',x=15.375,z=3,width=10,length=14)]
        self.walls=generate_walls(self.rooms,30,40)
    def test_valid(self):
        s=place_doors(self.walls,[('living','bed')],entrance_room='living',room_ids=['living','bed'],private_rooms=['bed'])
        self.assertEqual(s[0]['offset_ft'],5.5)
        self.assertEqual(len(cut_openings(self.walls,s)['openings']),1)
    def test_disconnected(self):
        with self.assertRaises(ValueError): place_doors(self.walls,[],entrance_room='living',room_ids=['living','bed'])
    def test_too_wide(self):
        with self.assertRaises(ValueError): place_doors(self.walls,[('living','bed')],entrance_room='living',room_ids=['living','bed'],width_ft=14)
    def test_private_transit(self):
        rooms=self.rooms+[dict(id='bath',x=25.75,z=3,width=5,length=14)]
        walls=generate_walls(rooms,40,40)
        with self.assertRaises(ValueError): place_doors(walls,[('living','bed'),('bed','bath')],entrance_room='living',room_ids=['living','bed','bath'],private_rooms=['bed'])
        self.assertEqual(len(place_doors(walls,[('living','bed'),('bed','bath')],entrance_room='living',room_ids=['living','bed','bath'],private_rooms=['bed'],ensuite_owners={'bath':'bed'})),2)
    def test_wrong_owner(self):
        with self.assertRaises(ValueError): place_doors(self.walls,[('living','bed')],entrance_room='living',room_ids=['living','bed','other'],ensuite_owners={'bed':'other'})
if __name__=='__main__': unittest.main()
