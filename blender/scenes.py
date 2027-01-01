"""RC3 24fps expressive choreography (168f–192f) for ModelVerse Decision Factory clips A–E."""
from __future__ import annotations

import bpy
from config import BELT_TOP_Z, CLIPS, FPS, PALETTE_LIN, ROLLER_RADIUS
from geometry import (
    build_conveyor,
    build_evidence_tile,
    build_orchestrator_mascot,
    build_seat_toy,
    build_studio_stage,
    make_cylinder,
    make_rounded_box,
)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def setup_world_and_render(scene: bpy.types.Scene, width: int, height: int, samples: int) -> None:
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.render.fps_base = 1.0
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = samples
    if hasattr(scene.eevee, "use_shadows"):
        scene.eevee.use_shadows = True

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0

    # World bright neutral fill tuned so seamless cyclorama renders right near #E2E2E2
    world = bpy.data.worlds.new("MV_Studio_World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = PALETTE_LIN["canvas"]
        bg.inputs["Strength"].default_value = 1.12


def _add_area_light(name, loc, target, energy, size, color=(1.0, 1.0, 1.0), col=None):
    from mathutils import Vector

    data = bpy.data.lights.new(name + "_Data", type="AREA")
    data.energy = energy
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(name, data)
    obj.location = loc
    obj.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    col.objects.link(obj)
    return obj


def setup_lighting_and_camera(scene: bpy.types.Scene, col: bpy.types.Collection) -> bpy.types.Object:
    from mathutils import Vector

    # Sculptural studio 3-point rig tuned for matte vinyl highlights & soft grounded contact shadows
    _add_area_light("MV_Light_Key", (-3.8, -3.5, 5.2), (0.0, 0.15, 0.85), energy=580, size=2.6, color=(1.0, 0.99, 0.98), col=col)
    _add_area_light("MV_Light_Fill", (4.6, -2.8, 3.0), (0.0, 0.15, 0.75), energy=185, size=5.2, color=(0.94, 0.92, 1.0), col=col)
    _add_area_light("MV_Light_Rim", (0.4, 4.4, 4.1), (0.0, 0.0, 0.95), energy=310, size=3.4, color=(1.0, 1.0, 1.0), col=col)

    # Prominent, sculptural 3/4 framing (zero clipped front seats / catch trays / feet!)
    cam_data = bpy.data.cameras.new("MV_Camera_Data")
    cam_data.lens = 46.0
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.1
    cam_data.clip_end = 60.0
    cam = bpy.data.objects.new("MV_Camera", cam_data)
    cam.location = (0.48, -7.25, 2.76)
    target = Vector((0.0, 0.10, 0.88))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    col.objects.link(cam)
    scene.camera = cam
    return cam


def _set_interp(obj, interp: str = "BEZIER") -> None:
    if not obj.animation_data or not obj.animation_data.action:
        return
    for fc in obj.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = interp
            if interp == "BEZIER":
                kp.handle_left_type = "AUTO_CLAMPED"
                kp.handle_right_type = "AUTO_CLAMPED"


def key_loc(obj, frame: int, loc) -> None:
    obj.location = loc
    obj.keyframe_insert(data_path="location", frame=frame)


def key_rot(obj, frame: int, rot) -> None:
    obj.rotation_euler = rot
    obj.keyframe_insert(data_path="rotation_euler", frame=frame)


def key_scale(obj, frame: int, scale) -> None:
    obj.scale = scale
    obj.keyframe_insert(data_path="scale", frame=frame)


def animate_blink(eyes: list, frame: int) -> None:
    for eye in eyes:
        key_scale(eye, frame - 2, (1.0, 0.52, 1.12))
        key_scale(eye, frame, (1.0, 0.52, 0.12))
        key_scale(eye, frame + 3, (1.0, 0.52, 1.12))


def animate_brows(brows: list, keys: list[tuple[int, float, float]]) -> None:
    """keys: list of (frame, z_lift, tilt_rad)."""
    if len(brows) != 2:
        return
    base_z = brows[0].location.z
    for f, dz, tilt in keys:
        brows[0].location.z = base_z + dz
        brows[0].rotation_euler = (0.0, tilt, 0.0)
        brows[0].keyframe_insert("location", frame=f)
        brows[0].keyframe_insert("rotation_euler", frame=f)
        brows[1].location.z = base_z + dz
        brows[1].rotation_euler = (0.0, -tilt, 0.0)
        brows[1].keyframe_insert("location", frame=f)
        brows[1].keyframe_insert("rotation_euler", frame=f)
    for b in brows:
        _set_interp(b, "BEZIER")


def animate_belt_and_rollers(conveyor: dict, mats: dict, segments: list[tuple[int, int, float]]) -> None:
    belt_mat = mats["belt"]
    mapping = belt_mat.node_tree.nodes.get("BeltScrollMapping")
    belt_loc = mapping.inputs["Location"] if mapping else None
    cum_dist = 0.0
    for f_start, f_end, delta_x in segments:
        ang0 = cum_dist / ROLLER_RADIUS
        for r in conveyor["rollers"]:
            key_rot(r, f_start, (0.0, ang0, 0.0))
        if belt_loc is not None:
            belt_loc.default_value = (-cum_dist * 0.72, 0.0, 0.0)
            belt_loc.keyframe_insert(data_path="default_value", frame=f_start)
        cum_dist += delta_x
        ang1 = cum_dist / ROLLER_RADIUS
        for r in conveyor["rollers"]:
            key_rot(r, f_end, (0.0, ang1, 0.0))
        if belt_loc is not None:
            belt_loc.default_value = (-cum_dist * 0.72, 0.0, 0.0)
            belt_loc.keyframe_insert(data_path="default_value", frame=f_end)
    for r in conveyor["rollers"]:
        _set_interp(r, "LINEAR")
    if belt_mat.node_tree.animation_data and belt_mat.node_tree.animation_data.action:
        for fc in belt_mat.node_tree.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"


def _hide_gate(conveyor: dict) -> None:
    conveyor["gate_base"].hide_render = True
    conveyor["gate_pivot"].hide_render = True
    for ch in conveyor["gate_pivot"].children:
        ch.hide_render = True


def build_clip(clip_id: str, width: int, height: int, samples: int) -> bpy.types.Scene:
    from materials import build_all_materials

    clear_scene()
    scene = bpy.context.scene
    scene.name = f"MV_RC3_{clip_id}"
    n_frames = CLIPS[clip_id]["frames"]
    scene.frame_start = 1
    scene.frame_end = n_frames
    setup_world_and_render(scene, width, height, samples)

    col = bpy.data.collections.new("MV_Factory")
    scene.collection.children.link(col)
    mats = build_all_materials()
    build_studio_stage(mats, col)
    setup_lighting_and_camera(scene, col)

    conveyor = build_conveyor(mats, col)

    # Low rounded porcelain dais so mascot stands tall and proud behind the lilac conveyor
    plinth = make_rounded_box(
        "MV_Mascot_Plinth",
        size=(1.12, 0.80, 0.56),
        bevel_width=0.11,
        mat=mats["porcelain_trim"],
        col=col,
        segments=5,
        loc=(0.0, 1.06, 0.28),
        outline_mat=mats["outline_ink"],
        outline_thickness=0.008,
    )
    mascot = build_orchestrator_mascot(mats, col, loc=(0.0, 1.06, 0.56))
    body, adorn, arms, brows = mascot["body"], mascot["adorn"], mascot["arms"], mascot["brows"]

    if clip_id == "intake":
        # V06: Supported dock entry -> notice & anticipation -> halt -> inspect nod & blink -> supported exit dock
        _hide_gate(conveyor)
        tile = build_evidence_tile("MV_Tile_Question", "lavender", mats, col, loc=(-1.98, 0.0, BELT_TOP_Z))
        animate_belt_and_rollers(conveyor, mats, [(1, 14, 0.0), (14, 62, 1.98), (62, 118, 0.0), (118, 162, 1.98), (162, 168, 0.0)])

        key_loc(tile, 1, (-1.98, 0.0, BELT_TOP_Z))
        key_loc(tile, 14, (-1.98, 0.0, BELT_TOP_Z))
        key_loc(tile, 62, (0.0, 0.0, BELT_TOP_Z))
        key_loc(tile, 118, (0.0, 0.0, BELT_TOP_Z))
        key_loc(tile, 162, (1.98, 0.0, BELT_TOP_Z))
        key_loc(tile, 168, (1.98, 0.0, BELT_TOP_Z))
        _set_interp(tile, "BEZIER")

        # Expressive tracking, anticipation lean, curious nod, joyful wave off
        key_rot(body, 1, (0.0, 0.0, -0.34))
        key_rot(body, 14, (0.04, 0.04, -0.38))
        key_rot(body, 40, (0.02, 0.0, -0.18))
        key_rot(body, 62, (0.08, 0.0, 0.0))
        key_rot(body, 82, (0.14, 0.07, 0.03))
        key_rot(body, 96, (0.04, -0.04, 0.0))
        key_rot(body, 112, (0.12, 0.0, 0.0))
        key_rot(body, 138, (0.04, 0.0, 0.28))
        key_rot(body, 168, (0.0, 0.0, -0.34))

        key_scale(body, 1, (1.0, 1.0, 1.0))
        key_scale(body, 58, (1.05, 1.05, 0.92))
        key_scale(body, 67, (0.96, 0.96, 1.07))
        key_scale(body, 78, (1.0, 1.0, 1.0))
        key_scale(body, 168, (1.0, 1.0, 1.0))
        _set_interp(body, "BEZIER")

        animate_blink(mascot["eyes"], 88)
        animate_brows(brows, [(1, 0.0, 0.0), (18, 0.04, -0.16), (62, 0.02, 0.08), (94, 0.035, -0.12), (168, 0.0, 0.0)])

        # Playful arm waves
        key_rot(arms[0], 1, (0.0, 0.0, 0.0))
        key_rot(arms[0], 24, (-0.55, 0.0, 0.0))
        key_rot(arms[0], 78, (-0.25, 0.0, 0.0))
        key_rot(arms[0], 168, (0.0, 0.0, 0.0))
        key_rot(arms[1], 1, (0.0, 0.0, 0.0))
        key_rot(arms[1], 92, (-0.65, 0.0, 0.0))
        key_rot(arms[1], 132, (-0.42, 0.0, 0.0))
        key_rot(arms[1], 168, (0.0, 0.0, 0.0))
        for a in arms:
            _set_interp(a, "BEZIER")

        key_rot(adorn, 1, (0.12, 0.22, -0.16))
        key_rot(adorn, 66, (0.28, 0.06, -0.04))
        key_rot(adorn, 80, (0.08, 0.26, -0.22))
        key_rot(adorn, 168, (0.12, 0.22, -0.16))
        _set_interp(adorn, "BEZIER")

    elif clip_id == "independent":
        _hide_gate(conveyor)
        seat_a = build_seat_toy("cube", "MV_Seat_Cube", mats, col, loc=(-1.02, -1.04, 0.0))
        seat_b = build_seat_toy("plus", "MV_Seat_Plus", mats, col, loc=(1.02, -1.04, 0.0))
        tile_a = build_evidence_tile("MV_Tile_A", "lilac", mats, col, loc=(-1.02, -0.58, 0.50), size=(0.46, 0.42, 0.12))
        tile_b = build_evidence_tile("MV_Tile_B", "porcelain", mats, col, loc=(1.02, -0.58, 0.50), size=(0.46, 0.42, 0.12))

        animate_belt_and_rollers(conveyor, mats, [(1, 74, 0.0), (74, 132, 1.32), (132, 168, 0.0)])

        key_loc(tile_a, 1, (-1.02, -0.62, 0.58))
        key_loc(tile_a, 34, (-0.64, 0.0, BELT_TOP_Z + 0.12))
        key_loc(tile_a, 50, (-0.64, 0.0, BELT_TOP_Z))
        key_loc(tile_a, 74, (-0.64, 0.0, BELT_TOP_Z))
        key_loc(tile_a, 132, (0.58, 0.0, BELT_TOP_Z))
        key_loc(tile_a, 168, (0.58, 0.0, BELT_TOP_Z))
        _set_interp(tile_a, "BEZIER")

        key_loc(tile_b, 1, (1.02, -0.62, 0.58))
        key_loc(tile_b, 42, (0.64, 0.0, BELT_TOP_Z + 0.12))
        key_loc(tile_b, 58, (0.64, 0.0, BELT_TOP_Z))
        key_loc(tile_b, 74, (0.64, 0.0, BELT_TOP_Z))
        key_loc(tile_b, 132, (-0.58, 0.0, BELT_TOP_Z))
        key_loc(tile_b, 168, (-0.58, 0.0, BELT_TOP_Z))
        _set_interp(tile_b, "BEZIER")

        for seat, delay in ((seat_a, 0), (seat_b, 10)):
            key_scale(seat["body"], 1, (1.0, 1.0, 1.0))
            key_scale(seat["body"], 28 + delay, (0.94, 0.94, 1.08))
            key_scale(seat["body"], 48 + delay, (1.05, 1.05, 0.93))
            key_scale(seat["body"], 64 + delay, (1.0, 1.0, 1.0))
            key_scale(seat["body"], 168, (1.0, 1.0, 1.0))
            _set_interp(seat["body"], "BEZIER")
            animate_blink(seat["eyes"], 108 + delay)
        animate_blink(mascot["eyes"], 78)
        animate_brows(brows, [(1, 0.0, 0.0), (52, 0.03, -0.10), (132, 0.02, 0.08), (168, 0.0, 0.0)])

    elif clip_id == "challenge":
        t1 = build_evidence_tile("MV_Dup_1", "lilac", mats, col, loc=(-1.12, -0.20, BELT_TOP_Z), size=(0.44, 0.36, 0.12))
        t2 = build_evidence_tile("MV_Dup_2", "lilac", mats, col, loc=(-1.12, 0.22, BELT_TOP_Z), size=(0.44, 0.36, 0.12))
        origin_bar = make_rounded_box(
            "MV_Origin_Bar",
            size=(0.12, 0.46, 0.055),
            bevel_width=0.018,
            mat=mats["deep_violet"],
            col=col,
            loc=(-1.12, 0.01, BELT_TOP_Z + 0.065),
        )
        t_contra = build_evidence_tile("MV_Contra_Tile", "contradict", mats, col, loc=(-2.00, 0.0, BELT_TOP_Z), size=(0.48, 0.42, 0.13))
        make_rounded_box(
            "MV_Catch_Tray",
            size=(0.74, 0.64, 0.12),
            bevel_width=0.035,
            mat=mats["porcelain"],
            col=col,
            loc=(0.74, -1.06, 0.06),
            outline_mat=mats["outline_ink"],
            outline_thickness=0.008,
        )
        animate_belt_and_rollers(conveyor, mats, [(1, 62, 0.90), (62, 108, 0.65), (108, 168, 0.0)])

        for obj, yoff, zoff in ((t1, -0.20, 0.0), (t2, 0.22, 0.0), (origin_bar, 0.01, 0.065)):
            key_loc(obj, 1, (-1.08, yoff, BELT_TOP_Z + zoff))
            key_loc(obj, 62, (-0.30, yoff, BELT_TOP_Z + zoff))
            key_loc(obj, 168, (-0.30, yoff, BELT_TOP_Z + zoff))
            _set_interp(obj, "BEZIER")

        key_loc(t_contra, 1, (-2.00, 0.0, BELT_TOP_Z))
        key_loc(t_contra, 62, (-1.02, 0.0, BELT_TOP_Z))
        key_loc(t_contra, 102, (0.48, 0.0, BELT_TOP_Z))
        key_loc(t_contra, 118, (0.64, -0.56, BELT_TOP_Z + 0.24))
        key_loc(t_contra, 134, (0.74, -1.06, 0.12))
        key_loc(t_contra, 168, (0.74, -1.06, 0.12))
        _set_interp(t_contra, "BEZIER")

        gate = conveyor["gate_pivot"]
        key_rot(gate, 1, (0.0, 0.0, 0.62))
        key_rot(gate, 94, (0.0, 0.0, 0.62))
        key_rot(gate, 114, (0.0, 0.0, -0.35))
        key_rot(gate, 140, (0.0, 0.0, 0.0))
        key_rot(gate, 168, (0.0, 0.0, 0.62))
        _set_interp(gate, "BEZIER")

        key_rot(body, 1, (0.0, 0.0, -0.24))
        key_rot(body, 66, (0.04, 0.14, 0.0))
        key_rot(body, 120, (0.08, -0.10, 0.18))
        key_rot(body, 168, (0.0, 0.0, -0.24))
        _set_interp(body, "BEZIER")
        animate_brows(brows, [(1, 0.0, 0.0), (66, 0.02, 0.20), (118, 0.04, -0.18), (168, 0.0, 0.0)])
        animate_blink(mascot["eyes"], 148)

    elif clip_id == "assemble":
        _hide_gate(conveyor)
        base_plate = build_evidence_tile("MV_Asm_Base", "porcelain", mats, col, loc=(0.0, 0.0, BELT_TOP_Z), size=(0.82, 0.58, 0.12))
        part_a = build_evidence_tile("MV_Asm_PartA", "lilac", mats, col, loc=(-0.92, 0.0, BELT_TOP_Z + 0.16), size=(0.36, 0.46, 0.15))
        part_b = build_evidence_tile("MV_Asm_PartB", "violet", mats, col, loc=(0.92, 0.0, BELT_TOP_Z + 0.16), size=(0.36, 0.46, 0.15))
        bad_blk = build_evidence_tile("MV_Asm_Incompatible", "contradict", mats, col, loc=(0.0, -1.16, 0.0), size=(0.42, 0.38, 0.14))

        animate_belt_and_rollers(conveyor, mats, [(1, 108, 0.0), (108, 164, 1.98), (164, 168, 0.0)])

        key_loc(base_plate, 1, (0.0, 0.0, BELT_TOP_Z))
        key_loc(base_plate, 108, (0.0, 0.0, BELT_TOP_Z))
        key_loc(base_plate, 164, (1.98, 0.0, BELT_TOP_Z))
        key_loc(base_plate, 168, (1.98, 0.0, BELT_TOP_Z))
        _set_interp(base_plate, "BEZIER")

        key_loc(part_a, 1, (-1.02, 0.0, BELT_TOP_Z + 0.28))
        key_loc(part_a, 46, (-0.20, 0.0, BELT_TOP_Z + 0.28))
        key_loc(part_a, 64, (-0.20, 0.0, BELT_TOP_Z + 0.12))
        key_loc(part_a, 108, (-0.20, 0.0, BELT_TOP_Z + 0.12))
        key_loc(part_a, 164, (1.78, 0.0, BELT_TOP_Z + 0.12))
        key_loc(part_a, 168, (1.78, 0.0, BELT_TOP_Z + 0.12))
        _set_interp(part_a, "BEZIER")

        key_loc(part_b, 1, (1.02, 0.0, BELT_TOP_Z + 0.28))
        key_loc(part_b, 52, (0.20, 0.0, BELT_TOP_Z + 0.28))
        key_loc(part_b, 70, (0.20, 0.0, BELT_TOP_Z + 0.12))
        key_loc(part_b, 108, (0.20, 0.0, BELT_TOP_Z + 0.12))
        key_loc(part_b, 164, (2.18, 0.0, BELT_TOP_Z + 0.12))
        key_loc(part_b, 168, (2.18, 0.0, BELT_TOP_Z + 0.12))
        _set_interp(part_b, "BEZIER")

        key_loc(bad_blk, 1, (0.0, -1.24, 0.0))
        key_loc(bad_blk, 80, (0.0, -0.96, 0.0))
        key_loc(bad_blk, 104, (0.0, -1.16, 0.0))
        key_loc(bad_blk, 168, (0.0, -1.24, 0.0))
        _set_interp(bad_blk, "BEZIER")

        key_rot(body, 1, (0.0, 0.0, 0.0))
        key_rot(body, 74, (0.10, 0.0, 0.0))
        key_rot(body, 142, (0.0, 0.0, 0.28))
        key_rot(body, 168, (0.0, 0.0, 0.0))
        _set_interp(body, "BEZIER")
        animate_brows(brows, [(1, 0.0, 0.0), (76, 0.03, -0.10), (168, 0.0, 0.0)])
        animate_blink(mascot["eyes"], 94)

    elif clip_id == "reopen":
        # Signature living-decision shot: real violet lift pillar elevates v2 while v1 stays intact!
        _hide_gate(conveyor)
        mascot["root"].location = (-0.72, 1.06, 0.56)
        plinth.location = (-0.72, 1.06, 0.28)

        v1_plate = build_evidence_tile(
            "MV_Decision_V1", "decision_v1", mats, col, loc=(0.60, 0.0, BELT_TOP_Z), size=(0.82, 0.58, 0.15)
        )
        new_ev = build_evidence_tile(
            "MV_New_Evidence", "contradict", mats, col, loc=(-1.98, 0.0, BELT_TOP_Z), size=(0.48, 0.42, 0.13)
        )
        v2_plate = build_evidence_tile(
            "MV_Decision_V2", "decision_v2", mats, col, loc=(0.60, 0.0, BELT_TOP_Z + 0.19), size=(0.82, 0.58, 0.15)
        )
        # Physical mechanical violet lift column (ZERO floating magic!)
        lift_col = make_cylinder(
            "MV_Lift_Pillar",
            radius=0.075,
            depth=0.40,
            mat=mats["deep_violet"],
            col=col,
            loc=(0.60, 0.0, BELT_TOP_Z + 0.08),
            bevel_width=0.016,
        )

        animate_belt_and_rollers(conveyor, mats, [(1, 14, 0.0), (14, 72, 1.50), (72, 192, 0.0)])

        key_loc(v1_plate, 1, (0.60, 0.0, BELT_TOP_Z))
        key_loc(v1_plate, 192, (0.60, 0.0, BELT_TOP_Z))

        key_loc(new_ev, 1, (-1.98, 0.0, BELT_TOP_Z))
        key_loc(new_ev, 14, (-1.98, 0.0, BELT_TOP_Z))
        key_loc(new_ev, 72, (-0.48, 0.0, BELT_TOP_Z))
        key_loc(new_ev, 192, (-0.48, 0.0, BELT_TOP_Z))
        _set_interp(new_ev, "BEZIER")

        key_scale(lift_col, 1, (1.0, 1.0, 0.01))
        key_scale(lift_col, 88, (1.0, 1.0, 0.01))
        key_scale(lift_col, 128, (1.0, 1.0, 1.0))
        key_scale(lift_col, 192, (1.0, 1.0, 1.0))
        key_loc(lift_col, 1, (0.60, 0.0, BELT_TOP_Z + 0.14))
        key_loc(lift_col, 88, (0.60, 0.0, BELT_TOP_Z + 0.14))
        key_loc(lift_col, 128, (0.60, 0.0, BELT_TOP_Z + 0.30))
        key_loc(lift_col, 192, (0.60, 0.0, BELT_TOP_Z + 0.30))
        _set_interp(lift_col, "BEZIER")

        key_scale(v2_plate, 1, (0.01, 0.01, 0.01))
        key_scale(v2_plate, 86, (0.01, 0.01, 0.01))
        key_scale(v2_plate, 118, (1.05, 1.05, 1.05))
        key_scale(v2_plate, 134, (1.0, 1.0, 1.0))
        key_scale(v2_plate, 192, (1.0, 1.0, 1.0))
        key_loc(v2_plate, 1, (0.60, 0.0, BELT_TOP_Z + 0.08))
        key_loc(v2_plate, 86, (0.60, 0.0, BELT_TOP_Z + 0.12))
        key_loc(v2_plate, 128, (0.60, 0.0, BELT_TOP_Z + 0.44))
        key_loc(v2_plate, 192, (0.60, 0.0, BELT_TOP_Z + 0.44))
        _set_interp(v2_plate, "BEZIER")

        # Expressive surprise hop & double-take
        key_rot(body, 1, (0.0, 0.0, 0.12))
        key_rot(body, 52, (0.06, 0.0, -0.26))
        key_rot(body, 96, (0.0, 0.0, 0.12))
        key_rot(body, 192, (0.0, 0.0, 0.12))
        key_scale(body, 1, (1.0, 1.0, 1.0))
        key_scale(body, 82, (1.06, 1.06, 0.90))
        key_scale(body, 96, (0.94, 0.94, 1.10))
        key_scale(body, 112, (1.0, 1.0, 1.0))
        key_scale(body, 192, (1.0, 1.0, 1.0))
        _set_interp(body, "BEZIER")
        animate_brows(brows, [(1, 0.0, 0.0), (74, 0.045, -0.22), (108, 0.03, 0.08), (192, 0.015, 0.0)])
        animate_blink(mascot["eyes"], 156)

    return scene
