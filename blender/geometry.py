"""RC3 sculptural collectible-toy geometry: plump mascot, lilac conveyor + docks, seamless #E2E2E2 ground."""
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
    segments: int = 6,
    subsurf: int = 0,
    loc: tuple[float, float, float] = (0, 0, 0),
    rot: tuple[float, float, float] = (0, 0, 0),
    outline_mat=None,
    outline_thickness: float = 0.009,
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
    bw = min(bevel_width, min(sx, sy, sz) * 0.46)
    bmesh.ops.bevel(
        bm,
        geom=list(bm.edges),
        offset=bw,
        offset_type="OFFSET",
        segments=segments,
        profile=0.58,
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
    if subsurf > 0:
        sd = obj.modifiers.new(name="SmoothSub", type="SUBSURF")
        sd.levels = subsurf
        sd.render_levels = subsurf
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
    outline_thickness: float = 0.007,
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
            bm, geom=cap_edges, offset=bevel_width, segments=4, profile=0.56, affect="EDGES", clamp_overlap=True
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
    rot: tuple[float, float, float] = (0, 0, 0),
    parent=None,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=radius)
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.scale = scale
    obj.rotation_euler = rot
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
    """Seamless curved infinity cyclorama — ZERO floor grid, ZERO horizon seam (V08)."""
    import math

    mesh = bpy.data.meshes.new("MV_Cyc_Seamless_Mesh")
    bm = bmesh.new()
    half_w = 22.0
    # Long flat floor from Y=-14 to Y=+3.5, then huge smooth r=9m sweep upward!
    profile = [(-14.0, 0.0), (0.0, 0.0), (3.5, 0.0)]
    r = 9.0
    segs = 20
    for i in range(1, segs + 1):
        ang = (math.pi * 0.5) * (i / segs)
        profile.append((3.5 + r * math.sin(ang), r * (1.0 - math.cos(ang))))
    profile.append((3.5 + r, r + 10.0))
    rows = [(bm.verts.new((-half_w, y, z)), bm.verts.new((half_w, y, z))) for y, z in profile]
    for i in range(len(rows) - 1):
        bm.faces.new((rows[i][0], rows[i][1], rows[i + 1][1], rows[i + 1][0]))
    bm.to_mesh(mesh)
    bm.free()
    set_smooth(mesh)
    cyc = bpy.data.objects.new("MV_Studio_Cyc", mesh)
    cyc.data.materials.append(mats["floor"])
    link_to(cyc, col)


