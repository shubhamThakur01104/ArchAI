"""Generate a DXF drawing of a rectangular room using ezdxf.

Drawing units are in feet ($INSUNITS = 2). All dimensions in the code
are expressed in feet, and ezdxf stores them directly as drawing units.
Dimension styles and text placement are configured relative to feet so
that arrows, text heights and offsets are proportionate to a
12 × 14 ft room.
"""

import os

import ezdxf

DIMSTYLE_NAME = "RoomFeet"

# Dimension style values tuned for feet-based drawings.
# Defaults like DIMASZ=2.5 and DIMTXT=2.5 are far too large for feet
# units (they would be ~20% of a 12 ft room width).
DIM_STYLE = {
    "dimasz": 0.18,   # arrow size (~2 inches)
    "dimtxt": 0.25,   # dimension text height (~3 inches)
    "dimexo": 0.083,  # extension line offset (~1 inch)
    "dimdli": 0.375,  # dimension line increment
    "dimexe": 0.18,   # extension line extension beyond dimension line
    "dimscale": 1.0,
    "dimdec": 2,      # decimal places
    "dimtad": 1,      # dimension text above dimension line
    "dimtix": 0,      # do not force text inside extension lines
    "dimjust": 0,     # text position above dimension line
}

DIM_OFFSET = 0.5  # feet between wall and dimension line


def _configure_dimstyle(doc):
    """Create or update a feet-appropriate dimension style."""
    if DIMSTYLE_NAME in doc.dimstyles:
        dimstyle = doc.dimstyles[DIMSTYLE_NAME]
    else:
        dimstyle = doc.dimstyles.new(DIMSTYLE_NAME)
    for attr, value in DIM_STYLE.items():
        setattr(dimstyle.dxf, attr, value)
    return dimstyle


def create_room(name, width, length):
    """Create a rectangular room DXF drawing with dimensions and labels.

    Args:
        name: Room name (e.g. "Bedroom").
        width: Room width in feet.
        length: Room length in feet.

    Returns:
        ezdxf drawing document.
    """
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()

    # Set drawing units to feet ($INSUNITS = 2 means feet in DXF).
    doc.header["$INSUNITS"] = 2

    _configure_dimstyle(doc)

    # Rectangle corners in feet.
    p1 = (0, 0)
    p2 = (width, 0)
    p3 = (width, length)
    p4 = (0, length)

    # Draw walls as a closed polyline.
    msp.add_lwpolyline([p1, p2, p3, p4], close=True)

    # Dimension lines placed outside the walls.
    # Bottom width dimension: from (0,0) to (width, 0), drawn below the wall.
    msp.add_linear_dim(
        base=(width / 2, -DIM_OFFSET),
        p1=p1,
        p2=p2,
        dimstyle=DIMSTYLE_NAME,
    ).render()
    # Left length dimension: from (0,0) to (0, length), drawn left of the wall.
    msp.add_linear_dim(
        base=(-DIM_OFFSET, length / 2),
        p1=p1,
        p2=p4,
        angle=90,
        dimstyle=DIMSTYLE_NAME,
    ).render()

    # Room name at the center of the room, using MTEXT for reliable centering.
    center_x = width / 2
    center_y = length / 2
    msp.add_mtext(
        name,
        dxfattribs={
            "insert": (center_x, center_y),
            "char_height": 0.8,
            "attachment_point": 5,  # middle center
        },
    )

    # Floor area below the room name.
    area = width * length
    # Format area as integer when whole number (for consistency)
    area_display = int(area) if area == int(area) else area
    msp.add_mtext(
        f"Area: {area_display} sq ft",
        dxfattribs={
            "insert": (center_x, center_y - 1.5),
            "char_height": 0.4,
            "attachment_point": 5,  # middle center
        },
    )

    return doc


