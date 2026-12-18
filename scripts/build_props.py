import math
import os
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix

from . import mesh_utils as mu
from . import materials as mats_lib
from . import textures as tex


def _merge_bm(dst_bm, src_bm, mat_index=0):
    vmap = {}
    for v in src_bm.verts:
        vmap[v.index] = dst_bm.verts.new(v.co)
    for f in src_bm.faces:
        nf = dst_bm.faces.new([vmap[v.index] for v in f.verts])
        nf.material_index = mat_index
    src_bm.free()


def _make_hazard_stripe_texture(name="Hazard_Stripes", size=512):
    """Yellow and black 45-degree diagonal hazard stripes with mild grime."""
    n = tex._fbm(size, size, scales=(8, 24, 64), seed=611)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    u = x / size
    v = y / size
    stripe = np.sin((u + v) * 2.0 * math.pi * 6.0) > 0.0

    yellow = np.array([0.88, 0.66, 0.08], dtype=np.float32)[None, None, :]
    black = np.array([0.07, 0.07, 0.08], dtype=np.float32)[None, None, :]
    col = np.where(stripe[:, :, None], yellow, black)
    col *= (0.76 + 0.30 * n[:, :, None])

    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = col
    return tex._image_from_rgba(name, rgba, "sRGB")


def _make_dollar_display_texture(name="Dollar_Display", w=1024, h=384):
    """Crisp glowing electronic LED readout showing '$ 00,000' on dark matrix."""
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.array([0.02, 0.04, 0.03], dtype=np.float32)
    rgba[:, :, 3] = 1.0

    # 7-segment / pixel bitmap glyphs for '$', '0', ','
    glyphs = {
        "$": [
            "  #  ",
            " ####",
            "# #  ",
            " ### ",
            "  # #",
            "#### ",
            "  #  ",
        ],
        "0": [
            " ### ",
            "#   #",
            "#  ##",
            "# # #",
            "##  #",
            "#   #",
            " ### ",
        ],
        ",": [
            "     ",
            "     ",
            "     ",
            "     ",
            "     ",
            "  ## ",
            "  #  ",
        ],
        " ": [
            "     ",
            "     ",
            "     ",
            "     ",
            "     ",
            "     ",
            "     ",
        ],
    }

    text = "$ 00,000"
    led_col = np.array([0.18, 0.98, 0.42], dtype=np.float32)
    bg_led = np.array([0.03, 0.09, 0.05], dtype=np.float32)

    # Subtle LED dot matrix grid
    yy, xx = np.mgrid[0:h, 0:w]
    dot_mask = ((xx % 8) < 6) & ((yy % 8) < 6)
    rgba[dot_mask, :3] = bg_led

    margin_x = 64
    margin_y = 64
    char_w = (w - 2 * margin_x) // len(text)
    char_h = h - 2 * margin_y
    pix_w = char_w // 6
    pix_h = char_h // 7

    for ci, ch in enumerate(text):
        pat = glyphs.get(ch, glyphs[" "])
        ox = margin_x + ci * char_w
        for row_i, row_str in enumerate(pat):
            # Flip vertically for Blender image coordinates (row 0 = bottom)
            py0 = margin_y + (6 - row_i) * pix_h
            py1 = py0 + pix_h - 3
            for col_i, sym in enumerate(row_str):
                if sym == "#":
                    px0 = ox + col_i * pix_w
                    px1 = px0 + pix_w - 3
                    rgba[py0:py1, px0:px1, :3] = led_col

    # Outer border frame line
    rgba[16:26, 16:w - 16, :3] = led_col * 0.7
    rgba[h - 26:h - 16, 16:w - 16, :3] = led_col * 0.7
    rgba[16:h - 16, 16:26, :3] = led_col * 0.7
    rgba[16:h - 16, w - 26:w - 16, :3] = led_col * 0.7

    return tex._image_from_rgba(name, rgba, "sRGB")


