"""24fps studio lighting, camera rig, and shot builders for ModelVerse RC2 clips A–E."""
from __future__ import annotations

import math
import bpy
from config import BELT_TOP_Z, CLIPS, CONVEYOR_LEN, FPS, PALETTE_LIN, ROLLER_RADIUS
from geometry import (
    build_conveyor,
    build_evidence_tile,
    build_orchestrator_mascot,
    build_seat_toy,
    build_studio_stage,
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

    # AgX color management for crisp porcelain/lilac fidelity without neon blowout
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0

    world = bpy.data.worlds.new("MV_Studio_World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = PALETTE_LIN["canvas"]
        bg.inputs["Strength"].default_value = 0.85


def _add_area_light(
    name: str,
    loc: tuple[float, float, float],
    target: tuple[float, float, float],
    energy: float,
    size: float,
    color=(1.0, 1.0, 1.0),
    col=None,
):
    data = bpy.data.lights.new(name + "_Data", type="AREA")
    data.energy = energy
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(name, data)
    obj.location = loc
    direction = (
        target[0] - loc[0],
        target[1] - loc[1],
        target[2] - loc[2],
    )
    from mathutils import Vector

    rot_quat = Vector(direction).to_track_quat("-Z", "Y")
    obj.rotation_euler = rot_quat.to_euler()
    col.objects.link(obj)
    return obj


def setup_lighting_and_camera(scene: bpy.types.Scene, col: bpy.types.Collection) -> bpy.types.Object:
    # Soft studio 3-point rig (tighter key for grounded contact shadows, cool-lavender fill, crisp rim)
    _add_area_light("MV_Light_Key", (-3.8, -3.4, 5.4), (0.0, 0.15, 0.65), energy=560, size=2.3, color=(1.0, 0.99, 0.98), col=col)
    _add_area_light("MV_Light_Fill", (4.8, -2.5, 3.2), (0.0, 0.15, 0.6), energy=145, size=5.2, color=(0.93, 0.91, 1.0), col=col)
    _add_area_light("MV_Light_Rim", (0.4, 4.4, 3.9), (0.0, 0.0, 0.8), energy=280, size=3.4, color=(1.0, 1.0, 1.0), col=col)

    # Clean pulled-back 3/4 studio framing: full conveyor + hubs + grounded feet + front toys fit with breathing room
    from mathutils import Vector

    cam_data = bpy.data.cameras.new("MV_Camera_Data")
    cam_data.lens = 48.0
    cam_data.sensor_width = 36.0
    cam_data.clip_start = 0.1
    cam_data.clip_end = 50.0
    cam = bpy.data.objects.new("MV_Camera", cam_data)
    cam.location = (0.42, -6.95, 2.75)
    target = Vector((0.0, 0.05, 0.72))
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


def key_loc(obj, frame: int, loc: tuple[float, float, float]) -> None:
    obj.location = loc
    obj.keyframe_insert(data_path="location", frame=frame)


def key_rot(obj, frame: int, rot: tuple[float, float, float]) -> None:
    obj.rotation_euler = rot
    obj.keyframe_insert(data_path="rotation_euler", frame=frame)


def key_scale(obj, frame: int, scale: tuple[float, float, float]) -> None:
    obj.scale = scale
    obj.keyframe_insert(data_path="scale", frame=frame)


def animate_blink(eyes: list, frame: int) -> None:
    for eye in eyes:
        key_scale(eye, frame - 2, (1.0, 0.55, 1.15))
        key_scale(eye, frame, (1.0, 0.55, 0.12))
        key_scale(eye, frame + 3, (1.0, 0.55, 1.15))


def animate_belt_and_rollers(conveyor: dict, mats: dict, segments: list[tuple[int, int, float]]) -> None:
    """Scroll procedural belt wave X offset AND rotate both rollers proportionally (no slip!)."""
    belt_mat = mats["belt"]
    mapping = belt_mat.node_tree.nodes.get("BeltScrollMapping")
    belt_loc = mapping.inputs["Location"] if mapping else None
    cum_dist = 0.0
    for f_start, f_end, delta_x in segments:
        ang0 = cum_dist / ROLLER_RADIUS
        for r in conveyor["rollers"]:
            key_rot(r, f_start, (0.0, ang0, 0.0))
        if belt_loc is not None:
            belt_loc.default_value = (-cum_dist * 0.85, 0.0, 0.0)
            belt_loc.keyframe_insert(data_path="default_value", frame=f_start)
        cum_dist += delta_x
        ang1 = cum_dist / ROLLER_RADIUS
        for r in conveyor["rollers"]:
            key_rot(r, f_end, (0.0, ang1, 0.0))
        if belt_loc is not None:
            belt_loc.default_value = (-cum_dist * 0.85, 0.0, 0.0)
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
    scene.name = f"MV_{clip_id}"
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
    # Sleek rounded porcelain step-stool so mascot's full smiling face shines clearly over the conveyor
    make_rounded_box(
        "MV_Mascot_Plinth",
        size=(0.82, 0.64, 0.38),
        bevel_width=0.09,
        mat=mats["porcelain_warm"],
        col=col,
        segments=5,
        loc=(0.0, 1.00, 0.19),
        outline_mat=mats["outline_ink"],
        outline_thickness=0.008,
    )
    mascot = build_orchestrator_mascot(mats, col, loc=(0.0, 1.00, 0.38))
    body = mascot["body"]
    adorn = mascot["adorn"]

    if clip_id == "intake":
        _hide_gate(conveyor)
        tile = build_evidence_tile("MV_Tile_Question", "lavender", mats, col, loc=(-2.25, 0.0, BELT_TOP_Z))
        # Belt advances tile in, pauses calmly for inspection, then rolls cleanly off right
        animate_belt_and_rollers(conveyor, mats, [(1, 44, 2.25), (44, 86, 0.0), (86, 120, 2.35)])
        key_loc(tile, 1, (-2.25, 0.0, BELT_TOP_Z))
        key_loc(tile, 44, (0.0, 0.0, BELT_TOP_Z))
        key_loc(tile, 86, (0.0, 0.0, BELT_TOP_Z))
        key_loc(tile, 120, (2.35, 0.0, BELT_TOP_Z))
        _set_interp(tile, "LINEAR")

        # Mascot subtle anticipation, curiosity lean, happy settle hop, blink, farewell
        key_rot(body, 1, (0.0, 0.0, -0.28))
        key_rot(body, 22, (0.0, 0.0, -0.18))
        key_rot(body, 44, (0.07, 0.0, 0.0))
        key_rot(body, 66, (0.02, 0.03, 0.04))
        key_rot(body, 86, (0.0, 0.0, 0.0))
        key_rot(body, 108, (0.03, 0.0, 0.24))
        key_rot(body, 120, (0.0, 0.0, -0.28))

        # Tiny volume-preserving squash/stretch reaction when tile halts (max 8%)
        key_scale(body, 1, (1.0, 1.0, 1.0))
        key_scale(body, 41, (1.04, 1.04, 0.93))
        key_scale(body, 48, (0.97, 0.97, 1.07))
        key_scale(body, 56, (1.0, 1.0, 1.0))
        key_scale(body, 120, (1.0, 1.0, 1.0))
        animate_blink(mascot["eyes"], 68)
        _set_interp(body, "BEZIER")

        # Playful follow-through bob on lilac adornment cube
        key_rot(adorn, 1, (0.14, 0.20, -0.18))
        key_rot(adorn, 46, (0.28, 0.08, -0.05))
        key_rot(adorn, 56, (0.10, 0.24, -0.22))
        key_rot(adorn, 120, (0.14, 0.20, -0.18))
        _set_interp(adorn, "BEZIER")

    elif clip_id == "independent":
        _hide_gate(conveyor)
        # Bring TWO distinct seats cleanly in front of the belt with full silhouette visible!
        seat_a = build_seat_toy("cube", "MV_Seat_Cube", mats, col, loc=(-1.12, -1.02, 0.0))
        seat_b = build_seat_toy("plus", "MV_Seat_Plus", mats, col, loc=(1.12, -1.02, 0.0))
        tile_a = build_evidence_tile("MV_Tile_A", "lilac", mats, col, loc=(-1.12, -0.35, 0.45), size=(0.42, 0.38, 0.11))
        tile_b = build_evidence_tile("MV_Tile_B", "porcelain", mats, col, loc=(1.12, -0.35, 0.45), size=(0.42, 0.38, 0.11))

        animate_belt_and_rollers(conveyor, mats, [(1, 56, 0.0), (56, 98, 1.15), (98, 120, 0.0)])

        # Each seat places its own block independently onto the conveyor, then swaps via belt!
        key_loc(tile_a, 1, (-1.12, -0.50, 0.62))
        key_loc(tile_a, 24, (-0.72, 0.0, BELT_TOP_Z + 0.08))
        key_loc(tile_a, 34, (-0.72, 0.0, BELT_TOP_Z))
        key_loc(tile_a, 56, (-0.72, 0.0, BELT_TOP_Z))
        key_loc(tile_a, 98, (0.42, 0.0, BELT_TOP_Z))
        key_loc(tile_a, 120, (0.42, 0.0, BELT_TOP_Z))
        _set_interp(tile_a, "BEZIER")

        key_loc(tile_b, 1, (1.12, -0.50, 0.62))
        key_loc(tile_b, 30, (0.72, 0.0, BELT_TOP_Z + 0.08))
        key_loc(tile_b, 42, (0.72, 0.0, BELT_TOP_Z))
        key_loc(tile_b, 56, (0.72, 0.0, BELT_TOP_Z))
        key_loc(tile_b, 98, (-0.42, 0.0, BELT_TOP_Z))
        key_loc(tile_b, 120, (-0.42, 0.0, BELT_TOP_Z))
        _set_interp(tile_b, "BEZIER")

        # Gentle squash-lean as each seat deposits its independent claim
        key_scale(seat_a["body"], 1, (1.0, 1.0, 1.0))
        key_scale(seat_a["body"], 22, (0.95, 0.95, 1.07))
        key_scale(seat_a["body"], 36, (1.05, 1.05, 0.94))
        key_scale(seat_a["body"], 50, (1.0, 1.0, 1.0))
        key_scale(seat_a["body"], 120, (1.0, 1.0, 1.0))
        animate_blink(seat_a["eyes"], 72)

        key_scale(seat_b["body"], 1, (1.0, 1.0, 1.0))
        key_scale(seat_b["body"], 28, (0.95, 0.95, 1.07))
        key_scale(seat_b["body"], 44, (1.05, 1.05, 0.94))
        key_scale(seat_b["body"], 58, (1.0, 1.0, 1.0))
        key_scale(seat_b["body"], 120, (1.0, 1.0, 1.0))
        animate_blink(seat_b["eyes"], 88)
        animate_blink(mascot["eyes"], 52)
        _set_interp(seat_a["body"], "BEZIER")
        _set_interp(seat_b["body"], "BEZIER")

    elif clip_id == "challenge":
        # Two tiles sharing ONE origin bar enter; then contradicting tile arrives & hinged gate nudges it off!
        t1 = build_evidence_tile("MV_Dup_1", "lilac", mats, col, loc=(-1.35, -0.18, BELT_TOP_Z), size=(0.40, 0.34, 0.11))
        t2 = build_evidence_tile("MV_Dup_2", "lilac", mats, col, loc=(-1.35, 0.22, BELT_TOP_Z), size=(0.40, 0.34, 0.11))
        # Physical origin connector bridge linking the two duplicate reports
        origin_bar = make_rounded_box(
            "MV_Origin_Bar",
            size=(0.10, 0.44, 0.05),
            bevel_width=0.015,
            mat=mats["deep_violet"],
            col=col,
            loc=(-1.35, 0.02, BELT_TOP_Z + 0.06),
        )
        t_contra = build_evidence_tile("MV_Contra_Tile", "contradict", mats, col, loc=(-2.35, 0.0, BELT_TOP_Z), size=(0.44, 0.40, 0.12))
        animate_belt_and_rollers(conveyor, mats, [(1, 46, 1.05), (46, 78, 0.65), (78, 120, 0.0)])

        for obj, yoff, zoff in ((t1, -0.18, 0.0), (t2, 0.22, 0.0), (origin_bar, 0.02, 0.06)):
            key_loc(obj, 1, (-1.15, yoff, BELT_TOP_Z + zoff))
            key_loc(obj, 46, (-0.28, yoff, BELT_TOP_Z + zoff))
            key_loc(obj, 120, (-0.28, yoff, BELT_TOP_Z + zoff))
            _set_interp(obj, "BEZIER")

        # Porcelain catch tray cleanly in front of conveyor — zero clipping!
        make_rounded_box(
            "MV_Catch_Tray",
            size=(0.68, 0.62, 0.10),
            bevel_width=0.03,
            mat=mats["porcelain_warm"],
            col=col,
            loc=(0.76, -1.08, 0.05),
            outline_mat=mats["outline_ink"],
            outline_thickness=0.008,
        )
        # Contradicting tile glides right to gate, then gently exits onto the catch tray (zero rail clipping!)
        key_loc(t_contra, 1, (-2.30, 0.0, BELT_TOP_Z))
        key_loc(t_contra, 46, (-1.15, 0.0, BELT_TOP_Z))
        key_loc(t_contra, 74, (0.46, 0.0, BELT_TOP_Z))
        key_loc(t_contra, 84, (0.64, -0.52, BELT_TOP_Z + 0.24))
        key_loc(t_contra, 96, (0.76, -1.08, 0.10))
        key_loc(t_contra, 120, (0.76, -1.08, 0.10))
        _set_interp(t_contra, "BEZIER")

        # Real hinged gate rotates cleanly around its rear axle pivot
        gate = conveyor["gate_pivot"]
        key_rot(gate, 1, (0.0, 0.0, 0.62))
        key_rot(gate, 66, (0.0, 0.0, 0.62))
        key_rot(gate, 82, (0.0, 0.0, -0.35))
        key_rot(gate, 102, (0.0, 0.0, 0.0))
        key_rot(gate, 120, (0.0, 0.0, 0.62))
        _set_interp(gate, "BEZIER")

        # Mascot gives puzzled tilt & blink
        key_rot(body, 1, (0.0, 0.0, -0.22))
        key_rot(body, 52, (0.04, 0.14, 0.0))
        key_rot(body, 90, (0.06, -0.10, 0.14))
        key_rot(body, 120, (0.0, 0.0, -0.22))
        animate_blink(mascot["eyes"], 60)
        _set_interp(body, "BEZIER")

    elif clip_id == "assemble":
        _hide_gate(conveyor)
        # Supported pieces interlock cleanly; incompatible block stops politely outside slot
        base_plate = build_evidence_tile("MV_Asm_Base", "porcelain", mats, col, loc=(0.0, 0.0, BELT_TOP_Z), size=(0.76, 0.56, 0.11))
        part_a = build_evidence_tile("MV_Asm_PartA", "lilac", mats, col, loc=(-0.95, 0.0, BELT_TOP_Z + 0.12), size=(0.34, 0.44, 0.14))
        part_b = build_evidence_tile("MV_Asm_PartB", "violet", mats, col, loc=(0.95, 0.0, BELT_TOP_Z + 0.12), size=(0.34, 0.44, 0.14))
        bad_blk = build_evidence_tile("MV_Asm_Incompatible", "contradict", mats, col, loc=(0.0, -1.16, 0.0), size=(0.38, 0.36, 0.14))

        animate_belt_and_rollers(conveyor, mats, [(1, 78, 0.0), (78, 120, 1.45)])

        key_loc(base_plate, 1, (0.0, 0.0, BELT_TOP_Z))
        key_loc(base_plate, 78, (0.0, 0.0, BELT_TOP_Z))
        key_loc(base_plate, 120, (1.45, 0.0, BELT_TOP_Z))
        _set_interp(base_plate, "BEZIER")

        key_loc(part_a, 1, (-1.02, 0.0, BELT_TOP_Z + 0.24))
        key_loc(part_a, 34, (-0.19, 0.0, BELT_TOP_Z + 0.24))
        key_loc(part_a, 46, (-0.19, 0.0, BELT_TOP_Z + 0.11))
        key_loc(part_a, 78, (-0.19, 0.0, BELT_TOP_Z + 0.11))
        key_loc(part_a, 120, (1.26, 0.0, BELT_TOP_Z + 0.11))
        _set_interp(part_a, "BEZIER")

        key_loc(part_b, 1, (1.02, 0.0, BELT_TOP_Z + 0.24))
        key_loc(part_b, 38, (0.19, 0.0, BELT_TOP_Z + 0.24))
        key_loc(part_b, 50, (0.19, 0.0, BELT_TOP_Z + 0.11))
        key_loc(part_b, 78, (0.19, 0.0, BELT_TOP_Z + 0.11))
        key_loc(part_b, 120, (1.64, 0.0, BELT_TOP_Z + 0.11))
        _set_interp(part_b, "BEZIER")

        # Incompatible block peeks forward on floor outside conveyor, pauses politely (NEVER forced in!)
        key_loc(bad_blk, 1, (0.0, -1.22, 0.0))
        key_loc(bad_blk, 58, (0.0, -0.96, 0.0))
        key_loc(bad_blk, 76, (0.0, -1.16, 0.0))
        key_loc(bad_blk, 120, (0.0, -1.22, 0.0))
        _set_interp(bad_blk, "BEZIER")

        key_rot(body, 1, (0.0, 0.0, 0.0))
        key_rot(body, 52, (0.08, 0.0, 0.0))
        key_rot(body, 100, (0.0, 0.0, 0.22))
        key_rot(body, 120, (0.0, 0.0, 0.0))
        animate_blink(mascot["eyes"], 62)
        _set_interp(body, "BEZIER")

    elif clip_id == "reopen":
        _hide_gate(conveyor)
        # Signature living-decision shot: shift mascot slightly left-rear so its smiling face watches v1/v2!
        mascot["root"].location = (-0.68, 1.00, 0.38)
        plinth = bpy.data.objects.get("MV_Mascot_Plinth")
        if plinth:
            plinth.location = (-0.68, 1.00, 0.19)
        v1_plate = build_evidence_tile(
            "MV_Decision_V1", "decision_v1", mats, col, loc=(0.56, 0.0, BELT_TOP_Z), size=(0.76, 0.56, 0.14)
        )
        new_ev = build_evidence_tile(
            "MV_New_Evidence", "contradict", mats, col, loc=(-2.25, 0.0, BELT_TOP_Z), size=(0.44, 0.40, 0.12)
        )
        v2_plate = build_evidence_tile(
            "MV_Decision_V2", "decision_v2", mats, col, loc=(0.56, 0.0, BELT_TOP_Z + 0.18), size=(0.76, 0.56, 0.14)
        )
        animate_belt_and_rollers(conveyor, mats, [(1, 56, 1.55), (56, 144, 0.0)])

        # v1 remains completely unmoved & preserved on the stage
        key_loc(v1_plate, 1, (0.56, 0.0, BELT_TOP_Z))
        key_loc(v1_plate, 144, (0.56, 0.0, BELT_TOP_Z))

        # New contradicting primary evidence rolls up cleanly left of v1
        key_loc(new_ev, 1, (-2.25, 0.0, BELT_TOP_Z))
        key_loc(new_ev, 56, (-0.52, 0.0, BELT_TOP_Z))
        key_loc(new_ev, 144, (-0.52, 0.0, BELT_TOP_Z))
        _set_interp(new_ev, "BEZIER")

        # v2 revision layer elevates cleanly into open living state above preserved v1 (never deletes v1!)
        key_scale(v2_plate, 1, (0.01, 0.01, 0.01))
        key_scale(v2_plate, 64, (0.01, 0.01, 0.01))
        key_scale(v2_plate, 88, (1.05, 1.05, 1.05))
        key_scale(v2_plate, 100, (1.0, 1.0, 1.0))
        key_scale(v2_plate, 144, (1.0, 1.0, 1.0))
        key_loc(v2_plate, 1, (0.56, 0.0, BELT_TOP_Z + 0.06))
        key_loc(v2_plate, 64, (0.56, 0.0, BELT_TOP_Z + 0.08))
        key_loc(v2_plate, 94, (0.56, 0.0, BELT_TOP_Z + 0.34))
        key_loc(v2_plate, 144, (0.56, 0.0, BELT_TOP_Z + 0.34))
        _set_interp(v2_plate, "BEZIER")

        # Mascot attentive turn toward new evidence, surprised hop when v2 opens, calm blink hold
        key_rot(body, 1, (0.0, 0.0, 0.10))
        key_rot(body, 40, (0.05, 0.0, -0.22))
        key_rot(body, 74, (0.0, 0.0, 0.08))
        key_rot(body, 144, (0.0, 0.0, 0.08))
        key_scale(body, 1, (1.0, 1.0, 1.0))
        key_scale(body, 66, (1.04, 1.04, 0.92))
        key_scale(body, 78, (0.96, 0.96, 1.08))
        key_scale(body, 90, (1.0, 1.0, 1.0))
        key_scale(body, 144, (1.0, 1.0, 1.0))
        animate_blink(mascot["eyes"], 114)
        _set_interp(body, "BEZIER")

    return scene
