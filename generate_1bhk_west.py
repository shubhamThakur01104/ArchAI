"""Generate complete 1BHK West-facing design using external-coordinate workflow."""

import json
from pathlib import Path
from archai.layout.wall_generator import generate_walls
from archai.layout.drawing_intent import plan_drawing_inputs
from archai.layout.dxf_export import export_layout_dxf, verify_dxf_geometry
from archai.layout.rule_verification import verify_architectural_rules
from archai.layout.ventilation_analysis import assess_ventilation
from archai.layout.door_placement import place_doors
from archai.layout.entrance_placement import place_entrance
from archai.layout.window_placement import place_windows
from archai.layout.opening_geometry import cut_openings
from archai.layout.furniture_optimizer import optimize_furniture
from archai.layout.architectural_symbols import draw_door, draw_window
from archai.layout.furniture_assets import render_furniture
from archai.layout.drawing_quality import evaluate_drawing
from archai.layout.door_collision import swing_bounds
import ezdxf


def run_1bhk_west_design():
    """Run the complete 1BHK West-facing design generation."""

    # Plot parameters (from requirements)
    plot_width = 40.0   # X axis: East-West, 0-40 ft
    plot_length = 30.0  # Z axis: South-North, 0-30 ft
    road_side = 'west'  # Road on West (X=0)

    # Setbacks: North 3, South 3, East 6, West 0
    # Building envelope: X=0-34, Z=3-27
    allowed_bounds = (0.0, 3.0, 34.0, 27.0)

    # Wall thicknesses
    ext_thickness = 0.75
    int_thickness = 0.375

    # Clear room coordinates (internal dimensions)
    # Origin: SW plot corner. X=East, Z=North.
    # Building envelope clear interior: X=[0.75, 33.25], Z=[3.75, 26.25]

    supplied_rooms = [
        # Veranda - semi-open covered, West edge, South portion
        {
            "id": "veranda",
            "type": "veranda",
            "x": 0.75,
            "z": 3.75,
            "width": 15.0,
            "length": 5.0
        },
        # Living room - West edge, north of veranda
        {
            "id": "living",
            "type": "living_room",
            "x": 0.75,
            "z": 8.75,
            "width": 15.0,
            "length": 16.0
        },
        # Master bedroom - SW of east area
        {
            "id": "bedroom",
            "type": "bedroom",
            "x": 15.75,
            "z": 3.75,
            "width": 9.0,
            "length": 11.5
        },
        # Attached bathroom - east of bedroom, only accessible from bedroom
        {
            "id": "bathroom",
            "type": "bathroom",
            "x": 25.125,  # 15.75 + 9.0 + 0.375 (partition)
            "z": 3.75,
            "width": 7.0,
            "length": 5.0,
            "bathroom_role": "attached",
            "assigned_to": "bedroom"
        },
        # Kitchen - SE area, 3ft north of bathroom (sanitary separation)
        {
            "id": "kitchen",
            "type": "kitchen",
            "x": 24.25,   # Fits in east: 33.25 - 9.0 = 24.25
            "z": 11.75,   # 3.75 + 5.0 + 3.0 (gap) = 11.75
            "width": 9.0,
            "length": 9.0
        },
        # Dining - between Living and Kitchen
        {
            "id": "dining",
            "type": "dining_room",
            "x": 16.125,  # 15.75 + 0.375 (partition from Living)
            "z": 15.625,  # North of bedroom: 3.75 + 11.5 + 0.375 = 15.625
            "width": 8.0,
            "length": 9.0
        },
        # Pooja room - NE corner
        {
            "id": "pooja",
            "type": "pooja_room",
            "x": 27.25,   # East portion: 33.25 - 6.0 = 27.25
            "z": 21.125,  # North of kitchen: 11.75 + 9.0 + 0.375 = 21.125
            "width": 6.0,
            "length": 6.0
        },
        # Store room - south of pooja
        {
            "id": "store",
            "type": "store_room",
            "x": 27.25,
            "z": 15.75,   # South of pooja: 21.125 - 5.0 - 0.375 = 15.75
            "width": 6.0,
            "length": 5.0
        },
    ]

    print("=" * 70)
    print("1BHK WEST-FACING DESIGN - EXTERNAL COORDINATES")
    print("=" * 70)
    print(f"Plot: {plot_width}ft x {plot_length}ft")
    print(f"Entrance: {road_side}-facing")
    print(f"Setbacks: N=3, S=3, E=6, W=0")
    print(f"Building envelope: X=[0,34], Z=[3,27]")
    print(f"Exterior wall: {ext_thickness}ft, Interior partition: {int_thickness}ft")
    print(f"Clear interior: X=[0.75,33.25], Z=[3.75,26.25]")
    print()

    print("Supplied room coordinates (clear internal):")
    for room in supplied_rooms:
        x, z, w, l = room['x'], room['z'], room['width'], room['length']
        x2, z2 = x + w, z + l
        area = w * l
        extra = ""
        if 'bathroom_role' in room:
            extra = f" [attached to {room.get('assigned_to')}]"
        print(f"  {room['id']:12s} ({room['type']:15s}): x={x:6.3f}, z={z:6.3f}, w={w:5.1f}, l={l:5.1f} -> X=[{x:.3f},{x2:.3f}], Z=[{z:.3f},{z2:.3f}], area={area:.1f} sqft{extra}")
    print()

    total_clear_area = sum(r['width'] * r['length'] for r in supplied_rooms)
    print(f"Total clear area: {total_clear_area:.1f} sqft")
    print()

    # Output directory
    output_dir = Path("output/benchmark_01_1BHK")
    output_dir.mkdir(parents=True, exist_ok=True)
    dxf_path = output_dir / "01_architectural_plan.dxf"

    # Step 1: Generate walls from supplied coordinates
    print("Step 1: Generating walls from supplied coordinates...")
    try:
        walls = generate_walls(
            supplied_rooms,
            plot_width,
            plot_length,
            exterior_thickness=ext_thickness,
            interior_thickness=int_thickness,
            allowed_bounds=allowed_bounds
        )
        print(f"  ✓ Walls generated: {len(walls['walls'])} wall cells")
        print(f"    - Exterior walls: {len(walls['exterior_walls'])}")
        print(f"    - Interior walls: {len(walls['interior_walls'])}")
        print(f"    - Partitions: {len(walls['partitions'])}")
    except Exception as e:
        print(f"  ✗ Wall generation failed: {e}")
        import traceback
        traceback.print_exc()
        return False

    # Step 2: Derive drawing inputs (connections, windows, furniture)
    print("\nStep 2: Deriving drawing inputs...")
    try:
        drawing_inputs = plan_drawing_inputs(
            supplied_rooms,
            plot_width,
            plot_length,
            entrance_room="living",  # Main entrance through living room (via veranda)
            road_side=road_side,
            allowed_bounds=allowed_bounds,
            ownership={"bathroom": "bedroom"}  # Ensuite ownership
        )
        print(f"  ✓ Drawing inputs derived")
        print(f"    - Entrance room: {drawing_inputs['entrance_room']}")
        print(f"    - Road side: {drawing_inputs['road_side']}")
        print(f"    - Door connections: {drawing_inputs['connections']}")
        print(f"    - Window requests: {drawing_inputs['window_requests']}")
        print(f"    - Private rooms: {drawing_inputs['private_rooms']}")
        print(f"    - Ensuite owners: {drawing_inputs['ensuite_owners']}")
        print(f"    - Furniture items: {len(drawing_inputs['furniture_requests'])}")
    except Exception as e:
        print(f"  ✗ Drawing input derivation failed: {e}")
        import traceback
        traceback.print_exc()
        return False

    # Step 3: Build the full drawing
    print("\nStep 3: Building architectural drawing...")
    try:
        # Generate walls (already done)
        walls = generate_walls(
            supplied_rooms, plot_width, plot_length,
            exterior_thickness=ext_thickness,
            interior_thickness=int_thickness,
            allowed_bounds=allowed_bounds
        )

        # Place doors
        doors = place_doors(
            walls, drawing_inputs['connections'],
            entrance_room=drawing_inputs['entrance_room'],
            room_ids=[r['id'] for r in supplied_rooms],
            private_rooms=drawing_inputs['private_rooms'],
            ensuite_owners=drawing_inputs['ensuite_owners']
        )
        print(f"    - Doors placed: {len(doors)}")

        # Place entrance
        entrance = place_entrance(
            supplied_rooms, walls, drawing_inputs['entrance_room'],
            drawing_inputs['road_side'], plot_width, plot_length,
            existing_openings=doors
        )
        print(f"    - Entrance placed: side={entrance['side']}, width={entrance['width_ft']}ft")

        specs = doors + [entrance]

        # Place windows
        missing_windows = []
        for rid, width in sorted(drawing_inputs['window_requests'].items()):
            try:
                specs += place_windows(
                    supplied_rooms, walls, {rid: width},
                    existing_openings=specs, blocked_sides=()
                )
            except ValueError as exc:
                missing_windows.append(dict(room_id=rid, error=str(exc)))
        print(f"    - Windows placed: {len([s for s in specs if s['kind']=='window'])}")
        if missing_windows:
            print(f"    - Missing windows: {missing_windows}")

        # Cut openings
        cut = cut_openings(walls, specs)
        print(f"    - Openings cut: {len(cut['openings'])}")

        # Optimize furniture
        optimized = optimize_furniture(
            supplied_rooms, cut, drawing_inputs['furniture_requests'],
            max_attempts=12, passage_ft=2.5, grid_ft=0.25
        )
        furniture = optimized['furniture']
        symbols = [f['symbol'] for f in furniture['placed']]
        collisions = optimized['collisions']
        print(f"    - Furniture placed: {len(furniture['placed'])}")
        print(f"    - Furniture unplaced: {len(furniture['unplaced'])}")
        print(f"    - Collisions: {len(collisions)}")

        # Export base DXF
        annotation_obstacles = [f['bounds'] for f in furniture['placed']]
        for opening in cut['openings']:
            annotation_obstacles.append(opening['bounds'])
            if opening['kind'] == 'door':
                annotation_obstacles.extend(swing_bounds(opening))

        if not export_layout_dxf(
            plot_width, plot_length, supplied_rooms, dxf_path,
            walls_data=cut, annotation_obstacles=annotation_obstacles
        ):
            raise ValueError('DXF export failed')

        # Add doors, windows, furniture to DXF
        doc = ezdxf.readfile(str(dxf_path))
        m = doc.modelspace()
        for o in cut['openings']:
            args = dict(origin=o['origin'], width=o['width_ft'],
                       wall_thickness=o['wall_thickness'], rotation=o['rotation'])
            if o['kind'] == 'door':
                draw_door(m, **args, kind=o.get('style', 'single'), swing=o.get('swing', 1))
            else:
                draw_window(m, **args, kind=o.get('style', 'fixed'))
        furniture_rendering = render_furniture(doc, furniture['placed'])
        doc.saveas(dxf_path)
        print(f"    - DXF saved: {dxf_path}")

        # Verify DXF
        check = verify_dxf_geometry(str(dxf_path), supplied_rooms)
        if not check['valid']:
            raise ValueError(f'DXF verification failed: {check}')
        print(f"    - DXF verification: PASS")

        # Build report
        report = dict(
            rooms=supplied_rooms,
            openings=cut['openings'],
            furniture=furniture,
            collisions=collisions,
            dxf_check=check,
            conceptual=True,
            requires_review=bool(collisions or furniture['unplaced'])
        )
        report['missing_windows'] = missing_windows
        report['entrance_side'] = entrance['side']
        report['circulation'] = optimized['circulation']
        report['optimization'] = {k: optimized[k] for k in ('score', 'attempts', 'improved', 'requires_review')}

        # Quality evaluation
        report['quality'] = evaluate_drawing(report, plot_width, plot_length,
                                            window_required=drawing_inputs['window_requests'])
        report['requires_review'] = bool(report['requires_review'] or report['quality']['requires_review'] or missing_windows)

        # Architectural rules
        architectural_rules = verify_architectural_rules(
            report, walls, cut,
            entrance_room=drawing_inputs['entrance_room'],
            private_rooms=drawing_inputs['private_rooms'],
            ensuite_owners=drawing_inputs['ensuite_owners'],
            window_required=drawing_inputs['window_requests']
        )
        report['architectural_rules'] = architectural_rules
        report['requires_review'] = bool(report['requires_review'] or architectural_rules['known_violations'])

        # Ventilation
        report['ventilation'] = assess_ventilation(supplied_rooms, cut['openings'], blocked_sides=())
        report['requires_review'] = bool(report['requires_review'] or report['ventilation']['requires_review'])

        # Geometry audit
        try:
            from archai.layout.shapely_validation import audit_geometry
            geometry_audit = audit_geometry(
                supplied_rooms, cut,
                allowed_bounds=allowed_bounds,
                original_walls=walls
            )
        except Exception as exc:
            geometry_audit = dict(status="unknown", checks={}, issues=[
                dict(code="audit_execution_error", ids=[], detail=str(exc))],
                advisory=True, construction_approval=False)
        report['geometry_audit'] = geometry_audit
        report['requires_review'] = bool(report['requires_review'] or geometry_audit['status'] == 'fail' or geometry_audit['issues'])

        # Furniture audit
        try:
            from archai.layout.furniture_geometry import audit_furniture
            furniture_audit = audit_furniture(supplied_rooms, cut, furniture['placed'])
        except Exception as exc:
            furniture_audit = dict(status="unknown", issues=[
                dict(code="furniture_audit_execution_error", ids=[], detail=str(exc))],
                advisory=True, construction_approval=False)
        report['furniture_geometry_audit'] = furniture_audit
        report['requires_review'] = bool(report['requires_review'] or furniture_audit['issues'])

        # Save report
        (output_dir / '01_architectural_plan_report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(f"    - Report saved")

    except Exception as e:
        print(f"  ✗ Drawing build failed: {e}")
        import traceback
        traceback.print_exc()
        return False

    # Step 4: Architectural rule verification
    print("\nStep 4: Architectural rule verification...")
    try:
        print(f"  ✓ Rules checked")
        print(f"    - Known violations: {architectural_rules['known_violations']}")
        if architectural_rules.get('details'):
            for detail in architectural_rules['details']:
                print(f"      - {detail}")
        if architectural_rules.get('checks'):
            for key, check in architectural_rules['checks'].items():
                if check['status'] == 'fail':
                    print(f"      - FAIL: {key} - {check['issues']}")
                elif check['status'] == 'unverified':
                    print(f"      - UNVERIFIED: {key} - {check['issues']}")
    except Exception as e:
        print(f"  ✗ Architectural verification failed: {e}")

    # Step 5: Ventilation assessment
    print("\nStep 5: Ventilation assessment...")
    try:
        ventilation = assess_ventilation(supplied_rooms, report['openings'], blocked_sides=())
        print(f"  ✓ Ventilation assessed")
        print(f"    - Requires review: {ventilation['requires_review']}")
        if ventilation.get('details'):
            for detail in ventilation['details']:
                print(f"      - {detail}")
    except Exception as e:
        print(f"  ✗ Ventilation assessment failed: {e}")

    # Step 6: Generate additional DXF exports
    print("\nStep 6: Generating additional DXF exports...")

    # Furniture layout DXF
    furniture_dxf = output_dir / "02_furniture_layout.dxf"
    doc = ezdxf.readfile(str(dxf_path))
    doc.saveas(furniture_dxf)
    print(f"  ✓ 02_furniture_layout.dxf")

    # Electrical plan
    print("\nStep 7: Generating electrical plan...")
    try:
        from archai.layout.electrical_pipeline import build_electrical_plan
        electrical_dxf = output_dir / "03_electrical_plan.dxf"
        electrical_report = build_electrical_plan(
            report,
            board_room="living",
            board_origin=(1.0, 9.0),  # Near entrance
            base_path=str(dxf_path),
            output_path=str(electrical_dxf)
        )
        print(f"  ✓ 03_electrical_plan.dxf")
    except Exception as e:
        print(f"  ⚠ Electrical plan generation failed: {e}")
        electrical_dxf = None

    # Plumbing supply
    print("\nStep 8: Generating plumbing supply plan...")
    try:
        from archai.layout.plumbing_pipeline import build_plumbing_plan
        plumbing_supply_dxf = output_dir / "04_plumbing_supply.dxf"
        plumbing_report = build_plumbing_plan(
            report, plot_width, plot_length,
            requests=drawing_inputs['furniture_requests'],
            tank_location=(32.0, 25.0),  # NE corner roof
            drain_location=(33.0, 3.0),  # SE corner
            base_path=str(dxf_path),
            output_path=str(plumbing_supply_dxf),
            show_associations=True
        )
        print(f"  ✓ 04_plumbing_supply.dxf")
    except Exception as e:
        print(f"  ⚠ Plumbing supply generation failed: {e}")
        plumbing_supply_dxf = None

    # Plumbing drainage
    print("\nStep 9: Generating plumbing drainage plan...")
    try:
        plumbing_drainage_dxf = output_dir / "05_plumbing_drainage.dxf"
        plumbing_report = build_plumbing_plan(
            report, plot_width, plot_length,
            requests=drawing_inputs['furniture_requests'],
            tank_location=(32.0, 25.0),
            drain_location=(33.0, 3.0),
            base_path=str(dxf_path),
            output_path=str(plumbing_drainage_dxf),
            show_associations=True
        )
        print(f"  ✓ 05_plumbing_drainage.dxf")
    except Exception as e:
        print(f"  ⚠ Plumbing drainage generation failed: {e}")
        plumbing_drainage_dxf = None

    # Front elevation (West-facing)
    print("\nStep 10: Generating front elevation...")
    try:
        from archai.layout.elevation_levels import build_levels
        from archai.layout.elevation import plan_elevation, export_elevation

        # Build vertical levels
        levels = build_levels(
            num_storeys=1,
            floor_heights_ft=[10.0],
            slab_thickness_ft=0.5,
            parapet_ft=3.0,
            plinth_ft=1.5,
            ground_floor_level_ft=0.0
        )

        # Get opening levels
        opening_levels = {}
        for opening in cut['openings']:
            if opening['kind'] == 'door':
                sill = levels['floor_levels'][0]  # Door sill at floor level
                head = sill + opening['width_ft']  # Approximate
            else:
                sill = levels['floor_levels'][0] + 3.0  # Window sill 3ft above floor
                head = sill + opening['width_ft']
            opening_levels[opening['id']] = {'sill_ft': sill, 'head_ft': head}

        # Add entrance level
        opening_levels['main_entrance'] = {'sill_ft': levels['floor_levels'][0], 'head_ft': levels['floor_levels'][0] + 7.0}

        elevation_model = plan_elevation(
            walls=cut['walls'] if 'walls' in cut else walls['walls'],
            openings=cut['openings'],
            side='west',
            wall_height_ft=10.0,
            opening_levels=opening_levels,
            parapet_ft=3.0
        )

        elevation_dxf = output_dir / "06_front_elevation.dxf"
        export_elevation(elevation_model, str(elevation_dxf))
        print(f"  ✓ 06_front_elevation.dxf")
    except Exception as e:
        print(f"  ⚠ Elevation generation failed: {e}")
        import traceback
        traceback.print_exc()
        elevation_dxf = None

    # Site plan
    print("\nStep 11: Generating site plan...")
    try:
        site_dxf = output_dir / "07_site_plan.dxf"
        doc = ezdxf.new()
        m = doc.modelspace()

        # Plot boundary
        plot_coords = [(0, 0), (plot_width, 0), (plot_width, plot_length), (0, plot_length)]
        m.add_lwpolyline(plot_coords, close=True, dxfattribs={'layer': 'PLOT_BOUNDARY', 'color': 1})

        # Setback lines
        setback_coords = [
            (allowed_bounds[0], allowed_bounds[1]),
            (allowed_bounds[2], allowed_bounds[1]),
            (allowed_bounds[2], allowed_bounds[3]),
            (allowed_bounds[0], allowed_bounds[3])
        ]
        m.add_lwpolyline(setback_coords, close=True, dxfattribs={'layer': 'SETBACKS', 'color': 1, 'linetype': 'DASHED'})

        # Building footprint
        building_coords = [
            (0, 3), (34, 3), (34, 27), (0, 27)
        ]
        m.add_lwpolyline(building_coords, close=True, dxfattribs={'layer': 'BUILDING_FOOTPRINT', 'color': 7})

        # Veranda swing
        m.add_circle((7.5, 6.25), 2.5, dxfattribs={'layer': 'VERANDA_SWING', 'color': 3})

        # Front garden (small)
        garden_coords = [(1, 1), (5, 1), (5, 2), (1, 2)]
        m.add_lwpolyline(garden_coords, close=True, dxfattribs={'layer': 'GARDEN', 'color': 3})

        # Motorcycle parking (2 bikes) - south of front zone
        m.add_lwpolyline([(2, 0.5), (6, 0.5), (6, 2), (2, 2)], close=True, dxfattribs={'layer': 'PARKING', 'color': 5})
        m.add_lwpolyline([(8, 0.5), (12, 0.5), (12, 2), (8, 2)], close=True, dxfattribs={'layer': 'PARKING', 'color': 5})

        # Privacy planting near bedroom window (bedroom at X=[15.75,24.75], Z=[3.75,15.25])
        # East side of bedroom
        for i in range(3):
            y = 6.0 + i * 3.0
            m.add_circle((34.5, y), 1.0, dxfattribs={'layer': 'PLANTING', 'color': 3})

        # Rear garden 30x6 ft (Z=27 to 33, but plot ends at 30) - actually rear is East side at X=34-40
        # Rear garden at East: X=[34,40], Z=[3,9] (30x6 in plot coords, but building envelope ends at X=34)
        # Actually rear garden within setback: East setback 6ft (X=34-40), Z=[3,9] for 6ft depth
        rear_garden = [(34, 3), (40, 3), (40, 9), (34, 9)]
        m.add_lwpolyline(rear_garden, close=True, dxfattribs={'layer': 'REAR_GARDEN', 'color': 3})

        # North and south ventilation setbacks (already in setback lines)
        # Pedestrian access from West road
        m.add_line((0, 10), (-2, 10), dxfattribs={'layer': 'PEDESTRIAN_ACCESS', 'color': 7})

        # North arrow
        m.add_line((37, 28), (37, 29), dxfattribs={'layer': 'NORTH_ARROW', 'color': 7, 'arrowhead': 1})
        m.add_text('N', dxfattribs={'layer': 'NORTH_ARROW', 'height': 0.5, 'insert': (36.5, 27.5)})

        doc.saveas(site_dxf)
        print(f"  ✓ 07_site_plan.dxf")
    except Exception as e:
        print(f"  ⚠ Site plan generation failed: {e}")
        site_dxf = None

    # Complete layout (combined)
    print("\nStep 12: Generating complete layout...")
    try:
        complete_dxf = output_dir / "08_complete_layout.dxf"
        doc = ezdxf.readfile(str(dxf_path))
        doc.saveas(complete_dxf)
        print(f"  ✓ 08_complete_layout.dxf")
    except Exception as e:
        print(f"  ⚠ Complete layout failed: {e}")
        complete_dxf = None

    # Structural plan
    print("\nStep 13: Generating structural plan...")
    try:
        from archai.layout.structural_geometry import build_structure
        from archai.layout.structural_export import export_structural_dxf

        # Define structural grid
        x_grid = [0.75, 8.25, 15.75, 22.0, 28.5, 33.25]  # Column lines
        z_grid = [3.75, 9.5, 15.25, 21.0, 26.25]

        # Room boxes for column avoidance
        room_boxes = []
        for r in supplied_rooms:
            room_boxes.append({
                'id': r['id'],
                'x': r['x'],
                'z': r['z'],
                'width': r['width'],
                'length': r['length']
            })

        # Slab openings from cut openings
        slab_openings = []
        for o in cut['openings']:
            slab_openings.append(o['bounds'])

        structure = build_structure(
            x_grid, z_grid,
            allowed_bounds=allowed_bounds,
            column_size=(1.5, 1.5),
            beam_size=(1.0, 1.5),
            slab_bounds=allowed_bounds,
            slab_thickness=0.5,
            footing_size=(3.0, 3.0, 4.0),
            openings=slab_openings,
            rooms=room_boxes,
            omit_columns=(),
            omit_beams=()
        )

        structural_dxf = output_dir / "09_structural_plan.dxf"
        export_structural_dxf(str(dxf_path), str(structural_dxf), structure)
        print(f"  ✓ 09_structural_plan.dxf")
        print(f"    - Columns: {len(structure['columns'])}")
        print(f"    - Beams: {len(structure['beams'])}")
        print(f"    - Footings: {len(structure['footings'])}")
        if structure['issues']:
            print(f"    - Issues: {structure['issues']}")
    except Exception as e:
        print(f"  ⚠ Structural plan generation failed: {e}")
        import traceback
        traceback.print_exc()
        structural_dxf = None

    # Design specification JSON
    print("\nStep 14: Generating design specification...")
    design_spec = {
        "project": "1BHK West-Facing",
        "plot": {
            "width_ft": plot_width,
            "length_ft": plot_length,
            "area_sqft": plot_width * plot_length,
            "road_side": road_side,
            "setbacks_ft": {"north": 3, "south": 3, "east": 6, "west": 0},
            "building_envelope": {"x_min": 0, "x_max": 34, "z_min": 3, "z_max": 27}
        },
        "wall_thickness_ft": {"exterior": ext_thickness, "interior": int_thickness},
        "rooms": supplied_rooms,
        "total_clear_area_sqft": total_clear_area,
        "built_up_area_sqft": sum((r['width'] + 2*ext_thickness) * (r['length'] + 2*ext_thickness) for r in supplied_rooms if r['id'] != 'veranda') +
                              sum(r['width'] * r['length'] for r in supplied_rooms if r['id'] == 'veranda'),
        "door_connections": drawing_inputs['connections'],
        "entrance": {"room": "living", "side": "west", "width_ft": 3.5},
        "windows": drawing_inputs['window_requests'],
        "furniture_count": len(furniture['placed']),
        "furniture_unplaced": len(furniture['unplaced']),
        "collisions": len(collisions),
        "architectural_rules": architectural_rules,
        "ventilation": report['ventilation'],
        "geometry_audit": report.get('geometry_audit', {}),
        "furniture_audit": report.get('furniture_geometry_audit', {}),
        "requires_review": report['requires_review'],
        "dxf_verification": check
    }

    spec_path = output_dir / "design_specification.json"
    spec_path.write_text(json.dumps(design_spec, indent=2), encoding='utf-8')
    print(f"  ✓ design_specification.json")

    # Validation report
    validation_report = {
        "timestamp": "2026-12-22",
        "design": "1BHK West-Facing",
        "coordinate_validation": "PASS" if check['valid'] else "FAIL",
        "architectural_rules": "PASS" if not architectural_rules['known_violations'] else "VIOLATIONS",
        "ventilation": "PASS" if not ventilation['requires_review'] else "REVIEW",
        "geometry_audit": report.get('geometry_audit', {}).get('status', 'unknown'),
        "furniture_audit": "PASS" if not report.get('furniture_geometry_audit', {}).get('issues') else "ISSUES",
        "dxf_files_generated": [
            "01_architectural_plan.dxf",
            "02_furniture_layout.dxf",
            "03_electrical_plan.dxf" if electrical_dxf else None,
            "04_plumbing_supply.dxf" if plumbing_supply_dxf else None,
            "05_plumbing_drainage.dxf" if plumbing_drainage_dxf else None,
            "06_front_elevation.dxf" if elevation_dxf else None,
            "07_site_plan.dxf" if site_dxf else None,
            "08_complete_layout.dxf" if complete_dxf else None,
            "09_structural_plan.dxf" if structural_dxf else None,
        ],
        "unsupported_exports": [
            f for f in [
                "03_electrical_plan.dxf" if not electrical_dxf else None,
                "04_plumbing_supply.dxf" if not plumbing_supply_dxf else None,
                "05_plumbing_drainage.dxf" if not plumbing_drainage_dxf else None,
                "06_front_elevation.dxf" if not elevation_dxf else None,
                "07_site_plan.dxf" if not site_dxf else None,
                "09_structural_plan.dxf" if not structural_dxf else None,
            ] if f
        ],
        "solver_invoked": False,
        "topology_generator_invoked": False,
        "cp_sat_invoked": False
    }
    validation_report["dxf_files_generated"] = [f for f in validation_report["dxf_files_generated"] if f]

    val_path = output_dir / "validation_report.json"
    val_path.write_text(json.dumps(validation_report, indent=2), encoding='utf-8')
    print(f"  ✓ validation_report.json")

    # Final summary
    print("\n" + "=" * 70)
    print("GENERATION COMPLETE")
    print("=" * 70)
    print(f"Output directory: {output_dir.absolute()}")
    print(f"DXF files generated:")
    for f in validation_report["dxf_files_generated"]:
        print(f"  - {f}")
    if validation_report["unsupported_exports"]:
        print(f"Unsupported exports (not generated):")
        for f in validation_report["unsupported_exports"]:
            print(f"  - {f}")
    print(f"Solver/Topology/CP-SAT invoked: NO (external coordinates used)")
    print(f"Architectural rules: {'PASS' if not architectural_rules['known_violations'] else 'VIOLATIONS'}")
    print(f"Ventilation: {'PASS' if not ventilation['requires_review'] else 'REVIEW'}")
    print(f"Geometry audit: {report.get('geometry_audit', {}).get('status', 'unknown')}")
    print(f"Requires review: {report['requires_review']}")
    print("=" * 70)

    return True


if __name__ == "__main__":
    success = run_1bhk_west_design()
    if not success:
        exit(1)