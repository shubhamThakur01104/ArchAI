#!/usr/bin/env python3
"""
Geometric feasibility analysis for 2BHK floor plan within 30x40 ft plot
with 5ft front/rear and 3ft side setbacks.
Building envelope: 24ft x 30ft
"""

# Plot dimensions (ft)
PLOT_W = 30
PLOT_D = 40

# Setbacks (ft)
SETBACK_FRONT = 5
SETBACK_REAR = 5
SETBACK_SIDE = 3

# Building envelope (ft)
BLDG_W = PLOT_W - 2 * SETBACK_SIDE  # 30 - 6 = 24
BLDG_D = PLOT_D - SETBACK_FRONT - SETBACK_REAR  # 40 - 10 = 30

print(f"Plot: {PLOT_W}' x {PLOT_D}'")
print(f"Building envelope: {BLDG_W}' x {BLDG_D}'")
print(f"Building envelope area: {BLDG_W * BLDG_D} sq ft")

# Room requirements (clear internal dimensions)
rooms = {
    "Living": (12, 14),      # 168 sq ft
    "Kitchen": (8, 10),      # 80 sq ft
    "Master Bedroom": (12, 14),  # 168 sq ft
    "En Suite Bath": (6, 8),     # 48 sq ft
    "Bedroom 2": (10, 12),       # 120 sq ft
    "Shared Bath": (6, 8),       # 48 sq ft
}

total_clear = sum(w * d for w, d in rooms.values())
print(f"\nTotal clear room area: {total_clear} sq ft")

# Wall thicknesses
EXT_WALL = 0.75  # ft
INT_WALL = 0.5   # ft (typical partition)
CORRIDOR_W = 3.5  # ft

# Estimate wall area
# Perimeter walls
perimeter = 2 * (BLDG_W + BLDG_D)
ext_wall_area = perimeter * EXT_WALL
print(f"\nExterior wall area (approx): {ext_wall_area:.1f} sq ft")

# Interior walls estimate (rough)
# Living-Kitchen shared wall: 10 ft (kitchen depth)
# Master-EnSuite shared wall: 8 ft
# Corridor walls: ~40 ft
int_wall_length = 10 + 8 + 40  # rough estimate
int_wall_area = int_wall_length * INT_WALL
print(f"Interior wall area (approx): {int_wall_area:.1f} sq ft")

# Corridor area (3.5 ft wide, ~20 ft long)
corridor_area = CORRIDOR_W * 20
print(f"Corridor area (approx): {corridor_area:.1f} sq ft")

total_estimated = total_clear + ext_wall_area + int_wall_area + corridor_area
print(f"\nTotal estimated footprint: {total_estimated:.1f} sq ft")
print(f"Building envelope area: {BLDG_W * BLDG_D} sq ft")
print(f"Utilization: {total_estimated / (BLDG_W * BLDG_D) * 100:.1f}%")

# Check if rooms can fit in 2D arrangement
print("\n=== 2D Layout Feasibility ===")
print(f"Building: {BLDG_W}' wide x {BLDG_D}' deep")

# Option 1: Two rows of rooms
# Row 1 (front): Living (12x14) + Kitchen (8x10) = 20ft wide, max 14ft deep
# Row 2 (rear): Master (12x14) + Bed2 (10x12) + baths
# Baths: EnSuite (6x8) attached to Master, Shared (6x8) near Bed2

# Front row width: 12 + 8 = 20 ft <= 24 ft ✓
# Front row depth: max(14, 10) = 14 ft
# Rear row width: 12 + 10 + 6 = 28 ft > 24 ft ✗ (with baths inline)

# Alternative: L-shaped or clustered
# Living (12x14) at front-left
# Kitchen (8x10) at front-right, adjacent to Living
# Master (12x14) at rear-left
# Bed2 (10x12) at rear-right
# EnSuite (6x8) attached to Master rear or side
# Shared bath (6x8) between Bed2 and corridor

# Let's check a specific arrangement:
# X from 0 to 24 (building coords), Z from 0 to 30

# Living: X=[0,12], Z=[0,14]  (front-left)
# Kitchen: X=[12,20], Z=[0,10]  (front-right, adjacent to living)
# Corridor: X=[12,15.5], Z=[10,25]  (3.5ft wide, behind kitchen/living)
# Master: X=[0,12], Z=[16,30]  (rear-left, 14ft deep starting at Z=16)
# EnSuite: X=[12,18], Z=[16,24]  (attached to master east, 6x8)
# Bed2: X=[15.5,25.5], Z=[16,28]  (rear-right, but 25.5 > 24!)