def build_conveyor(mats: dict, col: bpy.types.Collection) -> dict:
    """Compact, rounded porcelain/lilac toy transport appliance with supported entry/exit docks (V05/V06)."""
    root = make_empty("MV_Conveyor_Root", (0.0, 0.0, 0.0), col)

    # Four chunky splayed rounded pillar legs + soft dark rubber foot pads at Z=0
    for ix, x in enumerate((-0.98, 0.98)):
        for iy, y in enumerate((-0.36, 0.36)):
            make_cylinder(
                f"MV_Conv_Leg_{ix}_{iy}",
                radius=0.105,
                depth=FOOT_HEIGHT + 0.06,
                mat=mats["porcelain_trim"],
                col=col,
                loc=(x, y, (FOOT_HEIGHT + 0.06) * 0.5 + 0.02),
                bevel_width=0.032,
                outline_mat=mats["outline_ink"],
                outline_thickness=0.007,
                parent=root,
            )
            make_cylinder(
                f"MV_Conv_Pad_{ix}_{iy}",
                radius=0.125,
                depth=0.055,
                mat=mats["rubber_pad"],
                col=col,
                loc=(x, y, 0.0275),
                bevel_width=0.018,
                parent=root,
            )

    # Soft rounded porcelain side cheeks cradling the lilac belt (with restrained violet accent stripe)
    rail_len = CONVEYOR_LEN + 0.28
    for side, y in (("Front", -CONVEYOR_DEPTH * 0.5 - 0.09), ("Back", CONVEYOR_DEPTH * 0.5 + 0.09)):
        make_rounded_box(
            f"MV_Conv_Rail_{side}",
            size=(rail_len, 0.16, 0.38),
            bevel_width=0.085,
            mat=mats["porcelain"],
            col=col,
            segments=6,
            subsurf=1,
            loc=(0.0, y, ROLLER_Z - 0.01),
            outline_mat=mats["outline_ink"] if side == "Front" else None,
            outline_thickness=0.009,
            parent=root,
        )
    # Playful recessed violet inspection badge bar centered on the front cheek
    make_rounded_box(
        "MV_Conv_FrontTrim",
        size=(0.86, 0.045, 0.11),
        bevel_width=0.02,
        mat=mats["lilac"],
        col=col,
        loc=(0.0, -CONVEYOR_DEPTH * 0.5 - 0.175, ROLLER_Z - 0.01),
        outline_mat=mats["outline_ink"],
        outline_thickness=0.005,
        parent=root,
    )

    # Inner smooth porcelain support bed under top belt
    make_rounded_box(
        "MV_Conv_Bed",
        size=(CONVEYOR_LEN - 0.06, CONVEYOR_DEPTH + 0.02, 0.26),
        bevel_width=0.035,
        mat=mats["porcelain_trim"],
        col=col,
        loc=(0.0, 0.0, ROLLER_Z - 0.01),
        parent=root,
    )

    # Two prominent chunky rotating rollers with deep-violet hubs & white offset torque pins
    rollers = []
    for label, x in (("Left", -CONVEYOR_LEN * 0.5), ("Right", CONVEYOR_LEN * 0.5)):
        r_piv = make_empty(f"MV_Roller_{label}_Pivot", (x, 0.0, ROLLER_Z), col, parent=root)
        make_cylinder(
            f"MV_Roller_{label}_Drum",
            radius=ROLLER_RADIUS,
            depth=CONVEYOR_DEPTH + 0.02,
            mat=mats["roller_body"],
            col=col,
            rot=(math.pi * 0.5, 0.0, 0.0),
            bevel_width=0.022,
            parent=r_piv,
        )
        for cap_s, y in (("F", -CONVEYOR_DEPTH * 0.5 - 0.18), ("B", CONVEYOR_DEPTH * 0.5 + 0.18)):
            make_cylinder(
                f"MV_Roller_{label}_Hub_{cap_s}",
                radius=0.125,
                depth=0.085,
                mat=mats["roller_hub"],
                col=col,
                loc=(0.0, y, 0.0),
                rot=(math.pi * 0.5, 0.0, 0.0),
                bevel_width=0.024,
                outline_mat=mats["outline_ink"] if cap_s == "F" else None,
                outline_thickness=0.007,
                parent=r_piv,
            )
            make_cylinder(
                f"MV_Roller_{label}_Pin_{cap_s}",
                radius=0.032,
                depth=0.105,
                mat=mats["porcelain"],
                col=col,
                loc=(0.062, y, 0.0),
                rot=(math.pi * 0.5, 0.0, 0.0),
                parent=r_piv,
            )
        rollers.append(r_piv)

    # Continuous rounded-stadium matte lavender-lilac belt
    belt_mesh = bpy.data.meshes.new("MV_Belt_Mesh")
    bm = bmesh.new()
    belt_r = ROLLER_RADIUS + 0.028
    half_l = CONVEYOR_LEN * 0.5
    half_y = CONVEYOR_DEPTH * 0.5
    arc_segs = 22
    profile = []
    for i in range(arc_segs + 1):
        ang = math.pi * 0.5 - math.pi * (i / arc_segs)
        profile.append((half_l + belt_r * math.cos(ang), belt_r * math.sin(ang)))
    for i in range(arc_segs + 1):
        ang = -math.pi * 0.5 - math.pi * (i / arc_segs)
        profile.append((-half_l + belt_r * math.cos(ang), belt_r * math.sin(ang)))
    n = len(profile)
    inner_r = belt_r - 0.032
    outer_ring, inner_ring = [], []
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

    # Supported entry & exit dock tables (V06: ZERO tokens floating off open belt ends!)
    docks = []
    for label, x in (("Entry", -CONVEYOR_LEN * 0.5 - 0.72), ("Exit", CONVEYOR_LEN * 0.5 + 0.72)):
        d_root = make_empty(f"MV_Dock_{label}", (x, 0.0, 0.0), col, parent=root)
        make_rounded_box(
            f"MV_Dock_{label}_Top",
            size=(0.94, 0.88, 0.12),
            bevel_width=0.04,
            mat=mats["porcelain"],
            col=col,
            loc=(0.0, 0.0, BELT_TOP_Z - 0.06),
            outline_mat=mats["outline_ink"],
            outline_thickness=0.007,
            parent=d_root,
        )
        make_cylinder(
            f"MV_Dock_{label}_Leg",
            radius=0.12,
            depth=BELT_TOP_Z - 0.11,
            mat=mats["lavender_solid"],
            col=col,
            loc=(0.0, 0.0, (BELT_TOP_Z - 0.11) * 0.5),
            bevel_width=0.028,
            parent=d_root,
        )
        docks.append(d_root)

    # Hinged violet separator gate (for Clip C challenge)
    gate_base = make_rounded_box(
        "MV_Gate_Post",
        size=(0.20, 0.18, 0.46),
        bevel_width=0.048,
        mat=mats["violet"],
        col=col,
        loc=(0.52, CONVEYOR_DEPTH * 0.5 + 0.16, ROLLER_Z + 0.28),
        outline_mat=mats["outline_ink"],
        outline_thickness=0.008,
        parent=root,
    )
    gate_pivot = make_empty(
        "MV_Gate_Pivot", (0.52, CONVEYOR_DEPTH * 0.5 + 0.10, BELT_TOP_Z + 0.24), col, parent=root
    )
    make_cylinder(
        "MV_Gate_Hinge",
        radius=0.075,
        depth=0.16,
        mat=mats["deep_violet"],
        col=col,
        bevel_width=0.018,
        parent=gate_pivot,
    )
    make_rounded_box(
        "MV_Gate_Arm",
        size=(0.12, 0.90, 0.15),
        bevel_width=0.038,
        mat=mats["violet"],
        col=col,
        loc=(0.0, -0.45, 0.0),
        outline_mat=mats["outline_ink"],
        outline_thickness=0.008,
        parent=gate_pivot,
    )

    return {
        "root": root,
        "rollers": rollers,
        "belt": belt,
        "docks": docks,
        "gate_pivot": gate_pivot,
        "gate_base": gate_base,
    }