def build_cargo_van(out_dir):
    """Build an open cargo van (~5.4m long) facing -Y with wide open rear doors (+Y) and ramp."""
    mu.clear_scene()
    col = mu.ensure_collection("Cargo_Van")

    van_tex = tex.make_worn_metal_textures("Van_Body", (0.20, 0.27, 0.31), seed=711, size=512, rust_strength=0.55)
    steel_tex = tex.make_bare_metal_textures("Van_Steel", (0.20, 0.21, 0.23), seed=715, size=256, rust_amount=0.4)

    mat_paint = mats_lib.make_pbr_textured("Mat_Van_Paint", van_tex, bump_strength=0.12)
    mat_steel = mats_lib.make_pbr_textured("Mat_Van_Steel", steel_tex, bump_strength=0.10)
    mat_rubber = mats_lib.make_simple_pbr("Mat_Van_Rubber", (0.05, 0.05, 0.055), roughness=0.86)
    mat_glass = mats_lib.make_simple_pbr("Mat_Van_Glass", (0.14, 0.22, 0.28), roughness=0.08, coat_weight=0.8)
    mat_headlight = mats_lib.make_simple_pbr(
        "Mat_Van_Headlight", (1.0, 0.94, 0.76), emission=(1.0, 0.90, 0.65), emission_strength=6.0
    )
    mat_taillight = mats_lib.make_simple_pbr(
        "Mat_Van_Taillight", (0.9, 0.12, 0.08), emission=(0.95, 0.12, 0.08), emission_strength=3.0
    )

    bm_paint = bmesh.new()
    # Front cab lower nose + cab cabin (Y = -2.65 .. -0.85)
    _merge_bm(bm_paint, mu.make_rounded_box(2.06, 0.85, 0.95, bevel=0.04, segments=2, center=(0.0, -2.22, 0.92)))
    _merge_bm(bm_paint, mu.make_rounded_box(2.04, 1.05, 1.85, bevel=0.04, segments=2, center=(0.0, -1.38, 1.38)))

    # Hollow Cargo Box (Y = -0.86 .. +2.55, W=2.16, Z=0.52..2.48)
    # Left & Right walls
    for sx in (-1.03, 1.03):
        _merge_bm(bm_paint, mu.make_rounded_box(0.09, 3.42, 1.96, bevel=0.015, center=(sx, 0.84, 1.50)))
    # Roof
    _merge_bm(bm_paint, mu.make_rounded_box(2.14, 3.44, 0.09, bevel=0.02, center=(0.0, 0.84, 2.46)))
    # Front bulkhead wall separating cab and cargo
    _merge_bm(bm_paint, mu.make_rounded_box(2.06, 0.08, 1.92, bevel=0.01, center=(0.0, -0.86, 1.50)))

    # Two Rear Cargo Doors SWUNG WIDE OPEN (~115 deg) at Y = +2.55
    for sx in (-1.0, 1.0):
        door = mu.make_rounded_box(0.98, 0.06, 1.86, bevel=0.01, center=(0.0, 0.0, 0.0))
        # Pivot at outer hinge edge (sx * 1.02, +2.55)
        bmesh.ops.translate(door, vec=(-sx * 0.49, 0.0, 0.0), verts=door.verts)
        bmesh.ops.rotate(door, cent=(0, 0, 0), matrix=Matrix.Rotation(sx * math.radians(-115.0), 3, "Z"), verts=door.verts)
        bmesh.ops.translate(door, vec=(sx * 1.02, 2.55, 1.48), verts=door.verts)
        _merge_bm(bm_paint, door)

    paint_obj = mu.create_mesh_object("Cargo_Van_Body", bm_paint, mat_paint, col)
    mu.smart_uv_project(paint_obj)

    # Steel chassis, bumpers, cargo floor, and angled loading ramp
    bm_steel = bmesh.new()
    _merge_bm(bm_steel, mu.make_rounded_box(2.12, 3.40, 0.12, bevel=0.01, center=(0.0, 0.84, 0.50)))  # Cargo floor
    _merge_bm(bm_steel, mu.make_rounded_box(1.90, 5.15, 0.14, bevel=0.01, center=(0.0, -0.05, 0.40)))  # Chassis frame
    _merge_bm(bm_steel, mu.make_rounded_box(2.16, 0.18, 0.18, bevel=0.02, center=(0.0, -2.68, 0.46)))  # Front bumper
    _merge_bm(bm_steel, mu.make_rounded_box(2.16, 0.14, 0.14, bevel=0.015, center=(0.0, 2.58, 0.42)))  # Rear bumper step

    # Sloped Loading Ramp from (Y=2.55, Z=0.52) down to ground (Y=3.95, Z=0.0)
    ramp_len = math.hypot(1.40, 0.52)
    ramp_ang = math.atan2(0.52, 1.40)
    ramp = mu.make_rounded_box(1.86, ramp_len, 0.05, bevel=0.008, center=(0.0, 0.0, 0.0))
    bmesh.ops.rotate(ramp, cent=(0, 0, 0), matrix=Matrix.Rotation(-ramp_ang, 3, "X"), verts=ramp.verts)
    bmesh.ops.translate(ramp, vec=(0.0, 3.25, 0.26), verts=ramp.verts)
    _merge_bm(bm_steel, ramp)

    # 4 Wheel hubs
    for wx in (-0.98, 0.98):
        for wy in (-1.85, 1.65):
            hub = mu.make_lathe_bmesh([(0.0, -0.14), (0.20, -0.14), (0.20, 0.14), (0.0, 0.14)], segments=20)
            bmesh.ops.rotate(hub, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "Y"), verts=hub.verts)
            bmesh.ops.translate(hub, vec=(wx, wy, 0.36), verts=hub.verts)
            _merge_bm(bm_steel, hub)

    steel_obj = mu.create_mesh_object("Cargo_Van_Chassis", bm_steel, mat_steel, col)
    mu.smart_uv_project(steel_obj)
    steel_obj.parent = paint_obj

    # 4 Rubber Tires (radius 0.36m touching Z=0)
    bm_tires = bmesh.new()
    for wx in (-0.98, 0.98):
        for wy in (-1.85, 1.65):
            tire = mu.make_lathe_bmesh(
                [(0.18, -0.13), (0.33, -0.13), (0.36, -0.09), (0.36, 0.09), (0.33, 0.13), (0.18, 0.13)],
                segments=28,
                cap_bottom=False,
                cap_top=False,
            )
            bmesh.ops.rotate(tire, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "Y"), verts=tire.verts)
            bmesh.ops.translate(tire, vec=(wx, wy, 0.36), verts=tire.verts)
            _merge_bm(bm_tires, tire)
    tires_obj = mu.create_mesh_object("Cargo_Van_Tires", bm_tires, mat_rubber, col)
    tires_obj.parent = paint_obj

    # Windshield & Side Cab Windows
    bm_glass = mu.make_rounded_box(1.88, 0.04, 0.68, bevel=0.01, center=(0.0, 0.0, 0.0))
    bmesh.ops.rotate(bm_glass, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-18.0), 3, "X"), verts=bm_glass.verts)
    bmesh.ops.translate(bm_glass, vec=(0.0, -1.86, 1.72), verts=bm_glass.verts)
    glass_obj = mu.create_mesh_object("Cargo_Van_Windshield", bm_glass, mat_glass, col)
    glass_obj.parent = paint_obj

    # Glowing Headlights & Taillights
    bm_hl = bmesh.new()
    for hx in (-0.78, 0.78):
        _merge_bm(bm_hl, mu.make_rounded_box(0.24, 0.05, 0.14, bevel=0.01, center=(hx, -2.66, 0.78)))
    hl_obj = mu.create_mesh_object("Cargo_Van_Headlights", bm_hl, mat_headlight, col)
    hl_obj.parent = paint_obj

    bm_tl = bmesh.new()
    for hx in (-0.98, 0.98):
        _merge_bm(bm_tl, mu.make_rounded_box(0.08, 0.05, 0.24, bevel=0.01, center=(hx, 2.55, 0.76)))
    tl_obj = mu.create_mesh_object("Cargo_Van_Taillights", bm_tl, mat_taillight, col)
    tl_obj.parent = paint_obj

    mu.pack_and_save(os.path.join(out_dir, "cargo_van.blend"), os.path.join(out_dir, "cargo_van.glb"))


