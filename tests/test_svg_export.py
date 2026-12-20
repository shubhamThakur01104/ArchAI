import unittest
import tempfile
from pathlib import Path
import xml.etree.ElementTree as ET
from archai.layout.wall_generator import generate_walls
from archai.layout.opening_geometry import cut_openings
from archai.layout.svg_export import render_svg, export_layout_html

class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.rooms=[dict(id='Living & dining',x=3,z=3,width=12,length=14),dict(id='Bedroom',x=15.375,z=3,width=10,length=14)]
        data=generate_walls(self.rooms,30,40)
        self.walls=cut_openings(data,[dict(id='d1',wall_id=data['partitions'][0]['id'],kind='door',offset_ft=4,width_ft=3)])
    def test_geometry(self):
        root=ET.fromstring(render_svg(30,40,self.rooms,self.walls)); ns={'s':'http://www.w3.org/2000/svg'}
        self.assertEqual(len(root.findall("s:g[@id='walls']/s:rect",ns)),len(self.walls['walls']))
        self.assertEqual(len(root.findall("s:g[@id='symbols']/s:path",ns)),1)
        self.assertIn('Living & dining',''.join(root.itertext()))
    def test_html(self):
        with tempfile.TemporaryDirectory() as d:
            p=export_layout_html(30,40,self.rooms,self.walls,Path(d)/'preview.html'); self.assertIn('type="checkbox"',p.read_text())
    def test_invalid(self):
        with self.assertRaises(ValueError): render_svg(0,40,self.rooms,self.walls)
if __name__=='__main__': unittest.main()