def _add_eyes_and_brows(
    parent,
    col: bpy.types.Collection,
    mats: dict,
    *,
    y_front: float,
    z_height: float,
    spacing: float = 0.14,
    radius: float = 0.056,
    with_brows: bool = True,
    with_cheeks: bool = True,
    glasses: bool = False,
) -> dict:
    eyes, brows = [], []
    for label, x in (("L", -spacing), ("R", spacing)):
        e = make_uv_sphere(
            f"{parent.name}_Eye_{label}",
            radius=radius,
            mat=mats["ink"],
            col=col,
            loc=(x, y_front, z_height),
            scale=(1.0, 0.52, 1.12),
            parent=parent,
        )
        make_uv_sphere(
            f"{parent.name}_Shine1_{label}",
            radius=radius * 0.30,
            mat=mats["eye_shine"],
            col=col,
            loc=(x + radius * 0.28, y_front - radius * 0.45, z_height + radius * 0.32),
            parent=parent,
        )
        make_uv_sphere(
            f"{parent.name}_Shine2_{label}",
            radius=radius * 0.13,
            mat=mats["eye_shine"],
            col=col,
            loc=(x - radius * 0.22, y_front - radius * 0.44, z_height - radius * 0.26),
            parent=parent,
        )
        eyes.append(e)
        if with_brows:
            b = make_rounded_box(
                f"{parent.name}_Brow_{label}",
                size=(radius * 1.45, 0.025, 0.028),
                bevel_width=0.011,
                mat=mats["deep_violet"],
                col=col,
                loc=(x, y_front - 0.008, z_height + radius * 1.75),
                parent=parent,
            )
            brows.append(b)
        if with_cheeks:
            make_uv_sphere(
                f"{parent.name}_Cheek_{label}",
                radius=radius * 0.68,
                mat=mats["cheek"],
                col=col,
                loc=(x + (-0.075 if label == "L" else 0.075), y_front + 0.012, z_height - radius * 1.2),
                scale=(1.25, 0.32, 0.72),
                parent=parent,
            )
        if glasses:
            bpy.ops.mesh.primitive_torus_add(
                major_radius=radius * 1.52,
                minor_radius=0.012,
                location=(0, 0, 0),
                rotation=(math.pi * 0.5, 0, 0),
            )
            rim = bpy.context.active_object
            rim.name = f"{parent.name}_Glass_{label}"
            rim.parent = parent
            rim.location = (x, y_front - 0.02, z_height)
            rim.data.materials.append(mats["ink"])
            for c in list(rim.users_collection):
                c.objects.unlink(rim)
            link_to(rim, col)
    if glasses:
        make_rounded_box(
            f"{parent.name}_Glass_Bridge",
            size=(spacing * 1.15, 0.02, 0.02),
            bevel_width=0.006,
            mat=mats["ink"],
            col=col,
            loc=(0, y_front - 0.02, z_height),
            parent=parent,
        )
    return {"eyes": eyes, "brows": brows}