print("\n=== Testing specific arrangement ===")
# Building coords: X in [0, 24], Z in [0, 30]

# Living at front-left
living = (0, 0, 12, 14)  # x, z, w, d
# Kitchen at front-right, adjacent to living east wall
kitchen = (12, 0, 8, 10)
# Corridor behind kitchen, 3.5ft wide
corridor = (12, 10, 3.5, 20)  # Z from 10 to 30

# Master at rear-left
master = (0, 16, 12, 14)  # Z=16 to 30
# EnSuite attached to master east
ensuite = (12, 16, 6, 8)  # Z=16 to 24
# Bed2 at rear-right
bed2 = (18, 16, 10, 12)  # X=18 to 28 - EXCEEDS 24!
# Shared bath
shared_bath = (12, 24, 6, 8)  # X=12 to 18, Z=24 to 32 - exceeds!

print(f"Living: {living}")
print(f"Kitchen: {kitchen}")
print(f"Corridor: {corridor}")
print(f"Master: {master}")
print(f"EnSuite: {ensuite}")
print(f"Bed2: {bed2} - X max = {bed2[0]+bed2[2]} > 24!")
print(f"Shared bath: {shared_bath} - Z max = {shared_bath[1]+shared_bath[3]} > 30!")

# Try compressed layout
print("\n=== Compressed arrangement ===")
# Reduce corridor to 3ft? No, code requires 3.5ft
# Overlap corridor with room space?

# Living: X=[0,12], Z=[0,14]
# Kitchen: X=[12,20], Z=[0,10]
# Corridor: X=[9,12.5], Z=[10,30]  (3.5ft, under living east portion)
# Master: X=[0,12], Z=[14,28]
# EnSuite: X=[12,18], Z=[14,22]
# Bed2: X=[12.5,22.5], Z=[14,26]  (10x12)
# Shared bath: X=[18,24], Z=[26,34] - Z exceeds!

# What if Bed2 is 10x10 instead of 10x12? But requirement says 10x12.
# What if we rotate Bed2?
# Bed2: X=[14,24], Z=[14,24]  (10x10) - no, needs 12ft deep

# Try: Master at rear spanning full width?
# Master: X=[0,12], Z=[16,30] (12x14)
# Bed2: X=[12,22], Z=[16,28] (10x12) - fits in width!
# EnSuite: X=[0,6], Z=[16,24] (6x8) - attached to master west? But master at X=[0,12]
# Shared bath: X=[22,28] - exceeds!

# The issue: 12 + 10 = 22ft for two bedrooms, plus baths need more width.
# Building is only 24ft wide.

print("\n=== Minimum width needed ===")
# Two bedrooms side by side: 12 + 10 = 22ft
# Plus baths: EnSuite (6) + Shared (6) = 12ft additional if inline
# But baths can be behind or beside bedrooms

# Optimal: Master (12) + EnSuite (6) = 18ft wide cluster
# Bed2 (10) + Shared bath (6) = 16ft wide cluster
# Total: 18 + 16 = 34ft > 24ft

# Stack vertically?
# Master (12x14) + EnSuite (6x8) stacked: 12ft wide, 22ft deep
# Bed2 (10x12) + Shared bath (6x8) stacked: 10ft wide, 20ft deep
# Side by side: 22ft wide, max(22,20)=22ft deep
# Fits in 24x30! ✓

print("Stacked bedrooms arrangement:")
print("  Master+EnSuite: 12' wide x 22' deep (14+8)")
print("  Bed2+SharedBath: 10' wide x 20' deep (12+8)")
print("  Combined: 22' wide x 22' deep")
print("  Fits in 24' x 30' building envelope! ✓")

# Now front portion:
# Living (12x14) + Kitchen (8x10) side by side = 20ft wide, 14ft deep
# Remaining depth: 30 - 14 = 16ft for corridor + bedrooms
# But bedrooms need 22ft deep... CONFLICT!

print("\n=== Depth conflict ===")
print(f"Front zone (Living+Kitchen): 14ft deep")
print(f"Rear zone (Bedrooms+baths): 22ft deep")
print(f"Total needed: 36ft > 30ft building depth!")

# So we need to overlap or reduce
# Option: Living not full 14ft deep? But requirement says 12x14 clear.
# Option: Corridor runs alongside, not separate zone
# Option: Bedrooms not stacked full depth

