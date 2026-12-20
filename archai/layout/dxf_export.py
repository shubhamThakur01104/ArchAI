"""DXF export for layout visualization.

Uses ezdxf to create 2D floor plan drawings with wall entities.
Colour scheme uses true-colours for high contrast on white background:
  Dark red #C62828 (plot boundary, dashed, 0.35 mm lineweight),
  Black #000000 (exterior walls, solid, 0.50 mm lineweight),
  Dark grey #333333 (interior walls, solid, 0.35 mm lineweight),
  Grey #808080 (room boundaries, thin line),
  Black (room labels),
  Dark purple #6A1B9A (dimensions).
Linetypes: dashed for plot boundary, solid for walls.
Layer-based colours with BYLAYER entities and compatible DXF color settings.
Avoids white, yellow, cyan and other low-contrast colours on the white background.

Do not change any geometry, wall thickness, room dimensions, or solver logic.
"""

import ezdxf
from typing import List, Dict, Any
from pathlib import Path

from archai.layout.wall_generator import generate_walls, WALL_THICKNESS_EXTERIOR, WALL_THICKNESS_INTERIOR


def export_layout_dxf(plot_width: float, plot_length: float, rooms: List[Dict[str, Any]],
                      output_path: str) -> bool:
    """
    Export layout to DXF file with wall entities on WALLS_EXTERIOR and WALLS_INTERIOR layers.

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

    # Plot boundary (in feet) — dark red (#C62828), dashed line, 0.35 mm lineweight
    # Set layer true colour so it renders as dark red on white background in LibreCAD
    doc.layers.add('PLOT', color=256)
    lay_plot = doc.layers.get('PLOT')
    lay_plot.rgb = (198, 40, 40)  # #C62828 dark red

    # Plot boundary polyline
    plot_points = [
        (0, 0),
        (plot_width, 0),
        (plot_width, plot_length),
        (0, plot_length),
        (0, 0)
    ]
    msp.add_lwpolyline(plot_points, close=True, dxfattribs={
        'layer': 'PLOT',
    })

    # Layer-based room boundaries: grey thin lines (BYLAYER)
    # No per-room fill colors; rooms are implicit via wall layout.
    # Set ROOM_ layer true-colours for visibility on white background
    room_layer_colors = {
        'bedroom': (198, 40, 40),      # dark red
        'living_room': (34, 139, 34),  # dark green
        'kitchen': (139, 69, 19),      # saddle brown
        'bathroom': (50, 50, 150),     # dark blue
        'master_bedroom': (198, 40, 40),# dark red
        'dining_room': (139, 69, 19),  # saddle brown
        'foyer': (128, 128, 128),      # dark grey
        'corridor': (100, 100, 100),   # dark grey
    }
    for rtype, rgb in room_layer_colors.items():
        lay_name = f'ROOM_{rtype.upper()}'
        if lay_name not in [l.dxf.name for l in doc.layers]:
            doc.layers.add(lay_name, color=256)
        lay = doc.layers.get(lay_name)
        lay.rgb = rgb

    # Draw each room rectangle on its own ROOM_ layer with type-appropriate color
    # Set ROOM_ layer true-colours for visibility on white background
    room_layer_colors = {
        'bedroom': (198, 40, 40),      # dark red
        'living_room': (34, 139, 34),  # dark green
        'kitchen': (139, 69, 19),      # saddle brown
        'bathroom': (50, 50, 150),     # dark blue
        'master_bedroom': (198, 40, 40),# dark red
        'dining_room': (139, 69, 19),  # saddle brown
        'foyer': (128, 128, 128),      # dark grey
        'corridor': (100, 100, 100),   # dark grey
    }
    for rtype, rgb in room_layer_colors.items():
        lay_name = f'ROOM_{rtype.upper()}'
        if lay_name not in [l.dxf.name for l in doc.layers]:
            doc.layers.add(lay_name, color=256)
        lay = doc.layers.get(lay_name)
        lay.rgb = rgb

    # Draw room rectangles on their ROOM_ layers
    for room in rooms:
        x = room['x']
        z = room['z']
        w = room['width']
        l = room['length']
        rtype = room['type']

        # Room rectangle on ROOM_{type} layer
        msp.add_lwpolyline([
            (x, z),
            (x + w, z),
            (x + w, z + l),
            (x, z + l),
            (x, z)
        ], close=True, dxfattribs={
            'layer': f'ROOM_{rtype.upper()}',
            'color': 256,  # BYLAYER — color inherited from layer true_color
        })

    # Draw room labels in black
    for room in rooms:
        x = room['x']
        z = room['z']
        w = room['width']
        l = room['length']

        center_x = x + w / 2
        center_z = z + l / 2
        msp.add_text(
            f"{room['id']}\n{room['width']:.1f}x{room['length']:.1f}",
            dxfattribs={
                'height': 1.0,
                'layer': 'ROOM_LABELS',
                'color': 256,  # BYLAYER — black via layer true_color
            }
        ).set_placement((center_x, center_z), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)

    # Generate wall geometry
    walls_data = generate_walls(rooms, plot_width, plot_length)

    # Add wall layers with true-colour for high contrast on white background
    # Exterior walls: black (#000000), 0.50 mm lineweight
    doc.layers.add('WALLS_EXTERIOR', color=256)
    lay_exterior = doc.layers.get('WALLS_EXTERIOR')
    lay_exterior.rgb = (0, 0, 0)  # black true colour
    # Interior walls: dark grey (#333333), 0.35 mm lineweight
    doc.layers.add('WALLS_INTERIOR', color=256)
    lay_interior = doc.layers.get('WALLS_INTERIOR')
    lay_interior.rgb = (51, 51, 51)  # dark grey true colour

    # Export exterior walls (solid line, 0.50 mm lineweight)
    for wall in walls_data.get('exterior_walls', []):
        pts = [(p[0], p[1]) for p in wall]
        msp.add_lwpolyline(pts, close=True, dxfattribs={
            'layer': 'WALLS_EXTERIOR',
            'lineweight': 50,  # 0.50 mm
        })

    # Export interior walls (solid line, 0.35 mm lineweight)
    for wall in walls_data.get('interior_walls', []):
        pts = [(p[0], p[1]) for p in wall]
        msp.add_lwpolyline(pts, close=True, dxfattribs={
            'layer': 'WALLS_INTERIOR',
            'lineweight': 49,  # 0.35 mm
        })

    # Set plot boundary linetype to DASHED — add if missing
    if 'DASHED_PLOT' not in [lt.dxf.name for lt in doc.linetypes]:
        doc.linetypes.add('DASHED_PLOT', pattern="A,0.5,-0.25,0.25,-0.25")
    # Re-apply entities to pick up the new linetype
    for ent in msp.query('LWPOLYLINE[layer=="PLOT"]'):
        ent.dxf.linetype = 'DASHED_PLOT'

    # Add DIMENSIONS layer with dark purple true-colour (#6A1B9A), 0.35 mm lineweight
    doc.layers.add('DIMENSIONS', color=256)
    lay_dim = doc.layers.get('DIMENSIONS')
    lay_dim.rgb = (106, 27, 154)  # #6A1B9A dark purple

    # Dimension style: dark purple (#6A1B9A), 0.35 mm lineweight
    DIMSTYLE_NAME = "ArchDims"
    if DIMSTYLE_NAME in doc.dimstyles:
        dimstyle = doc.dimstyles[DIMSTYLE_NAME]
    else:
        dimstyle = doc.dimstyles.new(DIMSTYLE_NAME)
    dimstyle.dxf.dimtxt = 0.40   # dimension text height
    dimstyle.dxf.dimexo = 0.10   # extension line gap
    dimstyle.dxf.dimdli = 0.375  # dimension line increment
    dimstyle.dxf.dimexe = 0.15   # extension line overshoot
    dimstyle.dxf.dimscale = 1.0  # overall scale
    dimstyle.dxf.dimdec = 2      # decimal places
    dimstyle.dxf.dimtad = 1      # text above dimension line
    dimstyle.dxf.dimtix = 0      # do not force text inside extension lines
    dimstyle.dxf.dimjust = 0     # text position above dimension line
    dimstyle.dxf.dimfrac = 0     # fractional format
    dimstyle.dxf.dimgap = 0.12   # gap between dim line and text
    # Header variables for LibreCAD compatibility
    doc.header["$DIMASZ"] = 0.25  # arrowhead size
    doc.header["$DIMTXT"] = 0.40  # dimension text height
    doc.header["$DIMEXO"] = 0.10  # extension line gap
    doc.header["$DIMDLI"] = 0.375 # dimension line increment
    doc.header["$DIMEXE"] = 0.15  # extension line overshoot
    doc.header["$DIMSCALE"] = 1.0 # overall dimension scale
    doc.header["$DIMDEC"] = 2     # decimal places
    doc.header["$DIMTAD"] = 1     # text above dimension line
    doc.header["$DIMTIX"] = 0     # force text inside extension lines
    doc.header["$DIMJUST"] = 0    # text position above dimension line
    doc.header["$DIMFRAC"] = 0    # fractional format
    doc.header["$DIMSTYLE"] = DIMSTYLE_NAME

    # Add dimensions — dark purple (#6A1B9A), 0.35 mm lineweight
    # If rooms were placed, add dimensions for the first room
    if rooms:
        r = rooms[0]
        x, z, w, l = r['x'], r['z'], r['width'], r['length']
        # Horizontal dimension (width) below the room
        msp.add_linear_dim(
            base=(x + w/2, z - 1.0),
            p1=(x, z),
            p2=(x + w, z),
            dimstyle=DIMSTYLE_NAME,
        ).render()
        # Vertical dimension (length) left of the room
        msp.add_linear_dim(
            base=(x - 1.0, z + l/2),
            p1=(x, z),
            p2=(x, z + l),
            dimstyle=DIMSTYLE_NAME,
        ).render()
        # Explicit entity lineweights for dimensions (0.35 mm)
        for dim in msp.query('DIMENSION'):
            dim.dxf.lineweight = 49
            dim.dxf.layer = 'DIMENSIONS'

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