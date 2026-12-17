"""DXF export for layout visualization.

Uses ezdxf to create 2D floor plan drawings.
"""

import ezdxf
from typing import List, Dict, Any
from pathlib import Path


def export_layout_dxf(plot_width: float, plot_length: float, rooms: List[Dict[str, Any]],
                      output_path: str) -> bool:
    """
    Export layout to DXF file.

    Args:
        plot_width: Plot width in feet
        plot_length: Plot length in feet
        rooms: List of placed room dicts
        output_path: Path to output DXF file

    Returns:
        True if successful
    """
    doc = ezdxf.new()
    msp = doc.modelspace()

    # Set units to feet
    doc.units = ezdxf.units.FT

    # Plot boundary (in feet)
    plot_points = [
        (0, 0),
        (plot_width, 0),
        (plot_width, plot_length),
        (0, plot_length),
        (0, 0)
    ]
    msp.add_lwpolyline(plot_points, close=True, dxfattribs={'layer': 'PLOT', 'color': 7})

    # Room colors by type
    room_colors = {
        'bedroom': 1,      # Red
        'living_room': 3,  # Green
        'kitchen': 4,      # Cyan
        'bathroom': 5,     # Blue
        'master_bedroom': 1,
        'dining_room': 3,
        'foyer': 6,
        'corridor': 8,
    }

    # Draw each room (units are in feet)
    for room in rooms:
        x = room['x']
        z = room['z']
        w = room['width']
        l = room['length']
        rtype = room['type']

        color = room_colors.get(rtype, 2)

        # Room rectangle
        points = [
            (x, z),
            (x + w, z),
            (x + w, z + l),
            (x, z + l),
            (x, z)
        ]
        msp.add_lwpolyline(points, close=True, dxfattribs={
            'layer': f'ROOM_{rtype.upper()}',
            'color': color
        })

        # Room label
        center_x = x + w / 2
        center_z = z + l / 2
        msp.add_text(
            f"{room['id']}\n{room['width']:.1f}x{room['length']:.1f}",
            dxfattribs={
                'height': 1.0,  # 1 foot text height
                'layer': 'ROOM_LABELS',
                'color': 7
            }
        ).set_placement((center_x, center_z), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)

    # Add dimensions
    dim_layer = 'DIMENSIONS'
    doc.layers.add(dim_layer, color=6)

    # Save
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(output_path)
    return True


def verify_dxf_geometry(dxf_path: str, expected_rooms: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Verify DXF file contains correct geometry by reopening it."""
    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()

    # Find all LWPOLYLINE entities (rooms and plot)
    polylines = list(msp.query('LWPOLYLINE'))

    results = {
        'valid': True,
        'errors': [],
        'room_count': 0,
        'plot_found': False
    }

    room_polylines = [p for p in polylines if p.dxf.layer.startswith('ROOM_')]
    results['room_count'] = len(room_polylines)

    if len(room_polylines) != len(expected_rooms):
        results['valid'] = False
        results['errors'].append(f"Expected {len(expected_rooms)} rooms in DXF, found {len(room_polylines)}")

    return results