def build_extraction_station_parts(out_dir):
    """Build Extraction Platform (with yellow-black soft bumpers), Overhead Press+Pipe, Launch Button, and Dollar Display."""
    # 1. EXTRACTION PLATFORM
    mu.clear_scene()
    col = mu.ensure_collection("Extraction_Platform")
    steel_tex = tex.make_bare_metal_textures("Ext_Steel", (0.20, 0.22, 0.24), seed=730, size=512, rust_amount=0.45)
    hazard_img = _make_hazard_stripe_texture("Ext_Hazard_Tex", size=512)

    mat_steel = mats_lib.make_pbr_textured("Mat_Ext_Steel", steel_tex, bump_strength=0.14)
    mat_hazard = mats_lib.make_pbr_textured("Mat_Ext_Hazard", {"albedo": hazard_img}, roughness=0.65, bump_strength=0.0)
    mat_glow = mats_lib.make_simple_pbr(
        "Mat_Ext_GrateGlow", (0.95, 0.68, 0.14), emission=(1.0, 0.65, 0.10), emission_strength=2.5
    )

    # Steel platform deck (4.4m x 4.4m x 0.16m) + front ramp (-Y)
    bm_deck = mu.make_rounded_box(4.40, 4.40, 0.16, bevel=0.012, center=(0.0, 0.0, 0.08))
    # Front ramp sloping down to floor (-Y = -2.20..-2.85)
    ramp = mu.make_rounded_box(3.40, 0.72, 0.06, bevel=0.008, center=(0.0, 0.0, 0.0))
    bmesh.ops.rotate(ramp, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(12.5), 3, "X"), verts=ramp.verts)
    bmesh.ops.translate(ramp, vec=(0.0, -2.52, 0.07), verts=ramp.verts)
    _merge_bm(bm_deck, ramp)

    # Corner steel stanchion posts along Back (+Y) and Sides (+-X)
    for px, py in ((-2.10, -2.10), (2.10, -2.10), (-2.10, 2.10), (2.10, 2.10), (-2.10, 0.0), (2.10, 0.0)):
        _merge_bm(bm_deck, mu.make_rounded_box(0.14, 0.14, 0.78, bevel=0.01, center=(px, py, 0.45)))

    deck_obj = mu.create_mesh_object("Extraction_Platform_Deck", bm_deck, mat_steel, col)
    mu.smart_uv_project(deck_obj)

    # Soft Padded Yellow-Black Hazard Bumpers along Left, Right, Back edges
    bm_pad = bmesh.new()
    _merge_bm(bm_pad, mu.make_rounded_box(0.24, 4.10, 0.36, bevel=0.05, segments=3, center=(-2.05, 0.0, 0.56)))
    _merge_bm(bm_pad, mu.make_rounded_box(0.24, 4.10, 0.36, bevel=0.05, segments=3, center=(2.05, 0.0, 0.56)))
    _merge_bm(bm_pad, mu.make_rounded_box(4.10, 0.24, 0.36, bevel=0.05, segments=3, center=(0.0, 2.05, 0.56)))
    pad_obj = mu.create_mesh_object("Extraction_Bumpers", bm_pad, mat_hazard, col)
    mu.smart_uv_project(pad_obj)
    pad_obj.parent = deck_obj

    # Subtle glowing perimeter indicator strips on deck
    bm_glow = bmesh.new()
    for gx in (-1.75, 1.75):
        _merge_bm(bm_glow, mu.make_rounded_box(0.06, 3.60, 0.015, bevel=0.002, center=(gx, 0.0, 0.162)))
    _merge_bm(bm_glow, mu.make_rounded_box(3.50, 0.06, 0.015, bevel=0.002, center=(0.0, 1.75, 0.162)))
    glow_obj = mu.create_mesh_object("Extraction_Deck_Strips", bm_glow, mat_glow, col)
    glow_obj.parent = deck_obj

    mu.pack_and_save(os.path.join(out_dir, "extraction_platform.blend"), os.path.join(out_dir, "extraction_platform.glb"))

    # 2. OVERHEAD CEILING PRESS WITH PIPE
    mu.clear_scene()
    col = mu.ensure_collection("Extraction_Press")
    steel_tex = tex.make_bare_metal_textures("Press_Steel", (0.22, 0.24, 0.26), seed=740, size=512, rust_amount=0.45)
    hazard_img = _make_hazard_stripe_texture("Press_Hazard_Tex", size=512)
    mat_steel = mats_lib.make_pbr_textured("Mat_Press_Steel", steel_tex, bump_strength=0.14)
    mat_chrome = mats_lib.make_simple_pbr("Mat_Press_Chrome", (0.72, 0.75, 0.78), metallic=0.95, roughness=0.20)
    mat_hazard = mats_lib.make_pbr_textured("Mat_Press_Hazard", {"albedo": hazard_img}, roughness=0.60, bump_strength=0.0)

    bm_press = bmesh.new()
    # Heavy crusher ram plate at Z = 0.0 .. 0.34 (placed at Y = 3.1m above floor!)
    _merge_bm(bm_press, mu.make_rounded_box(3.40, 3.40, 0.28, bevel=0.02, center=(0.0, 0.0, 0.16)))
    # Upper hydraulic housing block at Z = 1.45 .. 2.35
    _merge_bm(bm_press, mu.make_rounded_box(3.60, 3.60, 0.85, bevel=0.03, center=(0.0, 0.0, 1.85)))
    # Thick overhead curved exhaust/chute pipe rising from top of press and curving into ceiling/wall
    pipe_pts = [
        (0.0, 0.0, 2.25),
        (0.0, 0.0, 2.85),
        (0.0, 0.55, 3.25),
        (0.0, 1.65, 3.35),
        (0.0, 2.80, 3.35),
    ]
    _merge_bm(bm_press, mu.make_tube_along_points(pipe_pts, 0.38, segments=24))
    # Pipe flange rings
    for pz in (2.35, 2.80):
        fl = mu.make_lathe_bmesh([(0.36, pz), (0.46, pz), (0.46, pz + 0.07), (0.36, pz + 0.07)], segments=24)
        _merge_bm(bm_press, fl)

    press_obj = mu.create_mesh_object("Extraction_Press_Body", bm_press, mat_steel, col)
    mu.smart_uv_project(press_obj)

    # 4 Shiny Hydraulic Piston Rods connecting crusher plate to housing
    bm_pistons = bmesh.new()
    for px in (-1.15, 1.15):
        for py in (-1.15, 1.15):
            rod = mu.make_tube_along_points([(px, py, 0.28), (px, py, 1.48)], 0.14, segments=20)
            _merge_bm(bm_pistons, rod)
    # Central main hydraulic cylinder
    _merge_bm(bm_pistons, mu.make_tube_along_points([(0.0, 0.0, 0.28), (0.0, 0.0, 1.48)], 0.26, segments=24))
    pis_obj = mu.create_mesh_object("Extraction_Press_Pistons", bm_pistons, mat_chrome, col)
    pis_obj.parent = press_obj

    # Hazard stripe rim around bottom crusher plate
    bm_rim = mu.make_rounded_box(3.48, 3.48, 0.12, bevel=0.01, center=(0.0, 0.0, 0.06))
    rim_obj = mu.create_mesh_object("Extraction_Press_HazardRim", bm_rim, mat_hazard, col)
    mu.smart_uv_project(rim_obj)
    rim_obj.parent = press_obj

    mu.pack_and_save(os.path.join(out_dir, "extraction_press.blend"), os.path.join(out_dir, "extraction_press.glb"))

    # 3. LAUNCH BUTTON CONSOLE
    mu.clear_scene()
    col = mu.ensure_collection("Extraction_Button")
    steel_tex = tex.make_bare_metal_textures("Btn_Steel", (0.24, 0.26, 0.28), seed=750, size=256, rust_amount=0.30)
    mat_steel = mats_lib.make_pbr_textured("Mat_Btn_Steel", steel_tex, bump_strength=0.10)
    mat_yellow = mats_lib.make_simple_pbr("Mat_Btn_Yellow", (0.85, 0.62, 0.08), metallic=0.25, roughness=0.42)
    mat_btn_glow = mats_lib.make_simple_pbr(
        "Mat_Btn_RedGlow", (0.95, 0.15, 0.10), emission=(1.0, 0.18, 0.10), emission_strength=6.5
    )

    bm_stand = mu.make_rounded_box(0.46, 0.46, 0.06, bevel=0.008, center=(0.0, 0.0, 0.03))
    _merge_bm(bm_stand, mu.make_tube_along_points([(0.0, 0.0, 0.05), (0.0, 0.0, 1.05)], 0.065, segments=16))
    head = mu.make_rounded_box(0.36, 0.32, 0.16, bevel=0.015, center=(0.0, 0.0, 0.0))
    bmesh.ops.rotate(head, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-28.0), 3, "X"), verts=head.verts)
    bmesh.ops.translate(head, vec=(0.0, 0.0, 1.12), verts=head.verts)
    _merge_bm(bm_stand, head)
    stand_obj = mu.create_mesh_object("Extraction_Button_Stand", bm_stand, mat_steel, col)
    mu.smart_uv_project(stand_obj)

    # Yellow protective collar + glowing red launch button
    bm_yel = mu.make_lathe_bmesh([(0.08, 0.0), (0.11, 0.0), (0.11, 0.04), (0.08, 0.04)], segments=24)
    bmesh.ops.rotate(bm_yel, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-28.0), 3, "X"), verts=bm_yel.verts)
    bmesh.ops.translate(bm_yel, vec=(0.0, -0.04, 1.19), verts=bm_yel.verts)
    yel_obj = mu.create_mesh_object("Extraction_Button_Collar", bm_yel, mat_yellow, col)
    yel_obj.parent = stand_obj

    bm_btn = mu.make_lathe_bmesh([(0.0, 0.0), (0.075, 0.0), (0.075, 0.05), (0.055, 0.065), (0.0, 0.065)], segments=24)
    bmesh.ops.rotate(bm_btn, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-28.0), 3, "X"), verts=bm_btn.verts)
    bmesh.ops.translate(bm_btn, vec=(0.0, -0.04, 1.195), verts=bm_btn.verts)
    btn_obj = mu.create_mesh_object("Extraction_Button_Cap", bm_btn, mat_btn_glow, col)
    btn_obj.parent = stand_obj

    mu.pack_and_save(os.path.join(out_dir, "extraction_button.blend"), os.path.join(out_dir, "extraction_button.glb"))

    # 4. LARGE ELECTRONIC DOLLAR DISPLAY
    mu.clear_scene()
    col = mu.ensure_collection("Extraction_Display")
    steel_tex = tex.make_bare_metal_textures("Disp_Steel", (0.14, 0.15, 0.17), seed=760, size=256, rust_amount=0.25)
    disp_img = _make_dollar_display_texture("Disp_LED_Tex")

    mat_steel = mats_lib.make_pbr_textured("Mat_Disp_Steel", steel_tex, bump_strength=0.10)
    # Emissive LED screen material using the generated '$ 00,000' texture
    mat_led = bpy.data.materials.new("Mat_Disp_LED")
    mat_led.use_nodes = True
    nt = mat_led.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = disp_img
    nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 3.8
    bsdf.inputs["Roughness"].default_value = 0.2

    bm_case = mu.make_rounded_box(2.60, 0.24, 0.96, bevel=0.02, center=(0.0, 0.0, 0.48))
    case_obj = mu.create_mesh_object("Extraction_Display_Case", bm_case, mat_steel, col)
    mu.smart_uv_project(case_obj)

    bm_scr = mu.make_rounded_box(2.38, 0.02, 0.78, bevel=0.002, center=(0.0, -0.118, 0.48))
    scr_obj = mu.create_mesh_object("Extraction_Display_Screen", bm_scr, mat_led, col)
    mu.planar_front_uv(scr_obj, -1.19, 1.19, 0.09, 0.87)
    scr_obj.parent = case_obj

    mu.pack_and_save(os.path.join(out_dir, "extraction_display.blend"), os.path.join(out_dir, "extraction_display.glb"))


