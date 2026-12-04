r"""
Independent Residential BIM Specification, Indian Code/Vastu Validator,
and Deterministic Parametric Geometry Engine (units: millimetres).
"""
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Tuple

FT_TO_MM = 304.8

DISCLAIMER_TEXT = (
    "PRELIMINARY AI-GENERATED CONCEPTUAL DESIGN ONLY: Generated automatically for early "
    "space planning and visualization. Not a structural, architectural, MEP, or statutory "
    "approval drawing. Must be verified, designed, and signed off by a licensed Architect "
    "and Structural Engineer in accordance with NBC 2016, IS 456, IS 1893, and local "
    "Development Control Regulations (DCR) before construction."
)


@dataclass
class HouseSpec:
    project_name: str
    plot_width_ft: float
    plot_depth_ft: float
    storeys: int
    bedrooms: int
    bathrooms: int
    has_living: bool = True
    has_kitchen: bool = True
    has_staircase: bool = True
    has_terrace: bool = True
    floor_height_mm: float = 3200.0
    setback_front_ft: float = 3.0
    setback_rear_ft: float = 2.0
    setback_left_ft: float = 1.5
    setback_right_ft: float = 1.5
    vastu_enabled: bool = False
    vastu_auto_placement: bool = True
    plot_facing: str = "East"
    assumptions: List[str] = field(default_factory=list)
    disclaimer: str = DISCLAIMER_TEXT

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def check_missing_info(raw_data: Dict[str, Any]) -> List[str]:
    questions = []
    if not raw_data.get("plot_width_ft") or not raw_data.get("plot_depth_ft"):
        questions.append("Plot width and depth in feet (e.g., 30 ft x 40 ft)")
    if not raw_data.get("storeys"):
        questions.append("Number of storeys/floors (e.g., 1, 2, or 3)")
    if raw_data.get("bedrooms") is None:
        questions.append("Total number of bedrooms required")
    return questions


def validate_and_normalize_spec(raw: Dict[str, Any]) -> Tuple[HouseSpec, List[str]]:
    notes: List[str] = []
    w_ft = float(raw.get("plot_width_ft", 30.0))
    d_ft = float(raw.get("plot_depth_ft", 40.0))
    storeys = max(1, min(6, int(raw.get("storeys", 2))))
    bedrooms = max(1, min(12, int(raw.get("bedrooms", 3))))
    bathrooms = max(1, int(raw.get("bathrooms", max(2, bedrooms))))
    vastu = bool(raw.get("vastu_enabled", False))
    vastu_auto = bool(raw.get("vastu_auto_placement", True))
    facing = str(raw.get("plot_facing", "East")).capitalize()
    if facing not in {"North", "South", "East", "West"}:
        facing = "East"

    sb_front = float(raw.get("setback_front_ft", 3.0 if d_ft >= 35 else 0.0))
    sb_rear = float(raw.get("setback_rear_ft", 2.0 if d_ft >= 35 else 0.0))
    sb_left = float(raw.get("setback_left_ft", 1.5 if w_ft >= 28 else 0.0))
    sb_right = float(raw.get("setback_right_ft", 1.5 if w_ft >= 28 else 0.0))

    build_w_ft = w_ft - (sb_left + sb_right)
    build_d_ft = d_ft - (sb_front + sb_rear)

    if build_w_ft < 16.0 or build_d_ft < 20.0:
        notes.append(
            f"Code/Geometry Check: Buildable footprint ({build_w_ft:.1f} ft x {build_d_ft:.1f} ft) "
            "is compact after setbacks; verify local municipal DCR rules."
        )

    floor_h = float(raw.get("floor_height_mm", 3200.0))
    if floor_h < 2750.0:
        notes.append("NBC 2016 Check: Habitable room height must be >= 2.75 m; adjusted floor-to-floor to 3000 mm.")
        floor_h = 3000.0

    assumptions = list(raw.get("assumptions", []))
    assumptions.extend([
        "Outer walls: 230 mm (9 in) masonry; internal partitions: 115 mm (4.5 in).",
        f"Floor-to-floor height: {floor_h:.0f} mm (NBC 2016 compliant).",
        f"Setbacks (ft): Front={sb_front}, Rear={sb_rear}, Left={sb_left}, Right={sb_right}.",
        "Preliminary RCC columns (230x300 mm) placed at structural grid intersections.",
    ])
    if vastu:
        assumptions.append(
            "Vastu preference active (advisory): Kitchen oriented SE (Agni), Master Bedroom SW (Nairutya), "
            "Living/Entry NE/E/N where compatible with structural safety and NBC egress rules."
        )

    spec = HouseSpec(
        project_name=str(raw.get("project_name", f"House_{int(w_ft)}x{int(d_ft)}_G+{storeys-1}")),
        plot_width_ft=w_ft,
        plot_depth_ft=d_ft,
        storeys=storeys,
        bedrooms=bedrooms,
        bathrooms=bathrooms,
        has_living=bool(raw.get("has_living", True)),
        has_kitchen=bool(raw.get("has_kitchen", True)),
        has_staircase=bool(raw.get("has_staircase", storeys > 1)),
        has_terrace=bool(raw.get("has_terrace", True)),
        floor_height_mm=floor_h,
        setback_front_ft=sb_front,
        setback_rear_ft=sb_rear,
        setback_left_ft=sb_left,
        setback_right_ft=sb_right,
        vastu_enabled=vastu,
        vastu_auto_placement=vastu_auto,
        plot_facing=facing,
        assumptions=assumptions,
    )
    return spec, notes


