import bpy
from . import textures as tex


def _new_principled(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    return mat, nt, bsdf


def make_pbr_textured(
    name,
    tex_dict,
    metallic=None,
    roughness=None,
    coat_weight=0.0,
    coat_roughness=0.1,
    bump_strength=0.14,
):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat, nt, bsdf = _new_principled(name)

    if "albedo" in tex_dict and tex_dict["albedo"] is not None:
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = tex_dict["albedo"]
        nt.links.new(node.outputs["Color"], bsdf.inputs["Base Color"])

    if "roughness" in tex_dict and tex_dict["roughness"] is not None:
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = tex_dict["roughness"]
        nt.links.new(node.outputs["Color"], bsdf.inputs["Roughness"])
    elif roughness is not None:
        bsdf.inputs["Roughness"].default_value = roughness

    if "metallic" in tex_dict and tex_dict["metallic"] is not None:
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = tex_dict["metallic"]
        nt.links.new(node.outputs["Color"], bsdf.inputs["Metallic"])
    elif metallic is not None:
        bsdf.inputs["Metallic"].default_value = metallic

    if "bump" in tex_dict and tex_dict["bump"] is not None and bump_strength > 0.0:
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = tex_dict["bump"]
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.004
        nt.links.new(node.outputs["Color"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Coat Weight"].default_value = coat_weight
    bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    return mat


def make_simple_pbr(
    name,
    color=(0.5, 0.5, 0.5),
    metallic=0.0,
    roughness=0.45,
    coat_weight=0.0,
    coat_roughness=0.1,
    transmission=0.0,
    ior=1.45,
    alpha=1.0,
    emission=None,
    emission_strength=0.0,
):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat, nt, bsdf = _new_principled(name)
    bsdf.inputs["Base Color"].default_value = (*color[:3], 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Coat Weight"].default_value = coat_weight
    bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    bsdf.inputs["Transmission Weight"].default_value = transmission
    bsdf.inputs["IOR"].default_value = ior
    bsdf.inputs["Alpha"].default_value = alpha
    if emission is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (*emission[:3], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 1.0 or transmission > 0.0:
        mat.surface_render_method = "BLENDED"
    return mat


ROBOT_COLORS = {
    "orange": ((0.76, 0.30, 0.10), 11),
    "blue": ((0.14, 0.38, 0.62), 23),
    "green": ((0.16, 0.46, 0.24), 37),
    "yellow": ((0.76, 0.58, 0.13), 53),
}


def get_robot_materials(color_key):
    rgb, seed = ROBOT_COLORS[color_key]
    paint_tex = tex.make_worn_metal_textures(f"Robot_{color_key}", rgb, seed=seed, size=512)
    joint_tex = tex.make_bare_metal_textures("Robot_JointMetal", (0.28, 0.30, 0.32), seed=91, size=256, rust_amount=0.35)
    return {
        "paint": make_pbr_textured(f"Mat_Robot_{color_key}", paint_tex, bump_strength=0.14),
        "joint": make_pbr_textured("Mat_Robot_Joint", joint_tex, bump_strength=0.10),
        "interior": make_simple_pbr("Mat_Robot_Interior", (0.04, 0.04, 0.045), metallic=0.6, roughness=0.75),
        "sclera": make_simple_pbr("Mat_Eye_Sclera", (0.94, 0.92, 0.87), metallic=0.0, roughness=0.12, coat_weight=0.7, coat_roughness=0.05),
        "pupil": make_simple_pbr("Mat_Eye_Pupil", (0.02, 0.02, 0.025), metallic=0.0, roughness=0.08, coat_weight=0.8, coat_roughness=0.04),
    }


def get_grabber_materials():
    body_tex = tex.make_bare_metal_textures("Grabber_Body", (0.24, 0.27, 0.30), seed=120, size=512, rust_amount=0.25)
    dark_tex = tex.make_bare_metal_textures("Grabber_Dark", (0.12, 0.13, 0.15), seed=125, size=256, rust_amount=0.20)
    return {
        "body": make_pbr_textured("Mat_Grabber_Body", body_tex, bump_strength=0.12),
        "dark": make_pbr_textured("Mat_Grabber_Dark", dark_tex, bump_strength=0.10),
        "grip": make_simple_pbr("Mat_Grabber_Grip", (0.07, 0.07, 0.08), metallic=0.0, roughness=0.82),
        "coil": make_simple_pbr(
            "Mat_Grabber_Coil",
            (0.20, 0.92, 1.0),
            metallic=0.0,
            roughness=0.15,
            emission=(0.10, 0.88, 1.0),
            emission_strength=7.5,
        ),
        "core": make_simple_pbr(
            "Mat_Grabber_Core",
            (0.60, 0.98, 1.0),
            metallic=0.0,
            roughness=0.1,
            emission=(0.35, 0.96, 1.0),
            emission_strength=10.0,
        ),
        "accent_red": make_simple_pbr("Mat_Grabber_Red", (0.65, 0.12, 0.10), metallic=0.35, roughness=0.38),
        "glass": make_simple_pbr(
            "Mat_Clear_Glass",
            (0.88, 0.94, 0.96),
            metallic=0.0,
            roughness=0.06,
            transmission=0.85,
            ior=1.50,
            alpha=0.35,
            coat_weight=0.5,
        ),
    }


def get_cart_materials():
    iron_tex = tex.make_bare_metal_textures("Cart_Iron", (0.31, 0.32, 0.33), seed=210, size=512, rust_amount=0.45)
    tray_tex = tex.make_worn_metal_textures("Cart_Tray", (0.33, 0.34, 0.35), seed=215, size=512, rust_strength=0.75, chip_strength=0.3)
    return {
        "frame": make_pbr_textured("Mat_Cart_Frame", iron_tex, bump_strength=0.14),
        "tray": make_pbr_textured("Mat_Cart_Tray", tray_tex, bump_strength=0.16),
        "rubber": make_simple_pbr("Mat_Cart_Rubber", (0.06, 0.06, 0.065), metallic=0.0, roughness=0.85),
        "hub": make_simple_pbr("Mat_Cart_Hub", (0.42, 0.43, 0.44), metallic=0.85, roughness=0.35),
    }


def get_loot_materials(item_key=None):
    all_items = item_key is None
    mats = {}

    if all_items or item_key == "porcelain_cup":
        cup_tex = tex.make_porcelain_textures("Porcelain_Cup", is_vase=False, size=512)
        mats["porcelain_cup"] = make_pbr_textured("Mat_Porcelain_Cup", cup_tex, metallic=0.0, coat_weight=0.75, coat_roughness=0.06, bump_strength=0.0)
        mats["porcelain_plain"] = make_simple_pbr("Mat_Porcelain_Plain", (0.93, 0.90, 0.84), metallic=0.0, roughness=0.12, coat_weight=0.75, coat_roughness=0.06)

    if all_items or item_key == "painted_vase":
        vase_tex = tex.make_porcelain_textures("Porcelain_Vase", is_vase=True, size=512)
        mats["porcelain_vase"] = make_pbr_textured("Mat_Porcelain_Vase", vase_tex, metallic=0.0, coat_weight=0.75, coat_roughness=0.06, bump_strength=0.0)
        mats["porcelain_plain"] = make_simple_pbr("Mat_Porcelain_Plain", (0.93, 0.90, 0.84), metallic=0.0, roughness=0.12, coat_weight=0.75, coat_roughness=0.06)

    if all_items or item_key == "golden_crown":
        gold_tex = tex.make_bare_metal_textures("Antique_Gold", (0.78, 0.59, 0.22), seed=444, size=512, rust_amount=0.12)
        mats["gold"] = make_pbr_textured("Mat_Antique_Gold", gold_tex, metallic=0.92, bump_strength=0.08)
        mats["ruby"] = make_simple_pbr("Mat_Gem_Ruby", (0.75, 0.04, 0.08), metallic=0.05, roughness=0.06, coat_weight=0.9, coat_roughness=0.03, ior=1.77)
        mats["sapphire"] = make_simple_pbr("Mat_Gem_Sapphire", (0.06, 0.18, 0.78), metallic=0.05, roughness=0.06, coat_weight=0.9, coat_roughness=0.03, ior=1.77)
        mats["emerald"] = make_simple_pbr("Mat_Gem_Emerald", (0.05, 0.55, 0.18), metallic=0.05, roughness=0.06, coat_weight=0.9, coat_roughness=0.03, ior=1.58)

    if all_items or item_key in ("table_clock", "retro_radio", "crt_tv"):
        wood_dark = tex.make_wood_textures("Wood_Dark", (0.16, 0.085, 0.045), seed=311, size=512, wear=0.35)
        mats["wood_dark"] = make_pbr_textured("Mat_Wood_Dark", wood_dark, metallic=0.0, coat_weight=0.2, coat_roughness=0.25, bump_strength=0.12)

    if all_items or item_key in ("table_clock", "gramophone", "wooden_piano"):
        brass_tex = tex.make_bare_metal_textures("Antique_Brass", (0.72, 0.54, 0.24), seed=455, size=512, rust_amount=0.18)
        mats["brass"] = make_pbr_textured("Mat_Antique_Brass", brass_tex, metallic=0.88, bump_strength=0.10)

    if all_items or item_key == "table_clock":
        clock_dial = tex.make_clock_dial_texture(size=512)
        mats["clock_dial"] = make_pbr_textured("Mat_Clock_Dial", {"albedo": clock_dial}, metallic=0.0, roughness=0.65, bump_strength=0.0)
        mats["clock_hands"] = make_simple_pbr("Mat_Clock_Hands", (0.05, 0.05, 0.05), metallic=0.6, roughness=0.35)
        mats["glass"] = make_simple_pbr("Mat_Loot_Glass", (0.86, 0.92, 0.94), metallic=0.0, roughness=0.05, transmission=0.85, ior=1.50, alpha=0.30, coat_weight=0.6)

    if all_items or item_key == "retro_radio":
        grille_tex = tex.make_radio_grille_texture(size=512)
        mats["radio_face"] = make_simple_pbr("Mat_Radio_Face", (0.76, 0.72, 0.64), metallic=0.05, roughness=0.45)
        mats["radio_grille"] = make_pbr_textured("Mat_Radio_Grille", grille_tex, metallic=0.0, roughness=0.85, bump_strength=0.25)
        mats["radio_dial"] = make_simple_pbr("Mat_Radio_Dial", (0.12, 0.14, 0.15), metallic=0.1, roughness=0.25, coat_weight=0.5)
        mats["chrome"] = make_simple_pbr("Mat_Chrome", (0.78, 0.80, 0.82), metallic=0.95, roughness=0.18)

    if all_items or item_key == "crt_tv":
        crt_tex = tex.make_crt_screen_texture(size=512)
        mats["tv_plastic"] = make_simple_pbr("Mat_TV_Bezel", (0.36, 0.35, 0.33), metallic=0.15, roughness=0.48)
        mats["crt_screen"] = make_pbr_textured("Mat_CRT_Screen", {"albedo": crt_tex}, metallic=0.0, roughness=0.08, coat_weight=0.9, coat_roughness=0.04, bump_strength=0.0)
        mats["chrome"] = make_simple_pbr("Mat_Chrome", (0.78, 0.80, 0.82), metallic=0.95, roughness=0.18)

    if all_items or item_key == "gramophone":
        wood_mahog = tex.make_wood_textures("Wood_Mahogany", (0.22, 0.09, 0.045), seed=322, size=512, wear=0.30)
        mats["wood_mahogany"] = make_pbr_textured("Mat_Wood_Mahogany", wood_mahog, metallic=0.0, coat_weight=0.35, coat_roughness=0.18, bump_strength=0.10)
        mats["vinyl"] = make_simple_pbr("Mat_Vinyl", (0.035, 0.035, 0.04), metallic=0.05, roughness=0.20, coat_weight=0.4)
        mats["record_label"] = make_simple_pbr("Mat_Record_Label", (0.62, 0.14, 0.10), metallic=0.0, roughness=0.55)

    if all_items or item_key == "wooden_piano":
        wood_piano = tex.make_wood_textures("Wood_Piano", (0.13, 0.075, 0.042), seed=333, size=512, wear=0.45)
        sheet_tex = tex.make_sheet_music_texture(size=512)
        mats["wood_piano"] = make_pbr_textured("Mat_Wood_Piano", wood_piano, metallic=0.0, coat_weight=0.25, coat_roughness=0.22, bump_strength=0.14)
        mats["ivory"] = make_simple_pbr("Mat_Piano_Ivory", (0.88, 0.83, 0.70), metallic=0.0, roughness=0.28, coat_weight=0.25)
        mats["ebony"] = make_simple_pbr("Mat_Piano_Ebony", (0.04, 0.038, 0.035), metallic=0.0, roughness=0.35)
        mats["sheet_music"] = make_pbr_textured("Mat_Sheet_Music", {"albedo": sheet_tex}, metallic=0.0, roughness=0.82, bump_strength=0.0)

    return mats
