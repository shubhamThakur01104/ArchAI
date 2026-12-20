import unittest
from archai.layout.electrical_network import plan_network

class NetworkTests(unittest.TestCase):
    def setUp(self):
        self.rooms=[dict(id='a',x=0,z=0,width=10,length=12)]
        self.fixtures=[dict(id=k,kind=k,room_id='a',origin=(2,3)) for k in ('light','fan','switch','socket')]
    def run_plan(self): return plan_network(self.rooms,self.fixtures,'a',(0,2))
    def test_associations(self):
        r=self.run_plan(); self.assertEqual(len(r['associations']),5); self.assertTrue(r['requires_engineering_review'])
    def test_missing_switch(self):
        self.fixtures=[f for f in self.fixtures if f['kind']!='switch']; self.assertEqual(self.run_plan()['unassigned_controls'],['light','fan'])
    def test_duplicate(self):
        self.fixtures.append(self.fixtures[0]); self.assertRaises(ValueError,self.run_plan)
    def test_outside(self):
        self.fixtures[0]['origin']=(20,3); self.assertRaises(ValueError,self.run_plan)
    def test_board(self):
        self.assertRaises(ValueError,plan_network,self.rooms,self.fixtures,'a',(20,3))
if __name__=='__main__': unittest.main()
