import unittest
from archai.layout.drawing_quality import evaluate_drawing

class QualityTests(unittest.TestCase):
    def setUp(self):
        self.report=dict(rooms=[dict(id='a',width=10,length=12)],openings=[dict(id='main_entrance',kind='door'),dict(id='w',kind='window',room_id='a',width_ft=4)],furniture=dict(placed=[dict(room_id='a',bounds=(0,0,5,6))],unplaced=[]),collisions=[],dxf_check=dict(valid=True))
    def test_metrics(self):
        r=evaluate_drawing(self.report,20,30,window_required=['a']); self.assertEqual(r['clear_room_plot_ratio'],.2); self.assertEqual(r['rooms']['a']['unoccupied_area_ft2'],90); self.assertFalse(r['requires_review'])
    def test_missing_window(self):
        self.report['openings'].pop(); self.assertEqual(evaluate_drawing(self.report,20,30,window_required=['a'])['missing_required_windows'],['a'])
    def test_collision(self):
        self.report['collisions']=[{}]; self.assertTrue(evaluate_drawing(self.report,20,30)['requires_review'])
    def test_unplaced(self):
        self.report['furniture']['unplaced']=['bed']; self.assertTrue(evaluate_drawing(self.report,20,30)['requires_review'])
    def test_invalid(self):
        with self.assertRaises(ValueError): evaluate_drawing(self.report,0,30)
if __name__=='__main__': unittest.main()