def build_orchestrator_mascot(mats: dict, col: bpy.types.Collection, loc=(0.0, 1.04, 0.42)) -> dict:
    """V04: Plump, chunky, generously beveled collectible vinyl mascot with brows, cheeks, stubby arms, and hat nub."""
    root = make_empty("MV_Mascot_Root", loc, col)
    body_pivot = make_empty("MV_Mascot_BodyPivot", (0.0, 0.0, 0.0), col, parent=root)

    # Chunky lilac feet grounded squarely on dais
    for label, x in (("L", -0.20), ("R", 0.20)):
        make_rounded_box(
            f"MV_Mascot_Foot_{label}",
            size=(0.22, 0.30, 0.14),
            bevel_width=0.058,
            mat=mats["lilac"],
            col=col,
            segments=5,
            subsurf=1,
            loc=(x, -0.05, 0.07),
            outline_mat=mats["outline_ink"],
            outline_thickness=0.008,
            parent=root,
        )

    # Plump pillowy rounded cuboid body (sculptural toy silhouette!)
    make_rounded_box(
        "MV_Mascot_Body",
        size=(0.88, 0.64, 0.80),
        bevel_width=0.22,
        mat=mats["porcelain"],
        col=col,
        segments=7,
        subsurf=1,
        loc=(0.0, 0.0, 0.50),
        outline_mat=mats["outline_ink"],
        outline_thickness=0.011,
        parent=body_pivot,
    )

    # Cute stubby rounded vinyl side hands/arms for expressive posing
    arms = []
    for label, x, rz in (("L", -0.49, 0.25), ("R", 0.49, -0.25)):
        arm_piv = make_empty(f"MV_Mascot_ArmPivot_{label}", (x, -0.06, 0.44), col, parent=body_pivot)
        make_rounded_box(
            f"MV_Mascot_Arm_{label}",
            size=(0.16, 0.18, 0.28),
            bevel_width=0.068,
            mat=mats["lilac"],
            col=col,
            segments=5,
            loc=(0.0, 0.0, -0.08),
            rot=(0.0, rz, 0.0),
            outline_mat=mats["outline_ink"],
            outline_thickness=0.008,
            parent=arm_piv,
        )
        arms.append(arm_piv)

    # Violet connector collar + playful tilted lilac rounded block adornment
    make_cylinder(
        "MV_Mascot_HatNub",
        radius=0.068,
        depth=0.09,
        mat=mats["violet"],
        col=col,
        loc=(0.24, -0.02, 0.90),
        rot=(0.08, 0.18, 0.0),
        bevel_width=0.02,
        parent=body_pivot,
    )
    adorn = make_rounded_box(
        "MV_Mascot_Adornment",
        size=(0.25, 0.22, 0.23),
        bevel_width=0.072,
        mat=mats["lilac"],
        col=col,
        segments=5,
        subsurf=1,
        loc=(0.26, -0.02, 1.02),
        rot=(0.12, 0.22, -0.16),
        outline_mat=mats["outline_ink"],
        outline_thickness=0.009,
        parent=body_pivot,
    )

    face = _add_eyes_and_brows(
        body_pivot, col, mats, y_front=-0.31, z_height=0.58, spacing=0.165, radius=0.062
    )
    mouth = make_rounded_box(
        "MV_Mascot_Mouth",
        size=(0.11, 0.024, 0.028),
        bevel_width=0.012,
        mat=mats["ink"],
        col=col,
        loc=(0.0, -0.318, 0.43),
        parent=body_pivot,
    )

    return {
        "root": root,
        "body": body_pivot,
        "eyes": face["eyes"],
        "brows": face["brows"],
        "arms": arms,
        "mouth": mouth,
        "adorn": adorn,
    }