def verify(path):
    """Reopen the DXF file and check geometry, dimensions, text, and units."""
    print(f"\nVerifying {path}...")
    doc = ezdxf.readfile(path)
    msp = doc.modelspace()

    # Drawing units.
    units = doc.header.get("$INSUNITS", 0)
    print(f"Drawing units ($INSUNITS): {units} (2 = feet)")
    assert units == 2, f"Expected units=2 (feet), got {units}"

    entities = list(msp)
    print(f"Total entities in modelspace: {len(entities)}")

    # Walls (closed polyline).
    for entity in entities:
        if entity.dxftype() == "LWPOLYLINE":
            points = list(entity.get_points("xy"))
            print(f"LWPOLYLINE points: {points}")
            print(f"Closed: {entity.closed}")
            xs = [p[0] for p in points]
            ys = [p[1] for p in points]
            width = max(xs) - min(xs)
            length = max(ys) - min(ys)
            print(f"Verified width: {width} ft, length: {length} ft")
            print(f"Verified area: {width * length} sq ft")
            assert abs(width - 12) < 0.001, f"Width mismatch: {width}"
            assert abs(length - 14) < 0.001, f"Length mismatch: {length}"
            print("Geometry verification PASSED.")

    # Dimension entities and their measurements.
    dims = [e for e in entities if e.dxftype() == "DIMENSION"]
    print(f"Dimension entities: {len(dims)}")
    assert len(dims) >= 2, "Expected at least 2 dimension entities"

    # Check dimension line positions — ezdxf sets defpoint on the dimension line.
    # Horizontal dimension should be below the room (y < 0), vertical left (x < 0).
    for dim in dims:
        dimline = dim.dxf.defpoint
        print(f"Dimension line at: ({dimline.x:.2f}, {dimline.y:.2f})")

    horiz_dims = [d for d in dims if d.dxf.defpoint.y < 0]
    vert_dims = [d for d in dims if d.dxf.defpoint.x <= 0.1]  # at or left of room
    print(f"Horizontal dims (below room): {len(horiz_dims)}")
    print(f"Vertical dims (left of room): {len(vert_dims)}")
    assert len(horiz_dims) >= 1, "Missing horizontal dimension"
    assert len(vert_dims) >= 1, "Missing vertical dimension"
    print("Dimension placement verification PASSED.")

    # Text entities (room name and area).
    text_entities = [e for e in entities if e.dxftype() in ("TEXT", "MTEXT")]
    print(f"Text entities: {len(text_entities)}")
    texts = []
    insert_points = []
    for entity in text_entities:
        if entity.dxftype() == "MTEXT":
            text = entity.text
        else:
            text = entity.dxf.text
        insert = entity.dxf.insert
        print(f"  {entity.dxftype()}: '{text}' at insert=({insert.x:.2f}, {insert.y:.2f})")
        texts.append(text)
        insert_points.append((entity.dxftype(), text, (float(insert.x), float(insert.y))))

    assert "Bedroom" in texts, "Room name 'Bedroom' not found"
    assert "Area: 168 sq ft" in texts, "Area text 'Area: 168 sq ft' not found"
    print("Text content verification PASSED.")

    # Verify text insertion points are in the room interior.
    room_center_x = 12 / 2
    room_center_y = 14 / 2
    for etype, text, (x, y) in insert_points:
        assert 0 < x < 12, f"Text '{text}' insert x={x} outside room width"
        assert 0 < y < 14, f"Text '{text}' insert y={y} outside room length"
    print("Text insertion point verification PASSED.")

    print("\nAll verification checks PASSED.")

def main():
    output_dir = "output/floorplans"
    os.makedirs(output_dir, exist_ok=True)

    # Create a 12 x 14 bedroom.
    doc = create_room("Bedroom", width=12, length=14)

    output_path = os.path.join(output_dir, "bedroom.dxf")
    doc.saveas(output_path)
    print(f"Saved drawing to {output_path}")

    # Verify by reopening.
    verify(output_path)


if __name__ == "__main__":
    main()
