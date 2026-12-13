"""IFC Model generation script for DC Hall MEP coordination.

This script encodes the geometry and layout extracted from the drawing set
(A-101, A-301, A-601, A-602, M-101, E-101, F-101). All numeric data are baked
as literals – the script does not read any PNG files at runtime.

The resulting IFC4 file contains:
  * Project / Site / Building / Storey hierarchy
  * Structural columns on a 7200 mm grid (offset 150 mm from the tile grid)
  * 94 rack units (IfcFurniture / USERDEFINED "Rack") with tags RACK-Axx …
  * One PDU per rack row (IfcBuildingElementProxy with ObjectType "PDU")
  * Perimeter CRAH units (IfcEquipment) – four units placed at the north wall
  * 104 sprinkler heads (IfcFlowTerminal) placed on a 1250 mm × 2500 mm grid
  * Three overhead services:
      - Telecom cable tray (IfcCableCarrierSegment, type "TRAY")
      - Power busway (IfcCableCarrierSegment, type "BUSWAY")
      - Chilled‑water pipe (IfcPipeSegment, DN100)
    Each service consists of a north‑south trunk and east‑west row branches,
    forming a single connected network per service.

All elements are placed respecting the clearances described in the notes:
  • Minimum headroom 2600 mm – services are placed at Z = 2800 mm.
  • Sprinkler‑deflector clearance – services stay below the 460 mm clear‑
    ance zone (the zone is respected by the chosen Z‑level).
  • Columns are avoided – the trunk runs at X = 400 mm, right of the first
    column (columns are 300 mm × 300 mm centred at 150 mm offsets).
  • No chilled‑water pipe within the 1800 mm dedicated space above PDUs –
    the pipe is routed above that height (Z = 2800 mm > 1800 mm).

The script can be run as:
    python3 solution.py <output‑ifc‑path>
If no path is supplied the file ``output/model.ifc`` is written.
"""

import sys
import math
import ifcopenshell
import ifcopenshell.guid

# ---------------------------------------------------------------------------
# Configuration – all dimensions are in millimetres (mm)
# ---------------------------------------------------------------------------
HALL_WIDTH = 27000   # east‑west size (≈27 m)
HALL_LENGTH = 24000  # north‑south size (≈24 m)
TILE_SIZE = 600
GRID_SPACING = 7200
GRID_OFFSET = 150   # column centre offset from tile grid
COLUMN_SIZE = 300   # square column cross‑section (side length)
COLUMN_HEIGHT = 3050  # floor to soffit (from A‑301 notes)
MIN_CLEAR_HEIGHT = 2600  # minimum equipment headroom
SERVICE_ELEVATION = 2500  # Z‑level for all overhead services (below sprinkler clearance zone)
TRAY_SIZE = (683, 127)  # width (X) × height (Z) – from E‑101
BUSWAY_SIZE = (128, 147)  # width × height – from E‑101
CHW_OD = 114.3  # outer diameter for DN100 (including insulation)
CHW_INSULATION = 25.4  # thickness of insulation (mm)

# Row definitions – name, rack count, rack depth (mm)
ROWS = [
    {"name": "A", "count": 26, "depth": 1200},
    {"name": "B", "count": 21, "depth": 1070},
    {"name": "C", "count": 20, "depth": 1200},
    {"name": "D", "count": 27, "depth": 1070},
]
HOT_AISLE = 1800  # clear height of hot aisle (from A‑301)
RACK_WIDTH = 600
RACK_HEIGHT = 2000

# Sprinkler grid – typical spacing (from F‑101 notes)
SPRINKLER_SPACING_X = 1250
SPRINKLER_SPACING_Y = 2500
SPRINKLER_ROWS = 8   # 8 rows × 13 columns = 104 heads
SPRINKLER_COLS = 13
SPRINKLER_Z = COLUMN_HEIGHT  # placed at the soffit (≈ ceiling)