def build_seat_toy(kind: str, name: str, mats: dict, col: bpy.types.Collection, loc=(0, 0, 0)) -> dict:
    root = make_empty(name + "_Root", loc, col)
    body = make_empty(name + "_Body", (0, 0, 0), col, parent=root)
    if kind == "cube":
        make_rounded_box(
            name + "_Mesh",
            size=(0.50, 0.44, 0.48),
            bevel_width=0.14,
            mat=mats["lilac"],
            col=col,
            segments=6,
            subsurf=1,
            loc=(0, 0, 0.24),
            outline_mat=mats["outline_ink"],
            outline_thickness=0.010,
            parent=body,
        )
        face = _add_eyes_and_brows(body, col, mats, y_front=-0.22, z_height=0.27, spacing=0.10, radius=0.042, with_brows=False)
    elif kind == "plus":
        make_rounded_box(
            name + "_Vert",
            size=(0.28, 0.38, 0.56),
            bevel_width=0.09,
            mat=mats["violet"],
            col=col,
            segments=5,
            subsurf=1,
            loc=(0, 0, 0.28),
            outline_mat=mats["outline_ink"],
            outline_thickness=0.009,
            parent=body,
        )
        make_rounded_box(
            name + "_Horiz",
            size=(0.56, 0.38, 0.28),
            bevel_width=0.09,
            mat=mats["violet"],
            col=col,
            segments=5,
            subsurf=1,
            loc=(0, 0, 0.28),
            outline_mat=mats["outline_ink"],
            outline_thickness=0.009,
            parent=body,
        )
        face = _add_eyes_and_brows(body, col, mats, y_front=-0.195, z_height=0.29, spacing=0.10, radius=0.038, with_brows=False, glasses=True)
    else:
        raise ValueError(f"Unknown seat kind: {kind}")
    return {"root": root, "body": body, "eyes": face["eyes"]}


def build_evidence_tile(
    name: str,
    style: str,
    mats: dict,
    col: bpy.types.Collection,
    loc=(0, 0, BELT_TOP_Z),
    size=(0.56, 0.50, 0.14),
) -> bpy.types.Object:
    """Chunky rounded evidence token with tactile raised geometric glyph (never relies on color alone)."""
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
        bevel_width=min(thick * 0.40, 0.056),
        mat=base_mat,
        col=col,
        segments=5,
        loc=(0, 0, thick * 0.5),
        outline_mat=mats["outline_ink"],
        outline_thickness=0.008,
        parent=root,
    )
    if style == "contradict":
        for rot_z in (0.785, -0.785):
            make_rounded_box(
                f"{name}_X_{rot_z:.1f}",
                size=(0.28, 0.065, 0.044),
                bevel_width=0.015,
                mat=mats["semantic_bad"],
                col=col,
                loc=(0, 0, thick + 0.014),
                rot=(0, 0, rot_z),
                parent=root,
            )
    elif style in {"lavender", "lilac", "porcelain", "decision_v1"}:
        make_rounded_box(
            f"{name}_Bar1",
            size=(0.26, 0.058, 0.036),
            bevel_width=0.012,
            mat=mats["semantic_ok"] if style == "porcelain" else mats["deep_violet"],
            col=col,
            loc=(0, 0.065, thick + 0.012),
            parent=root,
        )
        make_rounded_box(
            f"{name}_Bar2",
            size=(0.17, 0.058, 0.036),
            bevel_width=0.012,
            mat=mats["violet"],
            col=col,
            loc=(-0.045, -0.055, thick + 0.012),
            parent=root,
        )
    elif style == "decision_v2":
        make_rounded_box(
            f"{name}_Badge",
            size=(0.26, 0.16, 0.046),
            bevel_width=0.018,
            mat=mats["lavender_solid"],
            col=col,
            loc=(0, 0, thick + 0.016),
            parent=root,
        )
    return root
