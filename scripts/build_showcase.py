import math
import os
import bpy
import bmesh
from mathutils import Vector, Euler

from . import mesh_utils as mu
from . import materials as mats_lib


def _append_blend_asset(blend_path, col_name, location=(0, 0, 0), rot_z_deg=0.0):
    """Append all objects from a .blend file into a new collection and place root objects."""
    col = mu.ensure_collection(col_name)
    with bpy.data.libraries.load(blend_path, link=False) as (data_from, data_to):
        data_to.objects = list(data_from.objects)

    roots = []
    for obj in data_to.objects:
        if obj is not None:
            col.objects.link(obj)
            if obj.parent is None:
                roots.append(obj)

    for root in roots:
        root.location = Vector(location)
        root.rotation_euler = Euler((0.0, 0.0, math.radians(rot_z_deg)), "XYZ")

    return roots


def _make_pedestal(name, radius, height, location, mat, col):
    bm = mu.make_lathe_bmesh(
        [
            (0.0, 0.0),
            (radius * 1.08, 0.0),
            (radius * 1.08, 0.015),
            (radius, 0.025),
            (radius, height - 0.015),
            (radius * 1.04, height - 0.005),
            (radius * 1.04, height),
            (0.0, height),
        ],
        segments=40,
    )
    bmesh.ops.translate(bm, vec=location, verts=bm.verts)
    return mu.create_mesh_object(name, bm, mat, col)


def _create_studio_stage(col):
    """Create a large dark-slate studio floor disc so 360-degree camera angles are unobstructed."""
    floor_mat = mats_lib.make_simple_pbr("Mat_Studio_Floor", (0.15, 0.16, 0.18), metallic=0.05, roughness=0.68)
    ped_mat = mats_lib.make_simple_pbr("Mat_Studio_Pedestal", (0.09, 0.10, 0.12), metallic=0.2, roughness=0.45)

    bm = mu.make_lathe_bmesh([(0.0, -0.02), (8.5, -0.02), (8.5, 0.0), (0.0, 0.0)], segments=64, cap_bottom=False, cap_top=False)
    mu.create_mesh_object("Studio_Floor", bm, floor_mat, col)
    return ped_mat


def _add_area_light(name, location, target, energy, size, color, col):
    ldata = bpy.data.lights.new(name=name, type="AREA")
    ldata.energy = energy
    ldata.size = size
    ldata.color = color
    lobj = bpy.data.objects.new(name, ldata)
    col.objects.link(lobj)
    lobj.location = Vector(location)
    direction = Vector(target) - lobj.location
    lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return lobj


def _add_camera(name, location, target, lens, col):
    cdata = bpy.data.cameras.new(name=name)
    cdata.lens = lens
    cdata.clip_start = 0.05
    cdata.clip_end = 100.0
    cobj = bpy.data.objects.new(name, cdata)
    col.objects.link(cobj)
    cobj.location = Vector(location)
    direction = Vector(target) - cobj.location
    cobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return cobj