def build_mansion_door_and_window(out_dir):
    """Build an ornate wooden mansion door and tall arched window frame for architectural polish."""
    # 1. Mansion Door Leaf (1.15m wide x 2.60m tall, pivot at left hinge X=-0.575)
    mu.clear_scene()
    col = mu.ensure_collection("Mansion_Door")
    w_tex = tex.make_wood_textures("Door_Wood", (0.14, 0.075, 0.040), seed=770, size=512, wear=0.4)
    mat_wood = mats_lib.make_pbr_textured("Mat_Door_Wood", w_tex, bump_strength=0.12)
    mat_brass = mats_lib.make_simple_pbr("Mat_Door_Brass", (0.72, 0.54, 0.22), metallic=0.90, roughness=0.30)

    bm_door = mu.make_rounded_box(1.15, 0.08, 2.60, bevel=0.008, center=(0.575, 0.0, 1.30))
    # Raised molding panels
    _merge_bm(bm_door, mu.make_rounded_box(0.84, 0.11, 1.05, bevel=0.006, center=(0.575, 0.0, 1.88)))
    _merge_bm(bm_door, mu.make_rounded_box(0.84, 0.11, 0.88, bevel=0.006, center=(0.575, 0.0, 0.65)))
    door_obj = mu.create_mesh_object("Mansion_Door_Leaf", bm_door, mat_wood, col)
    mu.smart_uv_project(door_obj)

    bm_hw = bmesh.new()
    for hy in (-0.07, 0.07):
        _merge_bm(bm_hw, mu.make_rounded_box(0.05, 0.05, 0.16, bevel=0.005, center=(1.02, hy, 1.05)))
    hw_obj = mu.create_mesh_object("Mansion_Door_Handle", bm_hw, mat_brass, col)
    hw_obj.parent = door_obj

    mu.pack_and_save(os.path.join(out_dir, "mansion_door.blend"), os.path.join(out_dir, "mansion_door.glb"))


def build_all_props(base_dir):
    out_dir = os.path.join(base_dir, "models", "props")
    print("Building cargo_van...")
    build_cargo_van(out_dir)
    print("Building extraction_station parts...")
    build_extraction_station_parts(out_dir)
    print("Building mansion_door...")
    build_mansion_door_and_window(out_dir)


if __name__ == "__main__":
    build_all_props(os.getcwd())
