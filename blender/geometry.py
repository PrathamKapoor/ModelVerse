"""Procedural rounded-toy geometry builders for ModelVerse Decision Factory (Blender 4.5 LTS)."""
from __future__ import annotations

import math
import bmesh
import bpy
from config import BELT_TOP_Z, CONVEYOR_DEPTH, CONVEYOR_LEN, FOOT_HEIGHT, ROLLER_RADIUS, ROLLER_Z
from materials import add_ink_outline


def link_to(obj: bpy.types.Object, col: bpy.types.Collection) -> bpy.types.Object:
    if obj.name not in col.objects:
        col.objects.link(obj)
    return obj


def set_smooth(mesh: bpy.types.Mesh) -> None:
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()


def make_rounded_box(
    name: str,
    size: tuple[float, float, float],
    bevel_width: float,
    mat,
    col: bpy.types.Collection,
    *,
    segments: int = 5,
    loc: tuple[float, float, float] = (0, 0, 0),
    rot: tuple[float, float, float] = (0, 0, 0),
    outline_mat=None,
    outline_thickness: float = 0.010,
    parent=None,
) -> bpy.types.Object:
    sx, sy, sz = size
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    max_bev = min(sx, sy, sz) * 0.45
    bw = min(bevel_width, max_bev)
    bmesh.ops.bevel(
        bm,
        geom=list(bm.edges),
        offset=bw,
        offset_type="OFFSET",
        segments=segments,
        profile=0.55,
        affect="EDGES",
        clamp_overlap=True,
    )
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    if outline_mat:
        add_ink_outline(obj, outline_mat, thickness=outline_thickness)
    return link_to(obj, col)


def make_cylinder(
    name: str,
    radius: float,
    depth: float,
    mat,
    col: bpy.types.Collection,
    *,
    vertices: int = 36,
    loc: tuple[float, float, float] = (0, 0, 0),
    rot: tuple[float, float, float] = (0, 0, 0),
    bevel_width: float = 0.0,
    outline_mat=None,
    outline_thickness: float = 0.008,
    parent=None,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=vertices,
        radius1=radius,
        radius2=radius,
        depth=depth,
    )
    if bevel_width > 0:
        cap_edges = [
            e for e in bm.edges if len(e.link_faces) == 2 and abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4
        ]
        bmesh.ops.bevel(
            bm, geom=cap_edges, offset=bevel_width, segments=4, profile=0.55, affect="EDGES", clamp_overlap=True
        )
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    if outline_mat:
        add_ink_outline(obj, outline_mat, thickness=outline_thickness)
    return link_to(obj, col)


def make_uv_sphere(
    name: str,
    radius: float,
    mat,
    col: bpy.types.Collection,
    *,
    loc: tuple[float, float, float] = (0, 0, 0),
    scale: tuple[float, float, float] = (1, 1, 1),
    parent=None,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=radius)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.scale = scale
    obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return link_to(obj, col)


def make_empty(name: str, loc: tuple[float, float, float], col: bpy.types.Collection, parent=None):
    emp = bpy.data.objects.new(name, None)
    emp.location = loc
    if parent:
        emp.parent = parent
    return link_to(emp, col)