def compute_vastu_utilities(spec: HouseSpec, plan: Dict[str, Any]) -> Dict[str, Any]:
    """Compute deterministic Vastu-aligned positions for utilities and pipe paths.

    Returns a dict with utilities, supply/drainage paths, and any adjustment notes.
    """
    plot_w = round(spec.plot_width_ft * FT_TO_MM)
    plot_d = round(spec.plot_depth_ft * FT_TO_MM)

    x0 = round(spec.setback_left_ft * FT_TO_MM)
    y0 = round(spec.setback_front_ft * FT_TO_MM)
    x1 = round(plot_w - spec.setback_right_ft * FT_TO_MM)
    y1 = round(plot_d - spec.setback_rear_ft * FT_TO_MM)

    bw = x1 - x0
    bd = y1 - y0

    # Vastu zone fractions (cardinal-relative)
    # Borewell/Sump: North-East quadrant
    # Overhead Tank: South-West quadrant
    # Septic Tank / Latrine: North-West or West zone
    # Supply pipes: from borewell to overhead tank (prefer West/South edges)
    # Drainage pipes: from latrines/bathrooms to septic tank (prefer North/West edges)

    facing = spec.plot_facing
    vastu_enabled = spec.vastu_enabled
    vastu_auto = spec.vastu_auto_placement

    notes: List[str] = []

    if not vastu_enabled or not vastu_auto:
        return {"enabled": False, "utilities": [], "supply_paths": [], "drainage_paths": [], "notes": ["Vastu auto-placement disabled."]}

    # Check minimum buildable dimensions for reliable placement
    min_bw = 5000  # 5m
    min_bd = 6000  # 6m
    if bw < min_bw or bd < min_bd:
        notes.append(f"Buildable area ({bw/1000:.1f}m x {bd/1000:.1f}m) is compact; Vastu zones may overlap with building footprint.")

    # Compute utility positions (mm, absolute plot coordinates)
    utilities = []

    # 1. Borewell / Sump - North-East (use facing to orient)
    if facing == "North":
        # North edge is "front" (y1), East is right (x1)
        bw_x = round(x0 + bw * 0.15)
        bw_y = round(y0 + bd * 0.85)
    elif facing == "South":
        # South edge is "front" (y0), East is right (x1)
        bw_x = round(x0 + bw * 0.15)
        bw_y = round(y0 + bd * 0.15)
    elif facing == "East":
        # East edge is "front" (x1), North is top (y1)
        bw_x = round(x0 + bw * 0.85)
        bw_y = round(y0 + bd * 0.15)
    else:  # West
        # West edge is "front" (x0), North is top (y1)
        bw_x = round(x0 + bw * 0.15)
        bw_y = round(y0 + bd * 0.15)

    utilities.append({
        "name": "Borewell/Sump",
        "type": "borewell",
        "at": [bw_x, bw_y],
        "level": "Plot",
        "zone": "NE",
        "diameter_mm": 150,
        "depth_mm": 45000,
        "notes": "Vastu: North-East (Eshanya) - ideal for water source",
    })

    # 2. Overhead Tank - South-West
    if facing == "North":
        ot_x = round(x0 + bw * 0.85)
        ot_y = round(y0 + bd * 0.15)
    elif facing == "South":
        ot_x = round(x0 + bw * 0.85)
        ot_y = round(y0 + bd * 0.85)
    elif facing == "East":
        ot_x = round(x0 + bw * 0.15)
        ot_y = round(y0 + bd * 0.85)
    else:  # West
        ot_x = round(x0 + bw * 0.85)
        ot_y = round(y0 + bd * 0.85)

    utilities.append({
        "name": "Overhead Water Tank",
        "type": "overhead_tank",
        "at": [ot_x, ot_y],
        "level": "Terrace/Roof",
        "zone": "SW",
        "capacity_litres": 2000,
        "notes": "Vastu: South-West (Nairutya) - ideal for overhead storage",
    })

    # 3. Septic Tank - North-West or West
    if facing == "North":
        st_x = round(x0 + bw * 0.15)
        st_y = round(y0 + bd * 0.15)
    elif facing == "South":
        st_x = round(x0 + bw * 0.85)
        st_y = round(y0 + bd * 0.85)
    elif facing == "East":
        st_x = round(x0 + bw * 0.15)
        st_y = round(y0 + bd * 0.85)
    else:  # West
        st_x = round(x0 + bw * 0.15)
        st_y = round(y0 + bd * 0.15)

    utilities.append({
        "name": "Septic Tank",
        "type": "septic_tank",
        "at": [st_x, st_y],
        "level": "Plot",
        "zone": "NW",
        "capacity_litres": 3000,
        "notes": "Vastu: North-West (Vayavya) or West - ideal for waste treatment",
    })

    # 4. Latrine/WC positions - derived from bathroom locations on each floor
    latrines = []
    for s_idx, st in enumerate(plan.get("storeys", []), 1):
        for rm in st.get("rooms", []):
            if rm.get("kind") == "bath":
                latrines.append({
                    "name": f"{rm['name']} WC",
                    "type": "latrine",
                    "at": rm.get("center", [0, 0]),
                    "level": st["level_name"],
                    "room_number": rm.get("number"),
                    "notes": f"Vastu: WC in {facing} bathroom - prefers NW/West zone",
                })

    # Supply pipe path: borewell -> pump -> overhead tank
    # Run along West or South boundary of buildable area
    supply_paths = [{
        "system": "supply_cw",
        "name": "Cold Water Supply",
        "points": [
            [bw_x, bw_y],  # borewell
            [x0, bw_y],    # to West edge
            [x0, ot_y],    # up/down to tank Y
            [ot_x, ot_y],  # to overhead tank
        ],
        "diameter_mm": 25,
        "material": "CPVC",
        "notes": "Supply: borewell → pump → overhead tank (routed along West/South edge)",
    }]

    # Drainage pipe paths: each latrine/bathroom -> septic tank
    drainage_paths = []
    for lat in latrines:
        lx, ly = lat["at"]
        drainage_paths.append({
            "system": "drainage",
            "name": f"Drainage - {lat['name']}",
            "points": [
                [lx, ly],     # latrine
                [lx, st_y],   # horizontal to septic Y
                [st_x, st_y], # to septic tank
            ],
            "diameter_mm": 110,
            "material": "PVC",
            "notes": f"Drainage: {lat['name']} → septic tank (routed along North/West edge)",
        })

    return {
        "enabled": True,
        "facing": facing,
        "utilities": utilities,
        "latrines": latrines,
        "supply_paths": supply_paths,
        "drainage_paths": drainage_paths,
        "notes": notes,
    }