# Let's try: Living 12x14 at front, Kitchen 8x10 beside it
# Corridor 3.5ft along side
# Master 12x14 behind living
# Bed2 10x12 behind kitchen + corridor
# Baths tucked in

# Building: X=[0,24], Z=[0,30]
# Living: X=[0,12], Z=[0,14]
# Kitchen: X=[12,20], Z=[0,10]
# Corridor: X=[20,23.5], Z=[0,30]  (3.5ft along east side, full depth)
# Master: X=[0,12], Z=[14,28]  (12x14)
# EnSuite: X=[12,18], Z=[14,22]  (6x8, east of master)
# Bed2: X=[12,22], Z=[14,26]  (10x12, south of ensuite? No, Z overlap)
#
# Wait: Master Z=[14,28], EnSuite Z=[14,22] - EnSuite fits within master depth
# Bed2 Z=[14,26] - overlaps with Master in Z but different X
# Master X=[0,12], Bed2 X=[12,22] - adjacent!
# Shared bath: X=[22,28] - exceeds 24!

# What if shared bath is at X=[18,24], Z=[26,34] - Z exceeds
# What if shared bath is X=[12,18], Z=[26,34] - Z exceeds, X overlaps Bed2

# Try rotating Bed2 to be 12x10 (12 wide, 10 deep)
# Bed2: X=[12,24], Z=[14,24] (12x10) - but requirement is 10x12!

# The requirements might be geometrically infeasible as stated.
# Let's check the original requirements more carefully.

print("\n=== REQUIREMENTS CHECK ===")
print("From the SVG comments:")
print("- Plot: 30x40 ft")
print("- Setbacks: 5 front, 5 rear, 3 sides")
print("- Building: 24x30 ft")
print("- Living: 12x14 clear")
print("- Kitchen: 8x10 clear")
print("- Master: 12x14 clear")
print("- EnSuite: 6x8 clear")
print("- Bed2: 10x12 clear")
print("- Shared bath: 6x8 clear")
print("- Corridor: 3.5 ft wide")
print("- Wall thickness: exterior 0.75, interior 0.5")

# Clear areas:
areas = {
    "Living": 12*14,
    "Kitchen": 8*10,
    "Master": 12*14,
    "EnSuite": 6*8,
    "Bed2": 10*12,
    "SharedBath": 6*8,
}
print(f"\nClear areas: {areas}")
print(f"Total clear: {sum(areas.values())} sq ft")

# With walls, each room grows:
# Living with walls: (12+1) x (14+1) = 13x15 = 195 (if surrounded)
# But shared walls count once...

# Let's do a proper packing analysis
print("\n=== PACKING ANALYSIS ===")
# Building envelope: 24 x 30 = 720 sq ft
# Total clear: 632 sq ft
# Remaining for walls/corridor: 88 sq ft
# Walls + corridor need more than 88 sq ft typically

print(f"Building envelope: {BLDG_W * BLDG_D} sq ft")
print(f"Total clear room area: {sum(areas.values())} sq ft")
print(f"Remaining for walls/circulation: {BLDG_W * BLDG_D - sum(areas.values())} sq ft")
print(f"Corridor alone (3.5 x 30): {3.5 * 30} sq ft")
print(f"Exterior walls (perimeter * 0.75): {2*(BLDG_W+BLDG_D)*0.75:.1f} sq ft")
print(f"Interior walls (est 60ft * 0.5): {60*0.5} sq ft")
print(f"Total walls+corridor estimate: {3.5*30 + 2*(BLDG_W+BLDG_D)*0.75 + 60*0.5:.1f} sq ft")

# The math doesn't work! 632 + ~200 = 832 > 720
# The requirements are geometrically infeasible.

print("\n=== CONCLUSION ===")
print("The stated requirements are GEOMETRICALLY INFEASIBLE.")
print(f"Building envelope: {BLDG_W * BLDG_D} = {BLDG_W * BLDG_D} sq ft")
print(f"Minimum needed (clear + walls + corridor): ~{sum(areas.values()) + 200} sq ft")
print("CONFLICT: Requirements exceed building envelope by ~100+ sq ft")

print("\nPossible resolutions:")
print("1. Reduce room sizes")
print("2. Increase plot size / reduce setbacks")
print("3. Remove a room")
print("4. Reduce corridor width (but code says 3.5ft mandatory)")
print("5. Allow rooms to extend into setback area (not allowed)")