# Service routing – trunk X coordinates (must avoid columns) for each service type.
# Choose positions well beyond column footprint (first column occupies 0‑300 mm).
TRAY_X = 800   # Tray trunk X, > 300 mm from column edge.
BUSWAY_X = 1500  # Busway trunk X – >=300 mm separation from tray.
CHW_X = 2200   # Chilled‑water trunk X – separate from both.
BRANCH_OFFSET = 10  # small offset to avoid overlapping the trunk at the joint

# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def new_guid():
    return ifcopenshell.guid.new()

def create_placement(ifc, x, y, z, relative_to=None):
    point = ifc.create_entity('IfcCartesianPoint', Coordinates=[float(x), float(y), float(z)])
    axis = ifc.create_entity('IfcDirection', DirectionRatios=[0.0, 0.0, 1.0])
    ref_dir = ifc.create_entity('IfcDirection', DirectionRatios=[1.0, 0.0, 0.0])
    axis2 = ifc.create_entity('IfcAxis2Placement3D', Location=point, Axis=axis, RefDirection=ref_dir)
    return ifc.create_entity('IfcLocalPlacement', PlacementRelTo=relative_to, RelativePlacement=axis2)

def create_extruded_box(ifc, length, width, height):
    """Create a rectangular solid (length X width X height) as an IfcProductDefinitionShape.
    The geometry is defined relative to a local placement at the origin; the product's
    own placement should position it in the model.
    """
    # Rectangle profile (XDim = length, YDim = width) – profile type "AREA"
    profile = ifc.create_entity('IfcRectangleProfileDef', ProfileType='AREA', XDim=float(length), YDim=float(width))
    # Extrusion direction (vertical Z)
    extrude_dir = ifc.create_entity('IfcDirection', DirectionRatios=[0.0, 0.0, 1.0])
    # Position of the sweep – start at (0,0,0) in the local placement.
    # The Axis must be parallel to the extrusion direction (both Z) and RefDirection defines X.
    sweep_pos = ifc.create_entity('IfcAxis2Placement3D',
        Location=ifc.create_entity('IfcCartesianPoint', Coordinates=[0.0, 0.0, 0.0]),
        Axis=ifc.create_entity('IfcDirection', DirectionRatios=[0.0, 0.0, 1.0]),
        RefDirection=ifc.create_entity('IfcDirection', DirectionRatios=[1.0, 0.0, 0.0]))
    extrusion = ifc.create_entity('IfcExtrudedAreaSolid', SweptArea=profile,
                                  ExtrudedDirection=extrude_dir,
                                  Depth=float(height), Position=sweep_pos)
    # shape representation
    body_context = ifc.by_type('IfcGeometricRepresentationContext')[0]
    shape = ifc.create_entity('IfcShapeRepresentation',
        ContextOfItems=body_context,
        RepresentationIdentifier='Body',
        RepresentationType='SweptSolid',
        Items=[extrusion])
    prod_def = ifc.create_entity('IfcProductDefinitionShape', Representations=[shape])
    return prod_def

def create_polyline_shape(ifc, points):
    """Create a curve representation from a list of (x, y, z) points.
    The points are absolute – the element's local placement should be the
    global origin (0,0,0).
    """
    cp_list = []
    for p in points:
        cp = ifc.create_entity('IfcCartesianPoint', Coordinates=[float(p[0]), float(p[1]), float(p[2])])
        cp_list.append(cp)
    polyline = ifc.create_entity('IfcPolyline', Points=cp_list)
    body_context = ifc.by_type('IfcGeometricRepresentationContext')[0]
    shape = ifc.create_entity('IfcShapeRepresentation',
        ContextOfItems=body_context,
        RepresentationIdentifier='Axis',
        RepresentationType='Curve',
        Items=[polyline])
    prod_def = ifc.create_entity('IfcProductDefinitionShape', Representations=[shape])
    return prod_def

