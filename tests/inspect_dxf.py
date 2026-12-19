"""Inspect DXF files using ezdxf"""
import sys
sys.path.insert(0, r'G:\Architect\ArchAI')
import ezdxf

# Original benchmark output (successful)
original_dxf = r"G:\Architect\ArchAI\output\floorplan_30x40_4rooms_6ec8a8a0.dxf"
# Ensuite benchmark output (successful without entrance/circulation)
ensuite_dxf = r"G:\Architect\ArchAI\output\floorplan_30x40_4rooms_a8dd795c.dxf"

for name, path in [("ORIGINAL BENCHMARK", original_dxf), ("ENSUITE BENCHMARK (no entrance)", ensuite_dxf)]:
    print(f"\n{'='*60}")
    print(f"=== {name} ===")
    print(f"=== {path} ===")
    print(f"{'='*60}")

    try:
        doc = ezdxf.readfile(path)

        # Drawing units
        units = doc.header.get('$INSUNITS', 'Unknown')
        print(f"Drawing units (INSUNITS): {units}")

        # Entity types and counts
        msp = doc.modelspace()
        entity_types = {}
        for entity in msp:
            entity_types[entity.dxftype()] = entity_types.get(entity.dxftype(), 0) + 1
        print(f"Entity types and counts:")
        for etype, count in sorted(entity_types.items()):
            print(f"  {etype}: {count}")

        # Layer names
        layers = [layer.dxf.name for layer in doc.layers]
        print(f"Layer names: {layers}")

        # Plot boundary - look for LWPOLYLINE or POLYLINE entities
        print("Plot boundary (LWPOLYLINE/POLYLINE):")
        for entity in msp:
            if entity.dxftype() in ('LWPOLYLINE', 'POLYLINE'):
                points = list(entity.get_points())
                layer = entity.dxf.layer
                print(f"  Layer: {layer}, Points: {len(points)}")
                for i, p in enumerate(points):
                    print(f"    {i}: ({p[0]:.2f}, {p[1]:.2f})")

        # Room coordinates and dimensions - look for text entities and polylines
        print("\nText entities (room labels/dimensions):")
        for entity in msp:
            if entity.dxftype() in ('TEXT', 'MTEXT'):
                text = entity.dxf.text if entity.dxftype() == 'TEXT' else entity.text
                layer = entity.dxf.layer
                pos = entity.dxf.insert
                print(f"  Layer: {layer}, Pos: ({pos[0]:.2f}, {pos[1]:.2f}), Text: {text[:80]}")

        # Dimension entities
        print("\nDimension entities:")
        for entity in msp:
            if 'DIMENSION' in entity.dxftype():
                layer = entity.dxf.layer
                print(f"  Type: {entity.dxftype()}, Layer: {layer}")

        # Physical walls - look for entities on wall layers
        print("\nEntities on wall layers (PHYSICAL_WALLS, WALLS, etc.):")
        for entity in msp:
            if 'WALL' in entity.dxf.layer.upper():
                print(f"  Type: {entity.dxftype()}, Layer: {entity.dxf.layer}")

        # Door openings - look for arcs or lines on door layers
        print("\nDoor entities (ARC on DOOR layer):")
        for entity in msp:
            if 'DOOR' in entity.dxf.layer.upper():
                print(f"  Type: {entity.dxftype()}, Layer: {entity.dxf.layer}")
                if entity.dxftype() == 'ARC':
                    print(f"    Center: ({entity.dxf.center[0]:.2f}, {entity.dxf.center[1]:.2f}), Radius: {entity.dxf.radius:.2f}, Start: {entity.dxf.start_angle:.1f}, End: {entity.dxf.end_angle:.1f}")

        # Window entities
        print("\nWindow entities:")
        for entity in msp:
            if 'WINDOW' in entity.dxf.layer.upper():
                print(f"  Type: {entity.dxftype()}, Layer: {entity.dxf.layer}")

        # Main entrance
        print("\nEntrance entities:")
        for entity in msp:
            if 'ENTRANCE' in entity.dxf.layer.upper():
                print(f"  Type: {entity.dxftype()}, Layer: {entity.dxf.layer}")

    except Exception as e:
        print(f"Error reading {path}: {e}")