def build_showcase_and_render(base_dir):
    mu.clear_scene()
    scene = bpy.context.scene

    # World ambient lighting
    world = bpy.data.worlds.new("Showcase_World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.18, 0.19, 0.22, 1.0)
        bg.inputs["Strength"].default_value = 0.90

    stage_col = mu.ensure_collection("Studio_Stage")
    ped_mat = _create_studio_stage(stage_col)

    player_dir = os.path.join(base_dir, "models", "player")
    loot_dir = os.path.join(base_dir, "models", "loot")

    # --- BACK ROW: Player & Gear (Y = +0.65) ---
    _append_blend_asset(os.path.join(player_dir, "robot_orange.blend"), "Showcase_Robot_Orange", (-2.45, 0.65, 0.0), 0.0)
    _append_blend_asset(os.path.join(player_dir, "robot_blue.blend"), "Showcase_Robot_Blue", (-1.60, 0.65, 0.0), 0.0)
    _append_blend_asset(os.path.join(player_dir, "robot_green.blend"), "Showcase_Robot_Green", (-0.75, 0.65, 0.0), 0.0)
    _append_blend_asset(os.path.join(player_dir, "robot_yellow.blend"), "Showcase_Robot_Yellow", (0.10, 0.65, 0.0), 0.0)

    # Grabber device on display plinth angled to show full profile + glowing blue coil
    _make_pedestal("Pedestal_Grabber", 0.24, 0.36, (0.95, 0.65, 0.0), ped_mat, stage_col)
    _append_blend_asset(os.path.join(player_dir, "grabber_device.blend"), "Showcase_Grabber", (0.95, 0.65, 0.36), -55.0)

    # Iron loot cart angled cleanly so cage, handle, and 4 caster wheels are clearly visible
    _append_blend_asset(os.path.join(player_dir, "loot_cart.blend"), "Showcase_Cart", (1.92, 0.65, 0.0), -38.0)

    # --- FRONT ROW: 8 Loot Items (Y = -0.68) ---
    _make_pedestal("Pedestal_Cup", 0.14, 0.16, (-2.55, -0.68, 0.0), ped_mat, stage_col)
    _append_blend_asset(os.path.join(loot_dir, "porcelain_cup.blend"), "Showcase_Cup", (-2.55, -0.68, 0.16), -12.0)

    _append_blend_asset(os.path.join(loot_dir, "painted_vase.blend"), "Showcase_Vase", (-1.98, -0.68, 0.0), 0.0)

    _make_pedestal("Pedestal_Crown", 0.16, 0.16, (-1.40, -0.68, 0.0), ped_mat, stage_col)
    _append_blend_asset(os.path.join(loot_dir, "golden_crown.blend"), "Showcase_Crown", (-1.40, -0.68, 0.16), 0.0)

    _append_blend_asset(os.path.join(loot_dir, "table_clock.blend"), "Showcase_Clock", (-0.80, -0.68, 0.0), 0.0)
    _append_blend_asset(os.path.join(loot_dir, "retro_radio.blend"), "Showcase_Radio", (-0.20, -0.68, 0.0), 0.0)
    _append_blend_asset(os.path.join(loot_dir, "crt_tv.blend"), "Showcase_TV", (0.50, -0.68, 0.0), 0.0)
    _append_blend_asset(os.path.join(loot_dir, "gramophone.blend"), "Showcase_Gramophone", (1.22, -0.68, 0.0), -12.0)
    _append_blend_asset(os.path.join(loot_dir, "wooden_piano.blend"), "Showcase_Piano", (2.35, -0.58, 0.0), -16.0)

    # --- STUDIO LIGHTING ---
    light_col = mu.ensure_collection("Studio_Lights")
    _add_area_light("Key_Light", (-3.5, -4.5, 4.2), (0.0, 0.0, 0.5), energy=580.0, size=3.5, color=(1.0, 0.96, 0.90), col=light_col)
    _add_area_light("Fill_Light", (4.0, -3.5, 2.6), (0.0, 0.0, 0.5), energy=280.0, size=3.5, color=(0.82, 0.90, 1.0), col=light_col)
    _add_area_light("Rim_Light", (0.2, 4.2, 3.8), (0.0, 0.0, 0.6), energy=460.0, size=4.0, color=(0.95, 0.97, 1.0), col=light_col)

    # --- CAMERAS ---
    cam_col = mu.ensure_collection("Studio_Cameras")
    cams = [
        ("01_showcase_hero.png", _add_camera("Cam_Hero", (-1.10, -5.85, 2.45), (0.05, 0.0, 0.50), 34.0, cam_col), 1600, 900),
        ("02_showcase_front.png", _add_camera("Cam_Front", (0.05, -6.35, 1.45), (0.05, 0.0, 0.50), 36.0, cam_col), 1600, 900),
        ("03_showcase_back_3quarter.png", _add_camera("Cam_Back3Q", (2.80, 4.80, 2.45), (-0.10, 0.0, 0.50), 34.0, cam_col), 1600, 900),
        ("04_closeup_player_gear.png", _add_camera("Cam_Player", (-0.15, -4.15, 1.45), (-0.15, 0.65, 0.58), 32.0, cam_col), 1600, 820),
        ("05_closeup_loot_small.png", _add_camera("Cam_LootSmall", (-1.35, -3.15, 0.85), (-1.35, -0.68, 0.22), 36.0, cam_col), 1600, 820),
        ("06_closeup_loot_large.png", _add_camera("Cam_LootLarge", (1.45, -3.65, 1.25), (1.45, -0.62, 0.52), 36.0, cam_col), 1600, 820),
    ]
    scene.camera = cams[0][1]

    # Render settings
    scene.render.engine = "BLENDER_EEVEE"
    scene.view_settings.view_transform = "AgX" if "AgX" in [e.identifier for e in scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    scene.render.image_settings.file_format = "PNG"

    # Save showcase_step1.blend
    showcase_path = os.path.join(base_dir, "models", "showcase_step1.blend")
    mu.pack_and_save(showcase_path, glb_path=None)

    # Render all check views into checks/step-1/
    checks_dir = os.path.join(base_dir, "checks", "step-1")
    os.makedirs(checks_dir, exist_ok=True)
    for fname, cam, rx, ry in cams:
        scene.camera = cam
        scene.render.resolution_x = rx
        scene.render.resolution_y = ry
        scene.render.filepath = os.path.join(checks_dir, fname)
        print(f"Rendering {fname}...")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    build_showcase_and_render(os.getcwd())