def generate_parametric_plan(spec: HouseSpec) -> Dict[str, Any]:
    r"""Deterministic parametric geometry solver (millimetres)."""
    plot_w = round(spec.plot_width_ft * FT_TO_MM)
    plot_d = round(spec.plot_depth_ft * FT_TO_MM)

    x0 = round(spec.setback_left_ft * FT_TO_MM)
    y0 = round(spec.setback_front_ft * FT_TO_MM)
    x1 = round(plot_w - spec.setback_right_ft * FT_TO_MM)
    y1 = round(plot_d - spec.setback_rear_ft * FT_TO_MM)

    bw = x1 - x0
    bd = y1 - y0

    x_mid = round(x0 + bw * 0.52)
    y_front = round(y0 + bd * 0.36)
    y_rear = round(y0 + bd * 0.64)

    column_points = [[cx, cy] for cx in (x0, x_mid, x1) for cy in (y0, y_front, y_rear, y1)]

    elevations = [round(i * spec.floor_height_mm) for i in range(spec.storeys)]
    if spec.has_terrace:
        elevations.append(round(spec.storeys * spec.floor_height_mm))

    storeys_plan: List[Dict[str, Any]] = []
    nbc_warnings: List[str] = []
    equipment_plan: List[Dict[str, Any]] = [
        {
            "kind": "pump",
            "level_name": "Level 1",
            "elevation_mm": elevations[0],
            "at": [round(x0 + 400), round(y0 + 400)],
        }
    ]

    for s in range(1, spec.storeys + 1):
        level_name = f"Level {s}"
        slab_poly = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
        outer_loop = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
        x_bath = round(x0 + (x_mid - x0) * 0.55)

        interior_walls = [
            {"tag": f"L{s}_W_FRONT", "points": [[x0, y_front], [x1, y_front]], "type": "int-2x4"},
            {"tag": f"L{s}_W_FRONT_MID", "points": [[x_mid, y0], [x_mid, y_front]], "type": "int-2x4"},
            {"tag": f"L{s}_W_REAR_W", "points": [[x0, y_rear], [x_mid, y_rear]], "type": "int-2x4"},
            {"tag": f"L{s}_W_REAR_MID", "points": [[x_mid, y_rear], [x_mid, y1]], "type": "int-2x4"},
            {"tag": f"L{s}_W_BATH", "points": [[x_bath, y_front], [x_bath, y_rear]], "type": "int-100"},
        ]

        openings = [
            {"wall_tag": f"L{s}_W_FRONT", "kind": "door", "type": "door-single", "offset": round((x_mid - x0) * 0.5), "width": 950, "height": 2100},
            {"wall_tag": f"L{s}_W_REAR_W", "kind": "door", "type": "door-single", "offset": round((x_mid - x0) * 0.45), "width": 900, "height": 2100},
            {"wall_tag": f"L{s}_W_REAR_MID", "kind": "door", "type": "door-single", "offset": round((y1 - y_rear) * 0.35), "width": 900, "height": 2100},
            {"wall_tag": f"L{s}_W_BATH", "kind": "door", "type": "door-single", "offset": max(150, round(((y_rear - y_front) - 750) / 2)), "width": 750, "height": 2100},
            {"outer_edge": "NORTH", "kind": "window", "type": "win-casement", "offset": round((x_mid - x0) * 0.3), "width": 1500, "height": 1350, "sill": 900},
            {"outer_edge": "NORTH", "kind": "window", "type": "win-casement", "offset": round((x_mid - x0) + (x1 - x_mid) * 0.3), "width": 1500, "height": 1350, "sill": 900},
        ]

        if s == 1:
            openings.extend([
                {"wall_tag": f"L{s}_W_FRONT_MID", "kind": "door", "type": "door-single", "offset": round((y_front - y0) * 0.35), "width": 900, "height": 2100},
                {"outer_edge": "SOUTH", "kind": "door", "type": "door-double", "offset": round((x_mid - x0) * 0.25), "width": 1200, "height": 2100},
                {"outer_edge": "SOUTH", "kind": "window", "type": "win-casement", "offset": round((x_mid - x0) + (x1 - x_mid) * 0.3), "width": 1200, "height": 1200, "sill": 1050},
            ])
            rooms_meta = [
                {"name": "Living Room", "number": "101", "kind": "living", "center": [round((x0 + x_mid)/2), round((y0 + y_front)/2)], "area_sqm": round(((x_mid - x0) * (y_front - y0)) / 1e6, 2)},
                {"name": "Kitchen (SE)", "number": "102", "kind": "kitchen", "center": [round((x_mid + x1)/2), round((y0 + y_front)/2)], "area_sqm": round(((x1 - x_mid) * (y_front - y0)) / 1e6, 2)},
                {"name": "Common Bath", "number": "103", "kind": "bath", "center": [round((x0 + x_bath)/2), round((y_front + y_rear)/2)], "area_sqm": round(((x_bath - x0) * (y_rear - y_front)) / 1e6, 2)},
                {"name": "Ground Bedroom", "number": "104", "kind": "bedroom", "center": [round((x0 + x_mid)/2), round((y_rear + y1)/2)], "area_sqm": round(((x_mid - x0) * (y1 - y_rear)) / 1e6, 2)},
                {"name": "Dining & Hall", "number": "105", "kind": "dining", "center": [round((x_mid + x1)/2), round((y_rear + y1)/2)], "area_sqm": round(((x1 - x_mid) * (y1 - y_rear)) / 1e6, 2)},
            ]
        else:
            openings.append(
                {"outer_edge": "SOUTH", "kind": "window", "type": "win-casement", "offset": round((x_mid - x0) * 0.3), "width": 1500, "height": 1350, "sill": 900}
            )
            rooms_meta = [
                {"name": f"Bedroom {s}.1", "number": f"{s}01", "kind": "bedroom", "center": [round((x0 + x_mid)/2), round((y0 + y_front)/2)], "area_sqm": round(((x_mid - x0) * (y_front - y0)) / 1e6, 2)},
                {"name": f"Family Lounge", "number": f"{s}02", "kind": "living", "center": [round((x_mid + x1)/2), round((y0 + y_front)/2)], "area_sqm": round(((x1 - x_mid) * (y_front - y0)) / 1e6, 2)},
                {"name": f"Upper Bath", "number": f"{s}03", "kind": "bath", "center": [round((x0 + x_bath)/2), round((y_front + y_rear)/2)], "area_sqm": round(((x_bath - x0) * (y_rear - y_front)) / 1e6, 2)},
                {"name": f"Master Bedroom (SW)", "number": f"{s}04", "kind": "bedroom", "center": [round((x0 + x_mid)/2), round((y_rear + y1)/2)], "area_sqm": round(((x_mid - x0) * (y1 - y_rear)) / 1e6, 2)},
                {"name": f"Study / Dressing", "number": f"{s}05", "kind": "office", "center": [round((x_mid + x1)/2), round((y_rear + y1)/2)], "area_sqm": round(((x1 - x_mid) * (y1 - y_rear)) / 1e6, 2)},
            ]

        for rm in rooms_meta:
            if rm["kind"] == "bedroom" and rm["area_sqm"] < 9.5:
                nbc_warnings.append(f"NBC 2016 Check: {rm['name']} ({rm['area_sqm']} m2) is below 9.5 m2 minimum.")
            elif rm["kind"] == "kitchen" and rm["area_sqm"] < 5.0:
                nbc_warnings.append(f"NBC 2016 Check: {rm['name']} ({rm['area_sqm']} m2) is below 5.0 m2 minimum.")
            elif rm["kind"] == "bath" and rm["area_sqm"] < 1.8:
                nbc_warnings.append(f"NBC 2016 Check: {rm['name']} ({rm['area_sqm']} m2) is below 1.8 m2 minimum.")

        bath_room = next(rm for rm in rooms_meta if rm["kind"] == "bath")
        bath_x, bath_y = bath_room["center"]
        service_runs = [
            {
                "system": "cw",
                "points": [[x_bath - 100, y_front], [bath_x - 100, bath_y]],
                "diameter_mm": 20,
            },
            {
                "system": "hw",
                "points": [[x_bath - 200, y_front], [bath_x - 200, bath_y]],
                "diameter_mm": 20,
            },
        ]
        equipment_plan.append({
            "kind": "heater",
            "level_name": level_name,
            "elevation_mm": elevations[s - 1],
            "at": [bath_x, bath_y],
            "values": {"fuel": "electric"},
        })

        electrical_devices = []
        for room in rooms_meta:
            cx, cy = room["center"]
            suffix = room["number"]
            electrical_devices.extend([
                {"name": f"L{s}_{suffix}_LIGHT", "kind": "light", "at": [cx, cy]},
                {"name": f"L{s}_{suffix}_SWITCH", "kind": "switch", "at": [cx - 300, cy - 300]},
                {"name": f"L{s}_{suffix}_SOCKET", "kind": "socket", "at": [cx + 300, cy]},
            ])

        stairs = []
        if spec.has_staircase and (s < spec.storeys or spec.has_terrace):
            stairs.append({
                "kind": "l",
                "start": [round(x_mid + 600), round(y_front + 500)],
                "angle": 90,
                "width": 1000,
                "turn": "left",
            })

        storeys_plan.append({
            "storey_index": s,
            "level_name": level_name,
            "elevation_mm": elevations[s - 1],
            "slab_polygon": slab_poly,
            "outer_wall_loop": outer_loop,
            "outer_wall_type": "brick-2x4",
            "interior_walls": interior_walls,
            "openings": openings,
            "stairs": stairs,
            "rooms": rooms_meta,
            "columns": column_points,
            "mep_runs": service_runs,
            "electrical": {
                "devices": electrical_devices,
                "circuits": [{
                    "name": f"Level {s} Lighting and Power",
                    "device_names": [device["name"] for device in electrical_devices],
                }],
            },
        })

    terrace_plan = None
    if spec.has_terrace:
        terrace_plan = {
            "level_name": f"Level {spec.storeys + 1}",
            "elevation_mm": elevations[-1],
            "slab_polygon": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]],
            "parapet_loop": [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]],
            "parapet_height_mm": 1050,
        }
    equipment_plan.append({
        "kind": "tank",
        "level_name": terrace_plan["level_name"] if terrace_plan else f"Level {spec.storeys}",
        "elevation_mm": terrace_plan["elevation_mm"] if terrace_plan else elevations[-1],
        "at": [round(x1 - 1000), round(y1 - 1000)],
    })

    vastu_utils = compute_vastu_utilities(spec, {"storeys": storeys_plan})

    return {
        "plot_mm": {"width": plot_w, "depth": plot_d},
        "buildable_box_mm": {"x0": x0, "y0": y0, "x1": x1, "y1": y1, "width": bw, "depth": bd},
        "elevations_mm": elevations,
        "storeys": storeys_plan,
        "terrace": terrace_plan,
        "equipment": equipment_plan,
        "nbc_warnings": nbc_warnings,
        "disclaimer": spec.disclaimer,
        "vastu_utilities": vastu_utils,
    }