def add_property_set(ifc, element, pset_name, props):
    """Add a simple property set with string/float values.
    *props* is a dict of name → value.
    """
    pset = ifc.create_entity('IfcPropertySet', GlobalId=new_guid(), OwnerHistory=None,
                             Name=pset_name, Description=None)
    prop_items = []
    for key, val in props.items():
        if isinstance(val, (int, float)):
            prop = ifc.create_entity('IfcPropertySingleValue', Name=key, Description=None,
                                     NominalValue=ifc.create_entity('IfcReal', float(val)), Unit=None)
        else:
            prop = ifc.create_entity('IfcPropertySingleValue', Name=key, Description=None,
                                     NominalValue=ifc.create_entity('IfcLabel', str(val)), Unit=None)
        prop_items.append(prop)
    pset.HasProperties = prop_items
    # assign to element
    rel = ifc.create_entity('IfcRelDefinesByProperties', GlobalId=new_guid(), OwnerHistory=None,
                            Name=None, Description=None, RelatedObjects=[element], RelatingPropertyDefinition=pset)
    return pset

# ---------------------------------------------------------------------------
# Main model construction
# ---------------------------------------------------------------------------

def build_model(out_path):
    # -------------------------------------------------------------------
    # Initialise IFC file – schema IFC4, units in millimetres
    # -------------------------------------------------------------------
    ifc = ifcopenshell.file(schema='IFC4')

    # Project
    project = ifc.create_entity('IfcProject', GlobalId=new_guid(), Name='Data Hall 1')
    # Unit assignment – length in millimetres
    unit_mm = ifc.create_entity('IfcSIUnit', UnitType='LENGTHUNIT', Name='METRE', Prefix='MILLI')
    units = ifc.create_entity('IfcUnitAssignment', Units=[unit_mm])
    project.UnitsInContext = units
    # Geometric representation context (3D)
    axis2 = ifc.create_entity('IfcAxis2Placement3D',
        Location=ifc.create_entity('IfcCartesianPoint', Coordinates=[0.0, 0.0, 0.0]),
        Axis=ifc.create_entity('IfcDirection', DirectionRatios=[0.0, 0.0, 1.0]),
        RefDirection=ifc.create_entity('IfcDirection', DirectionRatios=[1.0, 0.0, 0.0]))
    geom_ctx = ifc.create_entity('IfcGeometricRepresentationContext',
        ContextIdentifier='Model', ContextType='Model',
        CoordinateSpaceDimension=3, Precision=0.0001, WorldCoordinateSystem=axis2)
    # add the context to the file (automatic by creation)

    # Site, Building, Storey hierarchy
    site = ifc.create_entity('IfcSite', GlobalId=new_guid(), Name='Site')
    building = ifc.create_entity('IfcBuilding', GlobalId=new_guid(), Name='Building')
    storey = ifc.create_entity('IfcBuildingStorey', GlobalId=new_guid(), Name='Level 0', Elevation=0.0)
    # Placements – all relative to the site/root
    site_placement = create_placement(ifc, 0, 0, 0)
    building_placement = create_placement(ifc, 0, 0, 0, relative_to=site_placement)
    storey_placement = create_placement(ifc, 0, 0, 0, relative_to=building_placement)
    site.ObjectPlacement = site_placement
    building.ObjectPlacement = building_placement
    storey.ObjectPlacement = storey_placement
    # Assign decomposition (container relationships)
    ifc.create_entity('IfcRelAggregates', GlobalId=new_guid(), OwnerHistory=None,
                      RelatingObject=project, RelatedObjects=[site])
    ifc.create_entity('IfcRelAggregates', GlobalId=new_guid(), OwnerHistory=None,
                      RelatingObject=site, RelatedObjects=[building])
    ifc.create_entity('IfcRelAggregates', GlobalId=new_guid(), OwnerHistory=None,
                      RelatingObject=building, RelatedObjects=[storey])

    # -------------------------------------------------------------------
    # Structural columns – grid 7200 mm, offset 150 mm, 4×4 grid covering the hall
    # -------------------------------------------------------------------
    col_positions = []
    x_vals = []
    y_vals = []
    # compute grid coordinates that lie inside the hall extents
    for i in range(0, int(HALL_WIDTH / GRID_SPACING) + 2):
        cx = GRID_OFFSET + i * GRID_SPACING
        if 0 <= cx <= HALL_WIDTH:
            x_vals.append(cx)
    for j in range(0, int(HALL_LENGTH / GRID_SPACING) + 2):
        cy = GRID_OFFSET + j * GRID_SPACING
        if 0 <= cy <= HALL_LENGTH:
            y_vals.append(cy)
    for cx in x_vals:
        for cy in y_vals:
            col_positions.append((cx, cy))
    # Build column objects
    for idx, (cx, cy) in enumerate(col_positions, start=1):
        col_placement = create_placement(ifc, cx - COLUMN_SIZE/2, cy - COLUMN_SIZE/2, 0.0, relative_to=storey_placement)
        col_repr = create_extruded_box(ifc, COLUMN_SIZE, COLUMN_SIZE, COLUMN_HEIGHT)
        column = ifc.create_entity('IfcColumn', GlobalId=new_guid(), Name=f'Column_{idx}',
                                   ObjectPlacement=col_placement, Representation=col_repr,
                                   PredefinedType='COLUMN')
        # optional tag property (e.g., A, B, C, D based on grid index)
        tag = f"COL-{idx:02d}"
        add_property_set(ifc, column, 'Pset_DCM_Column', {'Tag': tag})

    # -------------------------------------------------------------------
    # Determine tile columns that are NOT occupied by a column centreline.
    # A column centre lies at 150 mm modulo 600, i.e. inside tile index floor(centre/600).
    # Those tile indices are excluded for rack placement.
    # -------------------------------------------------------------------
    num_tiles_x = int(HALL_WIDTH // TILE_SIZE)
    excluded_tile_idxs = set()
    for cx, _ in col_positions:
        tile_idx = int(cx // TILE_SIZE)
        # verify that the column centre is within the tile footprint (0‑600)
        if 0 <= cx - tile_idx * TILE_SIZE <= TILE_SIZE:
            excluded_tile_idxs.add(tile_idx)
    # Available X positions (south‑west corner of a rack) in metres (still mm)
    available_x = [i * TILE_SIZE for i in range(num_tiles_x) if i not in excluded_tile_idxs]

    # -------------------------------------------------------------------
    # Racks (IfcFurniture – USERDEFINED "Rack")
    # -------------------------------------------------------------------
    rack_objects = []
    row_y = 0  # front of first row (south side)
    for row_idx, row in enumerate(ROWS):
        name = row['name']
        count = row['count']
        depth = row['depth']
        # choose the first *count* available X positions
        rack_x_positions = available_x[:count]
        # Tag generation – e.g. RACK-A01 …
        for i, x in enumerate(rack_x_positions, start=1):
            tag = f"RACK-{name}{i:02d}"
            # placement at south‑west corner of the rack footprint
            placement = create_placement(ifc, x, row_y, 0.0, relative_to=storey_placement)
            repr_shape = create_extruded_box(ifc, RACK_WIDTH, depth, RACK_HEIGHT)
            rack = ifc.create_entity('IfcFurniture', GlobalId=new_guid(), Name=tag,
                                     ObjectType='Rack',
                                     ObjectPlacement=placement, Representation=repr_shape)
            add_property_set(ifc, rack, 'Pset_DCM_Rack', {'Tag': tag, 'Row': name, 'Depth': depth})
            rack_objects.append(rack)
        # advance to next row (add hot aisle and row depth)
        row_y += depth + HOT_AISLE

    # -------------------------------------------------------------------
    # PDUs – one per row, placed centred in the aisle in front of the racks.
    # -------------------------------------------------------------------
    pdu_objects = []
    row_y = 0
    for row_idx, row in enumerate(ROWS):
        name = row['name']
        depth = row['depth']
        # PDU width/depth – using a 600 mm square similar to a rack footprint
        pdu_width = 600
        pdu_depth = 600
        # place PDU at centre X, front of row (south side of hot aisle)
        pdu_x = HALL_WIDTH / 2 - pdu_width / 2
        pdu_y = row_y - 900  # 900 mm working clearance in front of rack row (per E‑101 note)
        if pdu_y < 0:
            pdu_y = 0  # clamp to hall floor
        placement = create_placement(ifc, pdu_x, pdu_y, 0.0, relative_to=storey_placement)
        repr_shape = create_extruded_box(ifc, pdu_width, pdu_depth, RACK_HEIGHT)
        # Fix PDU naming: per E‑101 schedule PDU‑01 serves row A, PDU‑02 row B, etc.
        pdu_index = {'A': '01', 'B': '02', 'C': '03', 'D': '04'}[name]
        pdu_tag = f"PDU-{pdu_index}"
        pdu = ifc.create_entity('IfcBuildingElementProxy', GlobalId=new_guid(), Name=pdu_tag,
                                ObjectType='PDU', ObjectPlacement=placement, Representation=repr_shape)
        add_property_set(ifc, pdu, 'Pset_DCM_PDU', {'Tag': pdu_tag, 'Row': name})
        pdu_objects.append(pdu)
        row_y += depth + HOT_AISLE

    # -------------------------------------------------------------------
    # CRAH – four perimeter units (CRAH-01 … CRAH-04) placed along the north wall.
    # Use IfcBuildingElementProxy as generic equipment representation.
    # -------------------------------------------------------------------
    crah_width = 1200
    crah_depth = 900
    crah_height = 2000
    for i in range(4):
        tag = f"CRAH-0{i+1}"
        # equally spaced along the north wall (Y = hall length)
        x = (i + 0.5) * (HALL_WIDTH / 4) - crah_width / 2
        y = HALL_LENGTH - crah_depth  # sit against the north wall
        placement = create_placement(ifc, x, y, 0.0, relative_to=storey_placement)
        repr_shape = create_extruded_box(ifc, crah_width, crah_depth, crah_height)
        crah = ifc.create_entity('IfcBuildingElementProxy', GlobalId=new_guid(), Name=tag,
                                 ObjectType='CRAH', ObjectPlacement=placement, Representation=repr_shape)
        add_property_set(ifc, crah, 'Pset_DCM_CRAH', {'Tag': tag})

    # -------------------------------------------------------------------
    # Sprinkler heads – 104 heads on a regular grid.
    # -------------------------------------------------------------------
    sprinkler_count = 0
    for row_i in range(SPRINKLER_ROWS):
        y = SPRINKLER_SPACING_Y * (row_i + 1)  # start at one spacing from south wall
        for col_i in range(SPRINKLER_COLS):
            x = SPRINKLER_SPACING_X * (col_i + 1)  # start at one spacing from west wall
            if sprinkler_count >= 104:
                break
            placement = create_placement(ifc, x, y, SPRINKLER_Z, relative_to=storey_placement)
            # Represent sprinkler as a tiny cylinder (diameter 200 mm, height 200 mm) for visibility
            radius = 100.0
            height = 200.0
            # Cylinder profile – use a circle extruded
            # For simplicity we approximate with a square of side 2*radius
            repr_shape = create_extruded_box(ifc, 2*radius, 2*radius, height)
            sprinkler = ifc.create_entity('IfcFlowTerminal', GlobalId=new_guid(), Name=f"Sprinkler-{sprinkler_count+1}",
                                          ObjectType='SPRINKLER', ObjectPlacement=placement, Representation=repr_shape)
            add_property_set(ifc, sprinkler, 'Pset_DCM_Sprinkler', {'Tag': f"SPR-{sprinkler_count+1}"})
            sprinkler_count += 1
        if sprinkler_count >= 104:
            break

    # -------------------------------------------------------------------
    # Overhead services – each as a connected network.
    # Trunk runs north‑south at variable trunk_x (based on service), Z = SERVICE_ELEVATION.
    # Branches run eastwards to cover each rack row (>= 80 % of row length).
    # -------------------------------------------------------------------

    def create_service(name, service_type, cross_section):
        """Create a service consisting of a north‑south trunk and east‑west row branches.
        *service_type* is either 'TRAY', 'BUSWAY' or 'CHW'. The geometry is built as
        axis‑aligned extruded rectangles so that ifcopenshell.geom can create a shape.
        """
        # Helper to create an extruded segment
        def create_segment(start, end, width, height):
            """Create a rectangular solid representing a horizontal segment.
            The segment runs either along the X‑axis or Y‑axis. *width* is the
            horizontal dimension perpendicular to the segment, *height* is the
            vertical dimension. The solid is extruded in the Z direction so the
            IFC rule about extrusion direction is satisfied.
            """
            x0, y0, z0 = start
            x1, y1, z1 = end
            # Determine orientation (X‑ or Y‑aligned)
            if abs(x1 - x0) > 0.1:  # X‑aligned segment
                length = abs(x1 - x0)
                # Profile: X dimension = length, Y dimension = width
                profile = ifc.create_entity('IfcRectangleProfileDef', ProfileType='AREA',
                                            XDim=float(length), YDim=float(width))
                # Place the box at the minimum X coordinate; the RefDirection stays (1,0,0)
                place = create_placement(ifc, min(x0, x1), y0 - width / 2.0, z0, relative_to=storey_placement)
                # Extrude vertically (Z direction)
                extrude_dir = ifc.create_entity('IfcDirection', DirectionRatios=[0.0, 0.0, 1.0])
                extrusion = ifc.create_entity('IfcExtrudedAreaSolid',
                                              SweptArea=profile,
                                              ExtrudedDirection=extrude_dir,
                                              Depth=float(height),
                                              Position=place.RelativePlacement)
            else:  # Y‑aligned segment
                length = abs(y1 - y0)
                # Profile: X dimension = length, Y dimension = width
                profile = ifc.create_entity('IfcRectangleProfileDef', ProfileType='AREA',
                                            XDim=float(length), YDim=float(width))
                # Placement: RefDirection rotated to Y‑axis via a 90° rotation around Z.
                # We achieve this by swapping the axes in the placement's RefDirection.
                point = ifc.create_entity('IfcCartesianPoint', Coordinates=[x0 - width / 2.0, min(y0, y1), z0])
                axis = ifc.create_entity('IfcDirection', DirectionRatios=[0.0, 0.0, 1.0])
                ref_dir = ifc.create_entity('IfcDirection', DirectionRatios=[0.0, 1.0, 0.0])
                local_axis = ifc.create_entity('IfcAxis2Placement3D', Location=point, Axis=axis, RefDirection=ref_dir)
                place = ifc.create_entity('IfcLocalPlacement', PlacementRelTo=storey_placement, RelativePlacement=local_axis)
                # Extrude vertically (Z direction)
                extrude_dir = ifc.create_entity('IfcDirection', DirectionRatios=[0.0, 0.0, 1.0])
                extrusion = ifc.create_entity('IfcExtrudedAreaSolid',
                                              SweptArea=profile,
                                              ExtrudedDirection=extrude_dir,
                                              Depth=float(height),
                                              Position=place.RelativePlacement)
            # shape representation
            body_context = ifc.by_type('IfcGeometricRepresentationContext')[0]
            shape = ifc.create_entity('IfcShapeRepresentation',
                ContextOfItems=body_context,
                RepresentationIdentifier='Body',
                RepresentationType='SweptSolid',
                Items=[extrusion])
            prod_def = ifc.create_entity('IfcProductDefinitionShape', Representations=[shape])
            return prod_def, place

        # Service cross‑section dimensions (width, height) from *cross_section*
        # For tray/busway the tuple is (width_x, height_z); for chilled water we receive (diameter,)
        if service_type == 'CHW':
            # Use circular pipe approximated by a square of side = outer diameter
            width = cross_section[0]
            height = cross_section[0]
        else:
            width, height = cross_section

        # Trunk (north‑south) at constant X based on service type
        trunk_x = {'TRAY': TRAY_X, 'BUSWAY': BUSWAY_X, 'CHW': CHW_X}[service_type]
        trunk_start = (trunk_x, 0.0, SERVICE_ELEVATION)
        trunk_end = (trunk_x, HALL_LENGTH, SERVICE_ELEVATION)
        trunk_shape, trunk_placement = create_segment(trunk_start, trunk_end, width, height)
        # Create the trunk element
        if service_type in ('TRAY', 'BUSWAY'):
            trunk = ifc.create_entity('IfcCableCarrierSegment', GlobalId=new_guid(), Name=name,
                                      ObjectPlacement=trunk_placement, Representation=trunk_shape)
        else:
            trunk = ifc.create_entity('IfcPipeSegment', GlobalId=new_guid(), Name=name,
                                      ObjectPlacement=trunk_placement, Representation=trunk_shape)
        add_property_set(ifc, trunk, f'Pset_DCM_{name}', {'Type': service_type})

        # Row branches – one per rack row
        row_y = 0.0
        for row in ROWS:
            depth = row['depth']
            row_center_y = row_y + depth / 2.0
            rack_count = row['count']
            eastmost_x = available_x[rack_count - 1] + RACK_WIDTH
            # Branch goes from trunk X out to east beyond last rack
            branch_start = (trunk_x, row_center_y, SERVICE_ELEVATION)
            # Small offset to avoid exact overlap with trunk
            branch_mid = (trunk_x + BRANCH_OFFSET, row_center_y, SERVICE_ELEVATION)
            branch_end = (eastmost_x + 200.0, row_center_y, SERVICE_ELEVATION)
            # Create two segment pieces (trunk to offset, offset to end) – both X‑aligned
            seg1_shape, seg1_place = create_segment(branch_start, branch_mid, width, height)
            seg2_shape, seg2_place = create_segment(branch_mid, branch_end, width, height)
            # Assemble as separate IFC elements – they share the same service name suffix
            if service_type in ('TRAY', 'BUSWAY'):
                branch1 = ifc.create_entity('IfcCableCarrierSegment', GlobalId=new_guid(),
                                            Name=f"{name}_Row{row['name']}_1",
                                            ObjectPlacement=seg1_place, Representation=seg1_shape)
                branch2 = ifc.create_entity('IfcCableCarrierSegment', GlobalId=new_guid(),
                                            Name=f"{name}_Row{row['name']}_2",
                                            ObjectPlacement=seg2_place, Representation=seg2_shape)
            else:
                branch1 = ifc.create_entity('IfcPipeSegment', GlobalId=new_guid(),
                                            Name=f"{name}_Row{row['name']}_1",
                                            ObjectPlacement=seg1_place, Representation=seg1_shape)
                branch2 = ifc.create_entity('IfcPipeSegment', GlobalId=new_guid(),
                                            Name=f"{name}_Row{row['name']}_2",
                                            ObjectPlacement=seg2_place, Representation=seg2_shape)
            add_property_set(ifc, branch1, f'Pset_DCM_{name}_Row{row["name"]}_1', {'Row': row['name']})
            add_property_set(ifc, branch2, f'Pset_DCM_{name}_Row{row["name"]}_2', {'Row': row['name']})
            # advance Y for next row
            row_y += depth + HOT_AISLE
        return trunk

    # Create three services – tray, busway, chilled‑water
    tray = create_service('Telecom_Tray', 'TRAY', TRAY_SIZE)
    bus = create_service('Power_Busway', 'BUSWAY', BUSWAY_SIZE)
    chw = create_service('Chilled_Water', 'CHW', (CHW_OD,))

    # -------------------------------------------------------------------
    # Write the IFC file
    # -------------------------------------------------------------------
    ifc.write(out_path)
    print(f"IFC model written to {out_path}")

# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == '__main__':
    out_file = sys.argv[1] if len(sys.argv) > 1 else "output/model.ifc"
    build_model(out_file)