def build_studio_stage(mats: dict, col: bpy.types.Collection) -> None:
    """Clean porcelain-gray architectural floor + curved backdrop + subtle fine grid lines."""
    # Large floor plane at Z=0
    mesh = bpy.data.meshes.new("MV_Floor_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=14.0)
    bm.to_mesh(mesh)
    bm.free()
    floor = bpy.data.objects.new("MV_Studio_Floor", mesh)
    floor.location = (0.0, 0.0, 0.0)
    floor.data.materials.append(mats["backdrop"])
    link_to(floor, col)

    # Curved studio cyclorama wall behind conveyor so horizon vanishes cleanly
    wall_mesh = bpy.data.meshes.new("MV_Cyc_Mesh")
    bm = bmesh.new()
    segs = 18
    r = 2.8
    half_w = 14.0
    pts = []
    for i in range(segs + 1):
        ang = -math.pi / 2 + (math.pi / 2) * (i / segs)
        y = 4.2 + math.sin(ang + math.pi / 2) * r
        z = (1.0 - math.cos(ang + math.pi / 2)) * r
        v1 = bm.verts.new((-half_w, y, z))
        v2 = bm.verts.new((half_w, y, z))
        pts.append((v1, v2))
    # Vertical extension up to sky
    top_v1 = bm.verts.new((-half_w, 4.2 + r, 11.0))
    top_v2 = bm.verts.new((half_w, 4.2 + r, 11.0))
    pts.append((top_v1, top_v2))
    for i in range(len(pts) - 1):
        bm.faces.new((pts[i][0], pts[i][1], pts[i + 1][1], pts[i + 1][0]))
    bm.to_mesh(wall_mesh)
    bm.free()
    set_smooth(wall_mesh)
    cyc = bpy.data.objects.new("MV_Studio_Cyc", wall_mesh)
    cyc.data.materials.append(mats["backdrop"])
    link_to(cyc, col)

    # Subtle architectural floor grid strips (thin 1.2cm raised 0.001m flush lines)
    grid_mesh = bpy.data.meshes.new("MV_FloorGrid_Mesh")
    bm = bmesh.new()
    step = 0.80
    extent = 6.4
    half_t = 0.007
    z = 0.002
    coords = [i * step for i in range(-8, 9)]
    for x in coords:
        v0 = bm.verts.new((x - half_t, -extent, z))
        v1 = bm.verts.new((x + half_t, -extent, z))
        v2 = bm.verts.new((x + half_t, extent, z))
        v3 = bm.verts.new((x - half_t, extent, z))
        bm.faces.new((v0, v1, v2, v3))
    for y in coords:
        v0 = bm.verts.new((-extent, y - half_t, z))
        v1 = bm.verts.new((extent, y - half_t, z))
        v2 = bm.verts.new((extent, y + half_t, z))
        v3 = bm.verts.new((-extent, y + half_t, z))
        bm.faces.new((v0, v1, v2, v3))
    bm.to_mesh(grid_mesh)
    bm.free()
    grid_obj = bpy.data.objects.new("MV_Floor_Grid", grid_mesh)
    grid_obj.data.materials.append(mats["grid_line"])
    link_to(grid_obj, col)


def build_conveyor(mats: dict, col: bpy.types.Collection) -> dict:
    """Short straight two-roller conveyor with rounded porcelain housing, grounded feet, and separator gate."""
    root = make_empty("MV_Conveyor_Root", (0.0, 0.0, 0.0), col)

    # Four sturdy rounded feet resting squarely at Z=0
    for ix, x in enumerate((-1.25, 1.25)):
        for iy, y in enumerate((-0.34, 0.34)):
            make_cylinder(
                f"MV_Conv_Foot_{ix}_{iy}",
                radius=0.11,
                depth=FOOT_HEIGHT + 0.04,
                mat=mats["porcelain_warm"],
                col=col,
                loc=(x, y, (FOOT_HEIGHT + 0.04) * 0.5),
                bevel_width=0.025,
                outline_mat=mats["outline_ink"],
                outline_thickness=0.008,
                parent=root,
            )

    # Rounded front & rear side-rails (porcelain cheeks cradling the rollers, flush ends)
    rail_len = CONVEYOR_LEN + 0.36
    for side, y in (("Front", -CONVEYOR_DEPTH * 0.5 - 0.08), ("Back", CONVEYOR_DEPTH * 0.5 + 0.08)):
        make_rounded_box(
            f"MV_Conv_Rail_{side}",
            size=(rail_len, 0.14, 0.34),
            bevel_width=0.055,
            mat=mats["porcelain"],
            col=col,
            segments=6,
            loc=(0.0, y, ROLLER_Z - 0.02),
            outline_mat=mats["outline_ink"] if side == "Front" else None,
            outline_thickness=0.009,
            parent=root,
        )

    # Flat inner support bed under the top belt
    make_rounded_box(
        "MV_Conv_Bed",
        size=(CONVEYOR_LEN - 0.06, CONVEYOR_DEPTH + 0.02, 0.24),
        bevel_width=0.03,
        mat=mats["porcelain_warm"],
        col=col,
        loc=(0.0, 0.0, ROLLER_Z - 0.02),
        parent=root,
    )

    # Two true rotating rollers at left/right ends
    rollers = []
    for label, x in (("Left", -CONVEYOR_LEN * 0.5), ("Right", CONVEYOR_LEN * 0.5)):
        r_piv = make_empty(f"MV_Roller_{label}_Pivot", (x, 0.0, ROLLER_Z), col, parent=root)
        make_cylinder(
            f"MV_Roller_{label}_Drum",
            radius=ROLLER_RADIUS,
            depth=CONVEYOR_DEPTH + 0.01,
            mat=mats["roller_body"],
            col=col,
            rot=(math.pi * 0.5, 0.0, 0.0),
            bevel_width=0.018,
            parent=r_piv,
        )
        # Violet outer end-caps & tiny offset dot pin so rotation is unmistakably readable!
        for cap_s, y in (("F", -CONVEYOR_DEPTH * 0.5 - 0.16), ("B", CONVEYOR_DEPTH * 0.5 + 0.16)):
            make_cylinder(
                f"MV_Roller_{label}_Hub_{cap_s}",
                radius=0.095,
                depth=0.07,
                mat=mats["roller_hub"],
                col=col,
                loc=(0.0, y, 0.0),
                rot=(math.pi * 0.5, 0.0, 0.0),
                bevel_width=0.015,
                outline_mat=mats["outline_ink"],
                outline_thickness=0.006,
                parent=r_piv,
            )
            make_cylinder(
                f"MV_Roller_{label}_Pin_{cap_s}",
                radius=0.022,
                depth=0.09,
                mat=mats["porcelain"],
                col=col,
                loc=(0.048, y, 0.0),
                rot=(math.pi * 0.5, 0.0, 0.0),
                parent=r_piv,
            )
        rollers.append(r_piv)

    # Continuous rounded-stadium belt wrapping tightly around both rollers!
    belt_mesh = bpy.data.meshes.new("MV_Belt_Mesh")
    bm = bmesh.new()
    belt_r = ROLLER_RADIUS + 0.025
    half_l = CONVEYOR_LEN * 0.5
    half_y = CONVEYOR_DEPTH * 0.5
    arc_segs = 18
    profile = []
    for i in range(arc_segs + 1):
        ang = math.pi * 0.5 - math.pi * (i / arc_segs)
        profile.append((half_l + belt_r * math.cos(ang), belt_r * math.sin(ang)))
    for i in range(arc_segs + 1):
        ang = -math.pi * 0.5 - math.pi * (i / arc_segs)
        profile.append((-half_l + belt_r * math.cos(ang), belt_r * math.sin(ang)))
    n = len(profile)
    # Outer belt shell (thickness 0.028 inward)
    inner_r = belt_r - 0.028
    outer_ring = []
    inner_ring = []
    for x, z in profile:
        cx = half_l if x > half_l else (-half_l if x < -half_l else x)
        dx, dz = x - cx, z
        dlen = math.hypot(dx, dz) or 1.0
        ix, iz = cx + dx * (inner_r / dlen), dz * (inner_r / dlen)
        outer_ring.append((bm.verts.new((x, -half_y, z)), bm.verts.new((x, half_y, z))))
        inner_ring.append((bm.verts.new((ix, -half_y, iz)), bm.verts.new((ix, half_y, iz))))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((outer_ring[i][0], outer_ring[j][0], outer_ring[j][1], outer_ring[i][1]))
        bm.faces.new((inner_ring[i][1], inner_ring[j][1], inner_ring[j][0], inner_ring[i][0]))
        bm.faces.new((outer_ring[i][0], inner_ring[i][0], inner_ring[j][0], outer_ring[j][0]))
        bm.faces.new((outer_ring[j][1], inner_ring[j][1], inner_ring[i][1], outer_ring[i][1]))
    bm.to_mesh(belt_mesh)
    bm.free()
    set_smooth(belt_mesh)
    belt = bpy.data.objects.new("MV_Conveyor_Belt", belt_mesh)
    belt.location = (0.0, 0.0, ROLLER_Z)
    belt.data.materials.append(mats["belt"])
    belt.parent = root
    link_to(belt, col)

    # Hinged separator gate mounted cleanly to the rear rail (for Clip C challenge)
    gate_base = make_rounded_box(
        "MV_Gate_Post",
        size=(0.18, 0.16, 0.42),
        bevel_width=0.04,
        mat=mats["violet"],
        col=col,
        loc=(0.55, CONVEYOR_DEPTH * 0.5 + 0.14, ROLLER_Z + 0.24),
        outline_mat=mats["outline_ink"],
        outline_thickness=0.008,
        parent=root,
    )
    gate_pivot = make_empty(
        "MV_Gate_Pivot", (0.55, CONVEYOR_DEPTH * 0.5 + 0.08, BELT_TOP_Z + 0.22), col, parent=root
    )
    make_cylinder(
        "MV_Gate_Hinge",
        radius=0.065,
        depth=0.14,
        mat=mats["deep_violet"],
        col=col,
        rot=(0.0, 0.0, 0.0),
        bevel_width=0.015,
        parent=gate_pivot,
    )
    make_rounded_box(
        "MV_Gate_Arm",
        size=(0.11, 0.88, 0.14),
        bevel_width=0.032,
        mat=mats["violet"],
        col=col,
        loc=(0.0, -0.44, 0.0),
        outline_mat=mats["outline_ink"],
        outline_thickness=0.008,
        parent=gate_pivot,
    )

    return {
        "root": root,
        "rollers": rollers,
        "belt": belt,
        "gate_pivot": gate_pivot,
        "gate_base": gate_base,
    }


def _add_eyes(
    parent,
    col: bpy.types.Collection,
    mats: dict,
    *,
    y_front: float,
    z_height: float,
    spacing: float = 0.11,
    radius: float = 0.042,
    glasses: bool = False,
) -> list:
    eyes = []
    for label, x in (("L", -spacing), ("R", spacing)):
        e = make_uv_sphere(
            f"{parent.name}_Eye_{label}",
            radius=radius,
            mat=mats["ink"],
            col=col,
            loc=(x, y_front, z_height),
            scale=(1.0, 0.55, 1.15),
            parent=parent,
        )
        # Tiny bright specular catchlight sphere
        make_uv_sphere(
            f"{parent.name}_Shine_{label}",
            radius=radius * 0.28,
            mat=mats["eye_shine"],
            col=col,
            loc=(x + radius * 0.28, y_front - radius * 0.45, z_height + radius * 0.32),
            parent=parent,
        )
        eyes.append(e)
        if glasses:
            # Rounded thin rim ring (torus-like cylinder ring approximation)
            bpy.ops.mesh.primitive_torus_add(
                major_radius=radius * 1.48,
                minor_radius=0.011,
                location=(0, 0, 0),
                rotation=(math.pi * 0.5, 0, 0),
            )
            rim = bpy.context.active_object
            rim.name = f"{parent.name}_Glass_{label}"
            rim.parent = parent
            rim.location = (x, y_front - 0.016, z_height)
            rim.data.materials.append(mats["ink"])
            for c in list(rim.users_collection):
                c.objects.unlink(rim)
            link_to(rim, col)
    if glasses:
        make_rounded_box(
            f"{parent.name}_Glass_Bridge",
            size=(spacing * 1.15, 0.018, 0.018),
            bevel_width=0.005,
            mat=mats["ink"],
            col=col,
            loc=(0, y_front - 0.016, z_height),
            parent=parent,
        )
    return eyes


def build_orchestrator_mascot(mats: dict, col: bpy.types.Collection, loc=(0.0, 0.88, 0.0)) -> dict:
    """Friendly porcelain rounded cuboid mascot with short feet, expressive eyes, and lilac adornment."""
    root = make_empty("MV_Mascot_Root", loc, col)
    body_pivot = make_empty("MV_Mascot_BodyPivot", (0.0, 0.0, 0.0), col, parent=root)

    # Comically short rounded feet grounded cleanly at Z=0
    for label, x in (("L", -0.15), ("R", 0.15)):
        make_rounded_box(
            f"MV_Mascot_Foot_{label}",
            size=(0.17, 0.24, 0.11),
            bevel_width=0.042,
            mat=mats["lilac"],
            col=col,
            segments=5,
            loc=(x, -0.04, 0.055),
            outline_mat=mats["outline_ink"],
            outline_thickness=0.009,
            parent=root,
        )

    # Main porcelain rounded cuboid body (soft matte ceramic vinyl) — taller so face always reads clearly
    make_rounded_box(
        "MV_Mascot_Body",
        size=(0.68, 0.50, 0.78),
        bevel_width=0.15,
        mat=mats["porcelain"],
        col=col,
        segments=7,
        loc=(0.0, 0.0, 0.47),
        outline_mat=mats["outline_ink"],
        outline_thickness=0.012,
        parent=body_pivot,
    )

    # Cute off-center lilac adornment cube tilted playfully on top-right
    adorn = make_rounded_box(
        "MV_Mascot_Adornment",
        size=(0.22, 0.19, 0.22),
        bevel_width=0.058,
        mat=mats["lilac"],
        col=col,
        segments=5,
        loc=(0.22, -0.02, 0.90),
        rot=(0.14, 0.20, -0.18),
        outline_mat=mats["outline_ink"],
        outline_thickness=0.009,
        parent=body_pivot,
    )

    eyes = _add_eyes(body_pivot, col, mats, y_front=-0.245, z_height=0.58, spacing=0.13, radius=0.052)

    # Tiny subtle smile mark (soft rounded pill)
    make_rounded_box(
        "MV_Mascot_Mouth",
        size=(0.10, 0.02, 0.024),
        bevel_width=0.010,
        mat=mats["ink"],
        col=col,
        loc=(0.0, -0.248, 0.46),
        parent=body_pivot,
    )

    return {"root": root, "body": body_pivot, "eyes": eyes, "adorn": adorn}


def build_seat_toy(kind: str, name: str, mats: dict, col: bpy.types.Collection, loc=(0, 0, 0)) -> dict:
    """Distinct rounded model-seat silhouettes (never clones)."""
    root = make_empty(name + "_Root", loc, col)
    body = make_empty(name + "_Body", (0, 0, 0), col, parent=root)
    if kind == "cube":
        make_rounded_box(
            name + "_Mesh",
            size=(0.44, 0.38, 0.44),
            bevel_width=0.10,
            mat=mats["lilac"],
            col=col,
            segments=6,
            loc=(0, 0, 0.22),
            outline_mat=mats["outline_ink"],
            outline_thickness=0.011,
            parent=body,
        )
        eyes = _add_eyes(body, col, mats, y_front=-0.19, z_height=0.25, spacing=0.085, radius=0.036)
    elif kind == "plus":
        make_rounded_box(
            name + "_Vert",
            size=(0.24, 0.34, 0.50),
            bevel_width=0.07,
            mat=mats["violet"],
            col=col,
            segments=5,
            loc=(0, 0, 0.25),
            outline_mat=mats["outline_ink"],
            outline_thickness=0.010,
            parent=body,
        )
        make_rounded_box(
            name + "_Horiz",
            size=(0.50, 0.34, 0.24),
            bevel_width=0.07,
            mat=mats["violet"],
            col=col,
            segments=5,
            loc=(0, 0, 0.25),
            outline_mat=mats["outline_ink"],
            outline_thickness=0.010,
            parent=body,
        )
        eyes = _add_eyes(body, col, mats, y_front=-0.175, z_height=0.26, spacing=0.085, radius=0.034, glasses=True)
    elif kind == "step":
        make_rounded_box(
            name + "_Base",
            size=(0.46, 0.36, 0.24),
            bevel_width=0.06,
            mat=mats["porcelain"],
            col=col,
            segments=5,
            loc=(0, 0, 0.12),
            outline_mat=mats["outline_ink"],
            outline_thickness=0.010,
            parent=body,
        )
        make_rounded_box(
            name + "_Top",
            size=(0.26, 0.34, 0.26),
            bevel_width=0.06,
            mat=mats["porcelain"],
            col=col,
            segments=5,
            loc=(-0.09, 0, 0.33),
            outline_mat=mats["outline_ink"],
            outline_thickness=0.010,
            parent=body,
        )
        eyes = _add_eyes(body, col, mats, y_front=-0.18, z_height=0.20, spacing=0.08, radius=0.034)
    elif kind == "capsule":
        make_cylinder(
            name + "_Cyl",
            radius=0.20,
            depth=0.46,
            mat=mats["deep_violet"],
            col=col,
            loc=(0, 0, 0.28),
            bevel_width=0.09,
            outline_mat=mats["outline_ink"],
            outline_thickness=0.010,
            parent=body,
        )
        eyes = _add_eyes(body, col, mats, y_front=-0.195, z_height=0.31, spacing=0.075, radius=0.032)
    else:
        raise ValueError(f"Unknown seat kind: {kind}")
    return {"root": root, "body": body, "eyes": eyes}


def build_evidence_tile(
    name: str,
    style: str,
    mats: dict,
    col: bpy.types.Collection,
    loc=(0, 0, BELT_TOP_Z),
    size=(0.48, 0.44, 0.12),
) -> bpy.types.Object:
    """Thick rounded evidence tile with raised geometric icon (never relies on color alone)."""
    root = make_empty(name + "_Root", loc, col)
    mat_map = {
        "lavender": mats["lavender_glass"],
        "porcelain": mats["porcelain"],
        "lilac": mats["lilac"],
        "violet": mats["violet"],
        "contradict": mats["porcelain"],
        "decision_v1": mats["lavender_glass"],
        "decision_v2": mats["deep_violet"],
    }
    base_mat = mat_map.get(style, mats["lavender_solid"])
    thick = size[2]
    make_rounded_box(
        name + "_Slab",
        size=size,
        bevel_width=min(size[2] * 0.36, 0.045),
        mat=base_mat,
        col=col,
        segments=5,
        loc=(0, 0, thick * 0.5),
        outline_mat=mats["outline_ink"],
        outline_thickness=0.008,
        parent=root,
    )
    if style == "contradict":
        # Raised berry-red X bars on top face
        for rot_z in (0.785, -0.785):
            make_rounded_box(
                f"{name}_X_{rot_z:.1f}",
                size=(0.24, 0.055, 0.038),
                bevel_width=0.012,
                mat=mats["semantic_bad"],
                col=col,
                loc=(0, 0, thick + 0.012),
                rot=(0, 0, rot_z),
                parent=root,
            )
    elif style in {"porcelain", "lilac", "decision_v1"}:
        # Raised clean inlay strip / dot icon
        make_rounded_box(
            f"{name}_Bar",
            size=(0.22, 0.05, 0.032),
            bevel_width=0.01,
            mat=mats["semantic_ok"] if style == "porcelain" else mats["deep_violet"],
            col=col,
            loc=(0, 0.05, thick + 0.01),
            parent=root,
        )
        make_rounded_box(
            f"{name}_Bar2",
            size=(0.14, 0.05, 0.032),
            bevel_width=0.01,
            mat=mats["violet"],
            col=col,
            loc=(-0.04, -0.05, thick + 0.01),
            parent=root,
        )
    elif style == "decision_v2":
        make_rounded_box(
            f"{name}_Badge",
            size=(0.22, 0.14, 0.04),
            bevel_width=0.015,
            mat=mats["lavender_solid"],
            col=col,
            loc=(0, 0, thick + 0.014),
            parent=root,
        )
    return root
