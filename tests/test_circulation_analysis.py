import unittest
from archai.layout.circulation_analysis import analyze_circulation

class Tests(unittest.TestCase):
    def setUp(self):
        self.r=dict(rooms=[dict(id='a',x=0,z=0,width=10,length=10),dict(id='b',x=10.375,z=0,width=10,length=10)],openings=[dict(id='main_entrance',kind='door',bounds=(3,-.75,7,0)),dict(id='d',kind='door',bounds=(10,3,10.375,7))],furniture=dict(placed=[]))
    def test_clear(self): self.assertEqual(analyze_circulation(self.r)['unreachable_rooms'],[])
    def test_blocked(self):
        self.r['furniture']['placed']=[dict(room_id='a',bounds=(8,0,9,10))]
        self.assertIn('b',analyze_circulation(self.r)['unreachable_rooms'])
    def test_narrow(self):
        self.r['openings'][1]['bounds']=(10,3,10.375,5)
        self.assertIn('b',analyze_circulation(self.r)['unreachable_rooms'])
    def test_missing_entrance(self):
        self.r['openings'].pop(0); self.assertEqual(analyze_circulation(self.r)['unreachable_rooms'],['a','b'])
    def test_invalid(self):
        with self.assertRaises(ValueError): analyze_circulation(self.r,grid_ft=0)
if __name__=='__main__': unittest.main()
