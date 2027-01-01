"""RC3 material factory: tactile matte vinyl/ceramic, soft lilac toy belt, seamless #E2E2E2 stage."""
from __future__ import annotations

import bpy
from config import PALETTE_LIN, srgb_hex_to_linear


def _set_input(node, name: str, value) -> None:
    if name in node.inputs:
        node.inputs[name].default_value = value


def get_or_create_mat(
    name: str,
    rgba: tuple[float, float, float, float],
    *,
    roughness: float = 0.36,
    metallic: float = 0.0,
    coat: float = 0.18,
    coat_roughness: float = 0.22,
    subsurface: float = 0.08,
    alpha: float = 1.0,
    ior: float = 1.46,
    emission_strength: float = 0.0,
    backface_cull: bool = False,
):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    mat.use_backface_culling = backface_cull
    if alpha < 1.0:
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (420, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (80, 0)
    _set_input(bsdf, "Base Color", rgba)
    _set_input(bsdf, "Roughness", roughness)
    _set_input(bsdf, "Metallic", metallic)
    _set_input(bsdf, "Coat Weight", coat)
    _set_input(bsdf, "Coat Roughness", coat_roughness)
    _set_input(bsdf, "Subsurface Weight", subsurface)
    _set_input(bsdf, "Subsurface Scale", 0.05)
    _set_input(bsdf, "Alpha", alpha)
    _set_input(bsdf, "IOR", ior)
    _set_input(bsdf, "Specular IOR Level", 0.50)
    if emission_strength > 0.0:
        _set_input(bsdf, "Emission Color", rgba)
        _set_input(bsdf, "Emission Strength", emission_strength)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def build_seamless_floor_material(name: str = "MV_Seamless_Floor"):
    """Exact #E2E2E2 studio background that softly receives real contact shadows without visible grid/seam."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)
    # Use bright matte diffuse matched to #E2E2E2 so shadows read softly while lit areas vanish into page canvas!
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (240, 0)
    _set_input(bsdf, "Base Color", PALETTE_LIN["canvas"])
    _set_input(bsdf, "Roughness", 0.96)
    _set_input(bsdf, "Specular IOR Level", 0.04)
    _set_input(bsdf, "Coat Weight", 0.0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def build_conveyor_belt_material(name: str = "MV_Lilac_Belt"):
    """Playful matte lavender-lilac toy belt with soft pillowed rounded tread ridges (NO dark industrial stripes)."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (640, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (320, 0)
    _set_input(bsdf, "Roughness", 0.52)
    _set_input(bsdf, "Coat Weight", 0.08)
    _set_input(bsdf, "Specular IOR Level", 0.36)

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-560, 0)
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.name = "BeltScrollMapping"
    mapping.location = (-360, 0)

    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.location = (-140, 60)
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.wave_profile = "SIN"
    wave.inputs["Scale"].default_value = 2.6
    wave.inputs["Distortion"].default_value = 0.0
    wave.inputs["Detail"].default_value = 0.0

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (60, 80)
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = PALETTE_LIN["belt_a"]
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = PALETTE_LIN["belt_b"]

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (80, -140)
    bump.inputs["Strength"].default_value = 0.16
    bump.inputs["Distance"].default_value = 0.012

    nt.links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def build_flat_backdrop_material(name: str = "MV_Backdrop_Flat"):
    """Exact unlit #E2E2E2 emission matching webpage canvas byte-for-byte under Standard/AgX."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = PALETTE_LIN["canvas"]
    emit.inputs["Strength"].default_value = 1.0
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mat


def build_all_materials() -> dict[str, bpy.types.Material]:
    mats = {
        "floor": build_seamless_floor_material("MV_Seamless_Floor"),
        "backdrop_flat": build_flat_backdrop_material("MV_Backdrop_Flat"),
        "porcelain": get_or_create_mat(
            "MV_Porcelain", srgb_hex_to_linear("#F6F5FA"), roughness=0.30, coat=0.28, coat_roughness=0.14, subsurface=0.10
        ),
        "porcelain_trim": get_or_create_mat(
            "MV_Porcelain_Trim", srgb_hex_to_linear("#ECE9F5"), roughness=0.38, coat=0.16, subsurface=0.06
        ),
        "lilac": get_or_create_mat(
            "MV_Lilac", PALETTE_LIN["lilac"], roughness=0.32, coat=0.22, coat_roughness=0.16, subsurface=0.12
        ),
        "violet": get_or_create_mat(
            "MV_Violet", PALETTE_LIN["violet"], roughness=0.32, coat=0.22, coat_roughness=0.16, subsurface=0.08
        ),
        "deep_violet": get_or_create_mat(
            "MV_DeepViolet", PALETTE_LIN["deep_violet"], roughness=0.30, coat=0.26, coat_roughness=0.14, subsurface=0.04
        ),
        "lavender_glass": get_or_create_mat(
            "MV_LavenderGlass",
            srgb_hex_to_linear("#D6C6FF", alpha=0.80),
            roughness=0.18,
            coat=0.48,
            coat_roughness=0.08,
            subsurface=0.05,
            alpha=0.80,
            ior=1.48,
        ),
        "lavender_solid": get_or_create_mat(
            "MV_LavenderSolid", PALETTE_LIN["lavender"], roughness=0.34, coat=0.18
        ),
        "cheek": get_or_create_mat(
            "MV_Cheek", PALETTE_LIN["cheek"], roughness=0.55, coat=0.05, subsurface=0.15
        ),
        "roller_body": get_or_create_mat(
            "MV_Roller", srgb_hex_to_linear("#D8D0EE"), roughness=0.34, metallic=0.08, coat=0.26
        ),
        "roller_hub": get_or_create_mat(
            "MV_RollerHub", PALETTE_LIN["deep_violet"], roughness=0.30, coat=0.26
        ),
        "rubber_pad": get_or_create_mat(
            "MV_RubberPad", srgb_hex_to_linear("#26262E"), roughness=0.72, coat=0.04
        ),
        "ink": get_or_create_mat(
            "MV_Ink", PALETTE_LIN["ink"], roughness=0.22, coat=0.42
        ),
        "eye_shine": get_or_create_mat(
            "MV_EyeShine", srgb_hex_to_linear("#FFFFFF"), roughness=0.06, coat=0.5, emission_strength=0.9
        ),
        "belt": build_conveyor_belt_material("MV_Lilac_Belt"),
        "semantic_ok": get_or_create_mat(
            "MV_SemanticOK", PALETTE_LIN["semantic_ok"], roughness=0.34, coat=0.20
        ),
        "semantic_bad": get_or_create_mat(
            "MV_SemanticBad", PALETTE_LIN["semantic_bad"], roughness=0.34, coat=0.20
        ),
        "outline_ink": get_or_create_mat(
            "MV_OutlineInk", PALETTE_LIN["ink"], roughness=1.0, coat=0.0, backface_cull=True
        ),
    }
    out_mat = mats["outline_ink"]
    nt = out_mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = PALETTE_LIN["ink"]
    emit.inputs["Strength"].default_value = 1.0
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return mats


def add_ink_outline(obj: bpy.types.Object, outline_mat: bpy.types.Material, thickness: float = 0.009) -> None:
    """Selective subtle inverted-hull silhouette contour (never uniform heavy black on background)."""
    if obj.type != "MESH" or outline_mat is None:
        return
    if outline_mat.name not in [m.name for m in obj.data.materials if m]:
        obj.data.materials.append(outline_mat)
    idx = list(obj.data.materials).index(outline_mat)
    mod = obj.modifiers.new(name="InkHull", type="SOLIDIFY")
    mod.thickness = thickness
    mod.offset = 1.0
    mod.use_flip_normals = True
    mod.use_rim = False
    mod.material_offset = idx
