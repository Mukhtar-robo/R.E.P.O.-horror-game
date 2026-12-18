import math
import os
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

from . import mesh_utils as mu
from . import materials as mats_lib
from . import textures as tex


def _merge_bm(dst_bm, src_bm, mat_index=0):
    vmap = {}
    for v in src_bm.verts:
        vmap[v] = dst_bm.verts.new(v.co)
    for f in src_bm.faces:
        nf = dst_bm.faces.new([vmap[v] for v in f.verts])
        nf.material_index = mat_index
    src_bm.free()


def _create_rigged_part(name, bm, materials, col, armature_obj, bone_name, smooth=True):
    """Create mesh object parented to armature_obj and bound 100% to `bone_name`."""
    obj = mu.create_mesh_object(name, bm, materials, col, smooth=smooth)
    mu.smart_uv_project(obj)
    obj.parent = armature_obj
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = armature_obj
    vg = obj.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    return obj


def _create_armature(name, bones_spec, col):
    """
    Create an Armature object in Edit Mode.
    bones_spec: list of (bone_name, head_vec, tail_vec, parent_name_or_None, roll_deg)
    """
    arm_data = bpy.data.armatures.new(name + "_ArmData")
    arm_obj = bpy.data.objects.new(name, arm_data)
    col.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    ebones = arm_data.edit_bones
    created = {}
    for b_name, head, tail, parent_name, roll_deg in bones_spec:
        eb = ebones.new(b_name)
        eb.head = Vector(head)
        eb.tail = Vector(tail)
        eb.roll = math.radians(roll_deg)
        if parent_name and parent_name in created:
            eb.parent = created[parent_name]
        created[b_name] = eb
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def _bake_nla_animations(arm_obj, anims_spec):
    """
    Bake keyframes onto PoseBones into separate NLA tracks for glTF export.
    anims_spec: dict[anim_name] -> (frame_len, loop_bool, dict[frame_int] -> dict[bone_name] -> (loc_tuple, rot_deg_tuple))
    """
    arm_obj.animation_data_create()
    for anim_name, (frame_len, _is_loop, keyframes) in anims_spec.items():
        act = bpy.data.actions.new(name=anim_name)
        arm_obj.animation_data.action = act
        # Reset all pose bones first
        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "XYZ"
            pb.location = (0.0, 0.0, 0.0)
            pb.rotation_euler = (0.0, 0.0, 0.0)

        for frame_idx, bone_poses in sorted(keyframes.items()):
            # Reset bones not explicitly keyed at frame 1 to zero if needed
            if frame_idx == 1:
                for pb in arm_obj.pose.bones:
                    pb.location = (0.0, 0.0, 0.0)
                    pb.rotation_euler = (0.0, 0.0, 0.0)
                    if pb.name not in bone_poses:
                        pb.keyframe_insert("location", frame=1)
                        pb.keyframe_insert("rotation_euler", frame=1)

            for b_name, (loc, rot_deg) in bone_poses.items():
                if b_name not in arm_obj.pose.bones:
                    continue
                pb = arm_obj.pose.bones[b_name]
                pb.rotation_mode = "XYZ"
                pb.location = Vector(loc)
                pb.rotation_euler = Euler(
                    (math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])),
                    "XYZ",
                )
                pb.keyframe_insert("location", frame=frame_idx)
                pb.keyframe_insert("rotation_euler", frame=frame_idx)

        track = arm_obj.animation_data.nla_tracks.new()
        track.name = anim_name
        strip = track.strips.new(anim_name, 1, act)
        strip.action_frame_start = 1
        strip.action_frame_end = frame_len

    arm_obj.animation_data.action = None
    for pb in arm_obj.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)


def _export_rigged_asset(blend_path, glb_path):
    os.makedirs(os.path.dirname(blend_path), exist_ok=True)
    for img in bpy.data.images:
        if img.source == "GENERATED" or not img.packed_file:
            try:
                img.pack()
            except Exception:
                pass
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format="GLB",
        export_yup=True,
        export_apply=False,
        export_materials="EXPORT",
        export_texcoords=True,
        export_normals=True,
        export_skins=True,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_nla_strips=True,
        use_selection=False,
    )


def _make_tattered_fabric_textures(prefix, base_rgb, seed=810, size=512, grime=0.55):
    n1 = tex._fbm(size, size, scales=(6, 16, 48, 96), seed=seed)
    n2 = tex._fbm_aniso(size, size, scale_pairs=((4, 18), (12, 48)), seed=seed + 13)
    v_grad = np.linspace(0.0, 1.0, size, dtype=np.float32)[:, None]
    hem_mud = np.clip(1.0 - v_grad * 2.2, 0.0, 1.0) * grime

    base = np.array(base_rgb, dtype=np.float32)[None, None, :]
    mud = np.array([0.14, 0.11, 0.07], dtype=np.float32)[None, None, :]
    col = base * (0.72 + 0.42 * n1[:, :, None]) * (0.82 + 0.28 * n2[:, :, None])
    col = col * (1.0 - hem_mud[:, :, None]) + mud * hem_mud[:, :, None]

    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = col
    rough = np.clip(0.75 + 0.20 * n1, 0.55, 0.96)
    bump = np.clip(0.5 + 0.25 * (n1 - 0.5), 0.0, 1.0)
    return {
        "albedo": tex._image_from_rgba(f"{prefix}_Albedo", rgba, "sRGB"),
        "roughness": tex._image_from_gray(f"{prefix}_Rough", rough),
        "bump": tex._image_from_gray(f"{prefix}_Bump", bump),
    }


def _make_bandage_textures(prefix, size=256):
    n = tex._fbm(size, size, scales=(8, 24, 64), seed=822)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    wrap = 0.5 + 0.5 * np.sin((y / size) * 2.0 * math.pi * 12.0 + x * 0.05)
    cream = np.array([0.74, 0.68, 0.56], dtype=np.float32)[None, None, :]
    stain = np.array([0.38, 0.22, 0.16], dtype=np.float32)[None, None, :]
    col = cream * (0.80 + 0.25 * wrap[:, :, None]) * (0.82 + 0.26 * n[:, :, None])
    stain_m = np.clip((n - 0.60) * 2.2, 0.0, 0.65)[:, :, None]
    col = col * (1.0 - stain_m) + stain * stain_m
    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = col
    return {
        "albedo": tex._image_from_rgba(f"{prefix}_Albedo", rgba, "sRGB"),
        "bump": tex._image_from_gray(f"{prefix}_Bump", np.clip(wrap, 0.0, 1.0)),
    }


def _make_zombie_skin_texture(prefix, size=512):
    n1 = tex._fbm(size, size, scales=(6, 16, 48, 96), seed=844)
    n2 = tex._fbm(size, size, scales=(20, 64), seed=851)
    pale = np.array([0.66, 0.62, 0.56], dtype=np.float32)[None, None, :]
    bruise = np.array([0.28, 0.24, 0.22], dtype=np.float32)[None, None, :]
    vein = np.array([0.22, 0.12, 0.12], dtype=np.float32)[None, None, :]
    col = pale * (0.80 + 0.28 * n1[:, :, None])
    bm = np.clip((n1 - 0.52) * 1.8, 0.0, 0.65)[:, :, None]
    col = col * (1.0 - bm) + bruise * bm
    vm = np.clip((n2 - 0.72) * 3.0, 0.0, 0.45)[:, :, None]
    col = col * (1.0 - vm) + vein * vm
    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = col
    return {
        "albedo": tex._image_from_rgba(f"{prefix}_Albedo", rgba, "sRGB"),
        "bump": tex._image_from_gray(f"{prefix}_Bump", np.clip(0.5 + 0.25 * (n2 - 0.5), 0.0, 1.0)),
    }


# ==============================================================================
# 1. BLIND HUNTSMAN (Слепой сторож с ружьём)
# ==============================================================================
def build_blind_hunter(out_dir):
    mu.clear_scene()
    col = mu.ensure_collection("Blind_Hunter")

    coat_mat = mats_lib.make_pbr_textured("Mat_Hunter_Coat", _make_tattered_fabric_textures("Hunter_Coat", (0.20, 0.19, 0.15), seed=811), roughness=0.84, bump_strength=0.16)
    band_mat = mats_lib.make_pbr_textured("Mat_Hunter_Bandage", _make_bandage_textures("Hunter_Bandage"), roughness=0.88, bump_strength=0.14)
    boot_mat = mats_lib.make_simple_pbr("Mat_Hunter_Boot", (0.10, 0.08, 0.06), roughness=0.72)
    jaw_mat = mats_lib.make_simple_pbr("Mat_Hunter_Jaw", (0.42, 0.22, 0.19), roughness=0.65)
    gun_wood = mats_lib.make_pbr_textured("Mat_Shotgun_Wood", tex.make_wood_textures("Shotgun_Wood", (0.20, 0.09, 0.045), seed=819, size=256), roughness=0.48)
    gun_steel = mats_lib.make_pbr_textured("Mat_Shotgun_Steel", tex.make_bare_metal_textures("Shotgun_Steel", (0.24, 0.26, 0.28), seed=820, size=256, rust_amount=0.35), bump_strength=0.10)

    arm = _create_armature(
        "BlindHunter_Rig",
        [
            ("Root", (0, 0, 0), (0, 0, 0.25), None, 0),
            ("Pelvis", (0, 0, 0.92), (0, 0, 1.05), "Root", 0),
            ("Spine", (0, 0, 1.05), (0, -0.02, 1.48), "Pelvis", 0),
            ("Head", (0, -0.03, 1.54), (0, -0.04, 1.88), "Spine", 0),
            ("Leg_L", (-0.14, 0, 0.92), (-0.15, 0, 0.48), "Pelvis", 0),
            ("Shin_L", (-0.15, 0, 0.48), (-0.15, 0, 0.06), "Leg_L", 0),
            ("Leg_R", (0.14, 0, 0.92), (0.15, 0, 0.48), "Pelvis", 0),
            ("Shin_R", (0.15, 0, 0.48), (0.15, 0, 0.06), "Leg_R", 0),
            ("Arm_L", (-0.27, 0.0, 1.44), (-0.28, -0.14, 1.18), "Spine", 0),
            ("Forearm_L", (-0.28, -0.14, 1.18), (-0.14, -0.44, 1.10), "Arm_L", 0),
            ("Arm_R", (0.27, 0.0, 1.44), (0.28, -0.10, 1.16), "Spine", 0),
            ("Forearm_R", (0.28, -0.10, 1.16), (0.10, -0.34, 1.12), "Arm_R", 0),
            ("Shotgun", (0.04, -0.30, 1.12), (0.02, -0.90, 1.06), "Spine", 0),
        ],
        col,
    )

    # Torso + tattered coat skirt + wide lapels
    bm_torso = mu.make_rounded_box(0.46, 0.28, 0.50, bevel=0.04, segments=2, center=(0.0, 0.0, 1.27))
    # Coat collar & lapels
    _merge_bm(bm_torso, mu.make_rounded_box(0.36, 0.24, 0.14, bevel=0.02, center=(0.0, 0.01, 1.50)))
    for sx in (-1.0, 1.0):
        lap = mu.make_rounded_box(0.11, 0.06, 0.34, bevel=0.01, center=(sx * 0.12, -0.15, 1.32))
        bmesh.ops.rotate(lap, cent=(sx * 0.12, -0.15, 1.32), matrix=Matrix.Rotation(sx * math.radians(-16.0), 3, "Y"), verts=lap.verts)
        _merge_bm(bm_torso, lap)
    _create_rigged_part("Hunter_Torso", bm_torso, coat_mat, col, arm, "Spine")

    # Tattered trench-coat skirt hanging from pelvis down to calves
    bm_skirt = mu.make_lathe_bmesh(
        [(0.28, 0.42), (0.25, 0.70), (0.23, 0.96), (0.19, 1.02), (0.19, 0.96), (0.22, 0.70), (0.25, 0.42)],
        segments=28,
        cap_bottom=False,
        cap_top=False,
    )
    bmesh.ops.scale(bm_skirt, vec=(1.05, 0.78, 1.0), verts=bm_skirt.verts)
    for v in bm_skirt.verts:
        if v.co.z < 0.52:
            ang = math.atan2(v.co.y, v.co.x)
            v.co.z += 0.08 * abs(math.sin(ang * 5.0))
    _create_rigged_part("Hunter_CoatSkirt", bm_skirt, coat_mat, col, arm, "Pelvis")

    # Bandaged head (completely blindfolded over eyes!) + exposed bloody jaw
    bm_head = bmesh.new()
    skull = bmesh.new()
    bmesh.ops.create_uvsphere(skull, u_segments=22, v_segments=16, radius=0.145)
    bmesh.ops.scale(skull, vec=(0.90, 1.0, 1.24), verts=skull.verts)
    bmesh.ops.translate(skull, vec=(0.0, -0.03, 1.72), verts=skull.verts)
    _merge_bm(bm_head, skull, 0)
    # Thick overlapping blindfold wraps over eyes
    for bz in (1.71, 1.76, 1.81):
        wrap = mu.make_lathe_bmesh([(0.142, bz - 0.024), (0.156, bz), (0.142, bz + 0.024)], segments=24, cap_bottom=False, cap_top=False)
        bmesh.ops.scale(wrap, vec=(0.92, 1.04, 1.0), verts=wrap.verts)
        bmesh.ops.translate(wrap, vec=(0.0, -0.03, 0.0), verts=wrap.verts)
        _merge_bm(bm_head, wrap, 0)
    # Lower face jaw (mat 1)
    jaw = mu.make_rounded_box(0.14, 0.14, 0.09, bevel=0.025, center=(0.0, -0.06, 1.61))
    _merge_bm(bm_head, jaw, 1)
    _create_rigged_part("Hunter_Head", bm_head, [band_mat, jaw_mat], col, arm, "Head")

    # Legs & Heavy Boots
    for side, sx in (("L", -0.145), ("R", 0.145)):
        bm_th = mu.make_tube_along_points([(sx, 0.0, 0.94), (sx, -0.01, 0.48)], [0.095, 0.080], segments=16)
        _create_rigged_part(f"Hunter_Thigh_{side}", bm_th, coat_mat, col, arm, f"Leg_{side}")

        bm_boot = mu.make_tube_along_points([(sx, -0.01, 0.48), (sx, -0.01, 0.06)], [0.075, 0.070], segments=16)
        _merge_bm(bm_boot, mu.make_rounded_box(0.13, 0.25, 0.10, bevel=0.02, center=(sx, -0.05, 0.05)))
        _create_rigged_part(f"Hunter_Boot_{side}", bm_boot, boot_mat, col, arm, f"Shin_{side}")

    # Arms + Bandaged Hands
    _create_rigged_part("Hunter_Arm_L", mu.make_tube_along_points([(-0.27, 0.0, 1.44), (-0.28, -0.14, 1.18)], [0.078, 0.066], 16), coat_mat, col, arm, "Arm_L")
    bm_fal = mu.make_tube_along_points([(-0.28, -0.14, 1.18), (-0.14, -0.42, 1.10)], [0.064, 0.055], 16)
    hand_l = bmesh.new()
    bmesh.ops.create_uvsphere(hand_l, u_segments=12, v_segments=10, radius=0.055)
    bmesh.ops.translate(hand_l, vec=(-0.05, -0.46, 1.09), verts=hand_l.verts)
    _merge_bm(bm_fal, hand_l, 1)
    _create_rigged_part("Hunter_Forearm_L", bm_fal, [coat_mat, band_mat], col, arm, "Forearm_L")

    _create_rigged_part("Hunter_Arm_R", mu.make_tube_along_points([(0.27, 0.0, 1.44), (0.28, -0.10, 1.16)], [0.078, 0.066], 16), coat_mat, col, arm, "Arm_R")
    bm_far = mu.make_tube_along_points([(0.28, -0.10, 1.16), (0.10, -0.32, 1.12)], [0.064, 0.055], 16)
    hand_r = bmesh.new()
    bmesh.ops.create_uvsphere(hand_r, u_segments=12, v_segments=10, radius=0.055)
    bmesh.ops.translate(hand_r, vec=(0.06, -0.34, 1.12), verts=hand_r.verts)
    _merge_bm(bm_far, hand_r, 1)
    _create_rigged_part("Hunter_Forearm_R", bm_far, [coat_mat, band_mat], col, arm, "Forearm_R")

    # Double-Barreled Shotgun (held across front toward -Y)
    bm_gun = bmesh.new()
    # Wooden stock & forend (mat 0)
    stock = mu.make_rounded_box(0.055, 0.34, 0.11, bevel=0.01, center=(0.08, -0.18, 1.12))
    bmesh.ops.rotate(stock, cent=(0.08, -0.18, 1.12), matrix=Matrix.Rotation(math.radians(8.0), 3, "Z"), verts=stock.verts)
    _merge_bm(bm_gun, stock, 0)
    _merge_bm(bm_gun, mu.make_rounded_box(0.062, 0.24, 0.055, bevel=0.01, center=(0.02, -0.50, 1.08)), 0)
    # Receiver + Twin Barrels (mat 1)
    _merge_bm(bm_gun, mu.make_rounded_box(0.066, 0.16, 0.075, bevel=0.008, center=(0.05, -0.34, 1.11)), 1)
    for bx in (-0.018, 0.018):
        _merge_bm(bm_gun, mu.make_tube_along_points([(0.03 + bx, -0.38, 1.11), (-0.02 + bx, -0.92, 1.05)], 0.017, 14), 1)
    _create_rigged_part("Hunter_Shotgun", bm_gun, [gun_wood, gun_steel], col, arm, "Shotgun")

    # Animations: idle, walk, search, attack, stun
    anims = {
        "idle": (40, True, {
            1: {"Spine": ((0, 0, 0), (2, 0, 0)), "Head": ((0, 0, 0), (0, -6, 0))},
            20: {"Spine": ((0, 0, 0), (5, 0, 0)), "Head": ((0, 0, 0), (-3, 7, 0))},
            40: {"Spine": ((0, 0, 0), (2, 0, 0)), "Head": ((0, 0, 0), (0, -6, 0))},
        }),
        "walk": (28, True, {
            1: {"Pelvis": ((0, 0, 0.02), (0, 0, 0)), "Spine": ((0, 0, 0), (6, 4, 0)), "Leg_L": ((0, 0, 0), (24, 0, 0)), "Shin_L": ((0, 0, 0), (-15, 0, 0)), "Leg_R": ((0, 0, 0), (-22, 0, 0)), "Shin_R": ((0, 0, 0), (-8, 0, 0))},
            14: {"Pelvis": ((0, 0, -0.02), (0, 0, 0)), "Spine": ((0, 0, 0), (6, -4, 0)), "Leg_L": ((0, 0, 0), (-22, 0, 0)), "Shin_L": ((0, 0, 0), (-8, 0, 0)), "Leg_R": ((0, 0, 0), (24, 0, 0)), "Shin_R": ((0, 0, 0), (-15, 0, 0))},
            28: {"Pelvis": ((0, 0, 0.02), (0, 0, 0)), "Spine": ((0, 0, 0), (6, 4, 0)), "Leg_L": ((0, 0, 0), (24, 0, 0)), "Shin_L": ((0, 0, 0), (-15, 0, 0)), "Leg_R": ((0, 0, 0), (-22, 0, 0)), "Shin_R": ((0, 0, 0), (-8, 0, 0))},
        }),
        "search": (44, True, {
            1: {"Spine": ((0, 0, 0), (8, 0, 0)), "Head": ((0, 0, 0), (-6, -28, 6)), "Shotgun": ((0, 0, 0.04), (8, 0, 0))},
            22: {"Spine": ((0, 0, 0), (8, 0, 0)), "Head": ((0, 0, 0), (-6, 28, -6)), "Shotgun": ((0, 0, 0.04), (8, 0, 0))},
            44: {"Spine": ((0, 0, 0), (8, 0, 0)), "Head": ((0, 0, 0), (-6, -28, 6)), "Shotgun": ((0, 0, 0.04), (8, 0, 0))},
        }),
        "attack": (24, False, {
            1: {"Spine": ((0, 0, 0), (0, 0, 0)), "Shotgun": ((0, 0, 0.05), (12, 0, 0))},
            8: {"Spine": ((0, 0, 0), (-8, 0, 0)), "Shotgun": ((0, -0.05, 0.22), (22, 0, 0)), "Arm_L": ((0, 0, 0), (22, 0, 0)), "Arm_R": ((0, 0, 0), (22, 0, 0))},
            14: {"Spine": ((0, 0, 0), (-18, 0, 0)), "Shotgun": ((0, 0.08, 0.26), (34, 0, 0)), "Arm_L": ((0, 0, 0), (30, 0, 0)), "Arm_R": ((0, 0, 0), (30, 0, 0))},
            24: {"Spine": ((0, 0, 0), (0, 0, 0)), "Shotgun": ((0, 0, 0.05), (12, 0, 0))},
        }),
        "stun": (30, False, {
            1: {"Pelvis": ((0, 0, 0), (0, 0, 0)), "Spine": ((0, 0, 0), (0, 0, 0))},
            12: {"Pelvis": ((0, 0, -0.58), (72, 0, 12)), "Spine": ((0, 0, 0), (25, 0, 0)), "Head": ((0, 0, 0), (20, 15, 0)), "Leg_L": ((0, 0, 0), (-45, 0, 0)), "Leg_R": ((0, 0, 0), (-35, 0, 0))},
            30: {"Pelvis": ((0, 0, -0.62), (76, 0, 14)), "Spine": ((0, 0, 0), (28, 0, 0)), "Head": ((0, 0, 0), (22, 18, 0)), "Leg_L": ((0, 0, 0), (-45, 0, 0)), "Leg_R": ((0, 0, 0), (-35, 0, 0))},
        }),
    }
    _bake_nla_animations(arm, anims)
    _export_rigged_asset(os.path.join(out_dir, "blind_hunter.blend"), os.path.join(out_dir, "blind_hunter.glb"))


# ==============================================================================
# 2. ROBE SHADOW (Тень в балахоне)
# ==============================================================================
def build_robe_shadow(out_dir):
    mu.clear_scene()
    col = mu.ensure_collection("Robe_Shadow")

    robe_mat = mats_lib.make_pbr_textured("Mat_Shadow_Robe", _make_tattered_fabric_textures("Shadow_Robe", (0.07, 0.075, 0.085), seed=831, grime=0.35), roughness=0.88, bump_strength=0.18)
    void_mat = mats_lib.make_simple_pbr("Mat_Shadow_Void", (0.01, 0.01, 0.012), roughness=0.95)
    claw_mat = mats_lib.make_simple_pbr("Mat_Shadow_Claws", (0.14, 0.14, 0.15), roughness=0.45, metallic=0.25)

    arm = _create_armature(
        "RobeShadow_Rig",
        [
            ("Root", (0, 0, 0), (0, 0, 0.25), None, 0),
            ("Pelvis", (0, 0, 1.05), (0, 0, 1.25), "Root", 0),
            ("Spine", (0, 0, 1.25), (0, -0.02, 1.78), "Pelvis", 0),
            ("Head", (0, -0.04, 1.82), (0, -0.08, 2.26), "Spine", 0),
            ("Arm_L", (-0.26, 0.0, 1.72), (-0.30, -0.08, 1.32), "Spine", 0),
            ("Forearm_L", (-0.30, -0.08, 1.32), (-0.32, -0.22, 0.96), "Arm_L", 0),
            ("Arm_R", (0.26, 0.0, 1.72), (0.30, -0.08, 1.32), "Spine", 0),
            ("Forearm_R", (0.30, -0.08, 1.32), (0.32, -0.22, 0.96), "Arm_R", 0),
        ],
        col,
    )

    # Lower tattered flaring robe (Z = 0.04 .. 1.28)
    bm_skirt = mu.make_lathe_bmesh(
        [(0.48, 0.03), (0.36, 0.35), (0.22, 0.72), (0.16, 1.06), (0.18, 1.28), (0.15, 1.28), (0.14, 1.04), (0.20, 0.70), (0.43, 0.03)],
        segments=36,
        cap_bottom=False,
        cap_top=False,
    )
    for v in bm_skirt.verts:
        if v.co.z < 0.35:
            ang = math.atan2(v.co.y, v.co.x)
            jagged = 0.14 * abs(math.sin(ang * 7.0)) + 0.08 * math.cos(ang * 11.0)
            v.co.z += jagged * (1.0 - v.co.z / 0.35)
    _create_rigged_part("Shadow_Skirt", bm_skirt, robe_mat, col, arm, "Pelvis")

    # Gaunt torso & tattered shoulder mantle
    bm_chest = mu.make_lathe_bmesh(
        [(0.17, 1.24), (0.22, 1.56), (0.27, 1.74), (0.20, 1.82), (0.12, 1.84)],
        segments=24,
        cap_bottom=True,
        cap_top=True,
    )
    bmesh.ops.scale(bm_chest, vec=(1.05, 0.65, 1.0), verts=bm_chest.verts)
    # Jagged shoulder shawl
    shawl = mu.make_lathe_bmesh([(0.34, 1.48), (0.29, 1.66), (0.24, 1.78), (0.14, 1.82)], segments=28, cap_bottom=False, cap_top=False)
    bmesh.ops.scale(shawl, vec=(1.08, 0.70, 1.0), verts=shawl.verts)
    for v in shawl.verts:
        if v.co.z < 1.62:
            ang = math.atan2(v.co.y, v.co.x)
            v.co.z += 0.09 * abs(math.cos(ang * 6.0))
    _merge_bm(bm_chest, shawl, 0)
    _create_rigged_part("Shadow_Chest", bm_chest, robe_mat, col, arm, "Spine")

    # Pointed Hood + Pitch-Black Void Face
    bm_hood = bmesh.new()
    # Hood outer shell
    hood_pts = [(0.0, 0.0, 1.82), (0.0, 0.02, 2.04), (0.0, 0.08, 2.24), (0.0, 0.16, 2.28)]
    hood = mu.make_tube_along_points(hood_pts, [0.16, 0.17, 0.10, 0.02], segments=20, cap_ends=True)
    bmesh.ops.scale(hood, vec=(0.88, 1.25, 1.0), verts=hood.verts)
    _merge_bm(bm_hood, hood, 0)
    # Inner dark face void
    void_sph = bmesh.new()
    bmesh.ops.create_uvsphere(void_sph, u_segments=16, v_segments=12, radius=0.11)
    bmesh.ops.scale(void_sph, vec=(0.82, 0.90, 1.25), verts=void_sph.verts)
    bmesh.ops.translate(void_sph, vec=(0.0, -0.04, 1.98), verts=void_sph.verts)
    _merge_bm(bm_hood, void_sph, 1)
    _create_rigged_part("Shadow_Hood", bm_hood, [robe_mat, void_mat], col, arm, "Head")

    # Thin tattered arms + long sharp claws
    for side, sx in (("L", -1.0), ("R", 1.0)):
        bm_arm = mu.make_tube_along_points([(sx * 0.25, 0.0, 1.72), (sx * 0.30, -0.08, 1.32)], [0.055, 0.045], 12)
        _create_rigged_part(f"Shadow_Arm_{side}", bm_arm, robe_mat, col, arm, f"Arm_{side}")

        bm_fa = mu.make_tube_along_points([(sx * 0.30, -0.08, 1.32), (sx * 0.32, -0.22, 0.96)], [0.044, 0.032], 12)
        # 4 elongated claws per hand
        for c_off in (-0.022, -0.008, 0.008, 0.022):
            cl = mu.make_tube_along_points(
                [(sx * 0.32 + c_off, -0.22, 0.96), (sx * 0.31 + c_off, -0.28, 0.80)],
                [0.009, 0.002],
                8,
            )
            _merge_bm(bm_fa, cl, 1)
        _create_rigged_part(f"Shadow_Forearm_{side}", bm_fa, [robe_mat, claw_mat], col, arm, f"Forearm_{side}")

    # Animations: idle, walk, search (deep peek-under-furniture crouch!), attack, stun
    anims = {
        "idle": (48, True, {
            1: {"Pelvis": ((0, 0, 0.0), (0, 0, 0)), "Spine": ((0, 0, 0), (4, 0, 0)), "Arm_L": ((0, 0, 0), (8, 0, 4)), "Arm_R": ((0, 0, 0), (8, 0, -4))},
            24: {"Pelvis": ((0, 0, 0.05), (0, 0, 0)), "Spine": ((0, 0, 0), (9, 0, 0)), "Arm_L": ((0, 0, 0), (14, 0, 8)), "Arm_R": ((0, 0, 0), (14, 0, -8))},
            48: {"Pelvis": ((0, 0, 0.0), (0, 0, 0)), "Spine": ((0, 0, 0), (4, 0, 0)), "Arm_L": ((0, 0, 0), (8, 0, 4)), "Arm_R": ((0, 0, 0), (8, 0, -4))},
        }),
        "walk": (32, True, {
            1: {"Pelvis": ((0, 0, 0.04), (6, 0, 2)), "Spine": ((0, 0, 0), (12, 4, 0)), "Arm_L": ((0, 0, 0), (20, 0, 5)), "Arm_R": ((0, 0, 0), (12, 0, -5))},
            16: {"Pelvis": ((0, 0, 0.08), (6, 0, -2)), "Spine": ((0, 0, 0), (12, -4, 0)), "Arm_L": ((0, 0, 0), (12, 0, 5)), "Arm_R": ((0, 0, 0), (20, 0, -5))},
            32: {"Pelvis": ((0, 0, 0.04), (6, 0, 2)), "Spine": ((0, 0, 0), (12, 4, 0)), "Arm_L": ((0, 0, 0), (20, 0, 5)), "Arm_R": ((0, 0, 0), (12, 0, -5))},
        }),
        "search": (48, True, {
            # Deep bend down to peek under tables & beds!
            1: {"Pelvis": ((0, 0, -0.58), (18, 0, 0)), "Spine": ((0, 0, 0), (62, -16, 0)), "Head": ((0, 0, 0), (-32, -18, 0)), "Arm_L": ((0, 0, 0), (-20, 0, 12)), "Arm_R": ((0, 0, 0), (-20, 0, -12))},
            24: {"Pelvis": ((0, 0, -0.60), (18, 0, 0)), "Spine": ((0, 0, 0), (64, 18, 0)), "Head": ((0, 0, 0), (-34, 18, 0)), "Arm_L": ((0, 0, 0), (-20, 0, 12)), "Arm_R": ((0, 0, 0), (-20, 0, -12))},
            48: {"Pelvis": ((0, 0, -0.58), (18, 0, 0)), "Spine": ((0, 0, 0), (62, -16, 0)), "Head": ((0, 0, 0), (-32, -18, 0)), "Arm_L": ((0, 0, 0), (-20, 0, 12)), "Arm_R": ((0, 0, 0), (-20, 0, -12))},
        }),
        "attack": (24, False, {
            1: {"Spine": ((0, 0, 0), (-8, 0, 0)), "Arm_L": ((0, 0, 0), (35, 0, 22)), "Arm_R": ((0, 0, 0), (35, 0, -22))},
            10: {"Spine": ((0, 0, 0), (26, 0, 0)), "Arm_L": ((0, 0, 0), (88, -12, -10)), "Arm_R": ((0, 0, 0), (88, 12, 10)), "Forearm_L": ((0, 0, 0), (25, 0, 0)), "Forearm_R": ((0, 0, 0), (25, 0, 0))},
            24: {"Spine": ((0, 0, 0), (4, 0, 0)), "Arm_L": ((0, 0, 0), (12, 0, 5)), "Arm_R": ((0, 0, 0), (12, 0, -5))},
        }),
        "stun": (30, False, {
            1: {"Pelvis": ((0, 0, 0), (0, 0, 0))},
            14: {"Pelvis": ((0, 0, -0.85), (78, 0, 18)), "Spine": ((0, 0, 0), (30, 0, 0)), "Arm_L": ((0, 0, 0), (45, 0, 28)), "Arm_R": ((0, 0, 0), (30, 0, -25))},
            30: {"Pelvis": ((0, 0, -0.88), (82, 0, 20)), "Spine": ((0, 0, 0), (32, 0, 0)), "Arm_L": ((0, 0, 0), (45, 0, 28)), "Arm_R": ((0, 0, 0), (30, 0, -25))},
        }),
    }
    _bake_nla_animations(arm, anims)
    _export_rigged_asset(os.path.join(out_dir, "robe_shadow.blend"), os.path.join(out_dir, "robe_shadow.glb"))


# ==============================================================================
# 3. FLOATING HEAD (Парящая голова)
# ==============================================================================
def build_floating_head(out_dir):
    mu.clear_scene()
    col = mu.ensure_collection("Floating_Head")

    skin_mat = mats_lib.make_pbr_textured("Mat_Head_Skin", _make_zombie_skin_texture("Head_Skin"), roughness=0.58, bump_strength=0.18)
    hair_mat = mats_lib.make_simple_pbr("Mat_Head_Hair", (0.10, 0.09, 0.085), roughness=0.92)
    socket_mat = mats_lib.make_simple_pbr("Mat_Head_Mouth", (0.08, 0.02, 0.02), roughness=0.45)
    sclera_mat = mats_lib.make_simple_pbr("Mat_Head_Eye", (0.94, 0.90, 0.85), roughness=0.12, coat_weight=0.8)
    pupil_mat = mats_lib.make_simple_pbr("Mat_Head_Pupil", (0.03, 0.03, 0.03), roughness=0.08)
    tooth_mat = mats_lib.make_simple_pbr("Mat_Head_Teeth", (0.86, 0.80, 0.64), roughness=0.30, coat_weight=0.4)

    arm = _create_armature(
        "FloatingHead_Rig",
        [
            ("Root", (0, 0, 0), (0, 0, 0.4), None, 0),
            ("Head_Main", (0, 0, 1.05), (0, 0, 1.65), "Root", 0),
            ("Jaw", (0, 0.04, 1.06), (0, -0.22, 0.96), "Head_Main", 0),
        ],
        col,
    )

    # Upper skull / cranium / brow / nose / ears / upper teeth
    bm_skull = bmesh.new()
    cran = bmesh.new()
    bmesh.ops.create_uvsphere(cran, u_segments=28, v_segments=20, radius=0.28)
    bmesh.ops.scale(cran, vec=(0.86, 0.98, 1.18), verts=cran.verts)
    bmesh.ops.translate(cran, vec=(0.0, 0.02, 1.32), verts=cran.verts)
    _merge_bm(bm_skull, cran, 0)

    # Brow ridge & gaunt cheekbones
    _merge_bm(bm_skull, mu.make_rounded_box(0.36, 0.14, 0.08, bevel=0.03, center=(0.0, -0.22, 1.40)), 0)
    # Crooked protruding nose
    _merge_bm(bm_skull, mu.make_rounded_box(0.085, 0.14, 0.13, bevel=0.025, center=(0.0, -0.27, 1.26)), 0)
    # Ears
    for sx in (-1.0, 1.0):
        ear = mu.make_rounded_box(0.055, 0.09, 0.14, bevel=0.02, center=(sx * 0.25, 0.04, 1.28))
        _merge_bm(bm_skull, ear, 0)
    # Dark eye sockets & mouth cavity
    for sx in (-1.0, 1.0):
        soc = bmesh.new()
        bmesh.ops.create_uvsphere(soc, u_segments=14, v_segments=10, radius=0.075)
        bmesh.ops.scale(soc, vec=(1.0, 0.5, 1.0), verts=soc.verts)
        bmesh.ops.translate(soc, vec=(sx * 0.105, -0.225, 1.33), verts=soc.verts)
        _merge_bm(bm_skull, soc, 2)
    mouth_cav = mu.make_rounded_box(0.24, 0.18, 0.16, bevel=0.02, center=(0.0, -0.17, 1.11))
    _merge_bm(bm_skull, mouth_cav, 2)

    # Hair cap stubble on top/back
    hair = bmesh.new()
    bmesh.ops.create_uvsphere(hair, u_segments=22, v_segments=14, radius=0.285)
    bmesh.ops.scale(hair, vec=(0.86, 0.96, 1.05), verts=hair.verts)
    bmesh.ops.translate(hair, vec=(0.0, 0.05, 1.37), verts=hair.verts)
    _merge_bm(bm_skull, hair, 1)

    # Huge bulging staring eyeballs
    for sx in (-1.0, 1.0):
        eb = bmesh.new()
        bmesh.ops.create_uvsphere(eb, u_segments=18, v_segments=14, radius=0.062)
        bmesh.ops.translate(eb, vec=(sx * 0.105, -0.255, 1.33), verts=eb.verts)
        _merge_bm(bm_skull, eb, 3)
        pup = bmesh.new()
        bmesh.ops.create_uvsphere(pup, u_segments=14, v_segments=10, radius=0.022)
        bmesh.ops.scale(pup, vec=(1.0, 0.45, 1.0), verts=pup.verts)
        bmesh.ops.translate(pup, vec=(sx * 0.105, -0.310, 1.33), verts=pup.verts)
        _merge_bm(bm_skull, pup, 4)

    # Upper row of grinning teeth
    for i in range(-4, 5):
        ang = i * 0.18
        tx = math.sin(ang) * 0.135
        ty = -0.17 - math.cos(ang) * 0.10
        tooth = mu.make_rounded_box(0.026, 0.024, 0.048, bevel=0.004, center=(tx, ty, 1.15))
        _merge_bm(bm_skull, tooth, 5)

    _create_rigged_part("Head_Cranium", bm_skull, [skin_mat, hair_mat, socket_mat, sclera_mat, pupil_mat, tooth_mat], col, arm, "Head_Main")

    # Separate Hinged Lower Jaw with lower teeth (so it opens wide & bites!)
    bm_jaw = mu.make_rounded_box(0.32, 0.28, 0.12, bevel=0.035, center=(0.0, -0.10, 1.02))
    _merge_bm(bm_jaw, mu.make_rounded_box(0.24, 0.16, 0.06, bevel=0.015, center=(0.0, -0.15, 1.08)), 1)
    for i in range(-4, 5):
        ang = i * 0.18
        tx = math.sin(ang) * 0.130
        ty = -0.16 - math.cos(ang) * 0.095
        tooth = mu.make_rounded_box(0.024, 0.022, 0.046, bevel=0.004, center=(tx, ty, 1.09))
        _merge_bm(bm_jaw, tooth, 2)
    _create_rigged_part("Head_Jaw", bm_jaw, [skin_mat, socket_mat, tooth_mat], col, arm, "Jaw")

    anims = {
        "idle": (40, True, {
            1: {"Head_Main": ((0, 0, 0.0), (0, 0, -4)), "Jaw": ((0, 0, 0), (-12, 0, 0))},
            20: {"Head_Main": ((0, 0, 0.14), (4, 0, 4)), "Jaw": ((0, 0, 0), (-22, 0, 0))},
            40: {"Head_Main": ((0, 0, 0.0), (0, 0, -4)), "Jaw": ((0, 0, 0), (-12, 0, 0))},
        }),
        "walk": (24, True, {
            1: {"Head_Main": ((0, 0, 0.06), (10, -5, 0)), "Jaw": ((0, 0, 0), (-25, 0, 0))},
            12: {"Head_Main": ((0, 0, 0.18), (14, 5, 0)), "Jaw": ((0, 0, 0), (-36, 0, 0))},
            24: {"Head_Main": ((0, 0, 0.06), (10, -5, 0)), "Jaw": ((0, 0, 0), (-25, 0, 0))},
        }),
        "search": (40, True, {
            1: {"Head_Main": ((0, 0, 0.08), (0, -35, 8)), "Jaw": ((0, 0, 0), (-16, 0, 0))},
            20: {"Head_Main": ((0, 0, 0.14), (0, 35, -8)), "Jaw": ((0, 0, 0), (-28, 0, 0))},
            40: {"Head_Main": ((0, 0, 0.08), (0, -35, 8)), "Jaw": ((0, 0, 0), (-16, 0, 0))},
        }),
        "attack": (20, False, {
            1: {"Head_Main": ((0, 0, 0.1), (-10, 0, 0)), "Jaw": ((0, 0, 0), (-48, 0, 0))},
            9: {"Head_Main": ((0, -0.25, 0.12), (16, 0, 0)), "Jaw": ((0, 0, 0), (4, 0, 0))},
            20: {"Head_Main": ((0, 0, 0.08), (0, 0, 0)), "Jaw": ((0, 0, 0), (-16, 0, 0))},
        }),
        "stun": (28, False, {
            1: {"Head_Main": ((0, 0, 0), (0, 0, 0))},
            12: {"Head_Main": ((0, 0, -0.82), (45, 25, 95)), "Jaw": ((0, 0, 0), (-35, 0, 0))},
            28: {"Head_Main": ((0, 0, -0.86), (48, 28, 102)), "Jaw": ((0, 0, 0), (-35, 0, 0))},
        }),
    }
    _bake_nla_animations(arm, anims)
    _export_rigged_asset(os.path.join(out_dir, "floating_head.blend"), os.path.join(out_dir, "floating_head.glb"))


# ==============================================================================
# 4. CLOCKWORK TRAP DUCK (Заводная утка-ловушка)
# ==============================================================================
def build_trap_duck(out_dir):
    mu.clear_scene()
    col = mu.ensure_collection("Trap_Duck")

    gold_tex = tex.make_bare_metal_textures("Duck_Gold", (0.82, 0.62, 0.14), seed=877, size=512, rust_amount=0.22)
    gold_mat = mats_lib.make_pbr_textured("Mat_Duck_Gold", gold_tex, metallic=0.82, bump_strength=0.10)
    beak_mat = mats_lib.make_simple_pbr("Mat_Duck_Beak", (0.52, 0.24, 0.10), metallic=0.35, roughness=0.42)
    eye_mat = mats_lib.make_simple_pbr("Mat_Duck_Eye", (0.03, 0.03, 0.035), roughness=0.08, coat_weight=0.9)
    key_mat = mats_lib.make_pbr_textured("Mat_Duck_Key", tex.make_bare_metal_textures("Duck_Key", (0.48, 0.50, 0.54), seed=879, size=256, rust_amount=0.25), bump_strength=0.08)
    tooth_mat = mats_lib.make_simple_pbr("Mat_Duck_Teeth", (0.90, 0.90, 0.92), metallic=0.75, roughness=0.20)
    mouth_mat = mats_lib.make_simple_pbr("Mat_Duck_Mouth", (0.28, 0.04, 0.04), roughness=0.50)

    arm = _create_armature(
        "TrapDuck_Rig",
        [
            ("Root", (0, 0, 0), (0, 0, 0.10), None, 0),
            ("Body", (0, 0.02, 0.14), (0, 0.02, 0.30), "Root", 0),
            ("Head", (0, -0.09, 0.30), (0, -0.10, 0.48), "Body", 0),
            ("Beak_Top", (0, -0.16, 0.365), (0, -0.28, 0.365), "Head", 0),
            ("Beak_Bot", (0, -0.16, 0.345), (0, -0.28, 0.345), "Head", 0),
            ("WindKey", (0, 0.15, 0.24), (0, 0.28, 0.30), "Body", 0),
            ("Leg_L", (-0.065, 0.0, 0.12), (-0.065, 0.0, 0.01), "Root", 0),
            ("Leg_R", (0.065, 0.0, 0.12), (0.065, 0.0, 0.01), "Root", 0),
        ],
        col,
    )

    # Faceted plump duck body + upturned tail
    bm_body = bmesh.new()
    bmesh.ops.create_icosphere(bm_body, subdivisions=2, radius=0.145)
    bmesh.ops.scale(bm_body, vec=(0.88, 1.24, 0.88), verts=bm_body.verts)
    bmesh.ops.translate(bm_body, vec=(0.0, 0.02, 0.20), verts=bm_body.verts)
    tail = bmesh.new()
    bmesh.ops.create_cone(tail, cap_ends=True, cap_tris=False, segments=8, radius1=0.06, radius2=0.01, depth=0.12)
    bmesh.ops.rotate(tail, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-52.0), 3, "X"), verts=tail.verts)
    bmesh.ops.translate(tail, vec=(0.0, 0.17, 0.26), verts=tail.verts)
    _merge_bm(bm_body, tail, 0)
    _create_rigged_part("Duck_Body", bm_body, gold_mat, col, arm, "Body", smooth=False)

    # Faceted spherical head + glossy black eyes
    bm_head = bmesh.new()
    hs = bmesh.new()
    bmesh.ops.create_icosphere(hs, subdivisions=2, radius=0.105)
    bmesh.ops.translate(hs, vec=(0.0, -0.09, 0.37), verts=hs.verts)
    _merge_bm(bm_head, hs, 0)
    for sx in (-1.0, 1.0):
        eb = bmesh.new()
        bmesh.ops.create_uvsphere(eb, u_segments=14, v_segments=10, radius=0.022)
        bmesh.ops.translate(eb, vec=(sx * 0.072, -0.155, 0.405), verts=eb.verts)
        _merge_bm(bm_head, eb, 1)
    # Mouth throat red disc
    thr = mu.make_rounded_box(0.08, 0.04, 0.06, bevel=0.01, center=(0.0, -0.17, 0.355))
    _merge_bm(bm_head, thr, 2)
    _create_rigged_part("Duck_Head", bm_head, [gold_mat, eye_mat, mouth_mat], col, arm, "Head", smooth=False)

    # Upper Beak with razor teeth pointing down
    bm_bt = mu.make_rounded_box(0.092, 0.12, 0.028, bevel=0.008, center=(0.0, -0.22, 0.372))
    for i in range(-3, 4):
        tx = i * 0.013
        for ty in (-0.19, -0.23, -0.265):
            if abs(i) == 3 or ty < -0.20:
                tc = bmesh.new()
                bmesh.ops.create_cone(tc, cap_ends=True, cap_tris=False, segments=6, radius1=0.0055, radius2=0.0005, depth=0.028)
                bmesh.ops.rotate(tc, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi, 3, "X"), verts=tc.verts)
                bmesh.ops.translate(tc, vec=(tx, ty, 0.348), verts=tc.verts)
                _merge_bm(bm_bt, tc, 1)
    _create_rigged_part("Duck_Beak_Top", bm_bt, [beak_mat, tooth_mat], col, arm, "Beak_Top", smooth=False)

    # Lower Beak with razor teeth pointing up
    bm_bb = mu.make_rounded_box(0.086, 0.115, 0.024, bevel=0.008, center=(0.0, -0.215, 0.342))
    for i in range(-3, 4):
        tx = i * 0.012
        for ty in (-0.19, -0.23, -0.260):
            if abs(i) == 3 or ty < -0.20:
                tc = bmesh.new()
                bmesh.ops.create_cone(tc, cap_ends=True, cap_tris=False, segments=6, radius1=0.0055, radius2=0.0005, depth=0.028)
                bmesh.ops.translate(tc, vec=(tx, ty, 0.366), verts=tc.verts)
                _merge_bm(bm_bb, tc, 1)
    _create_rigged_part("Duck_Beak_Bot", bm_bb, [beak_mat, tooth_mat], col, arm, "Beak_Bot", smooth=False)

    # Wind-up steel key on back
    bm_key = mu.make_tube_along_points([(0.0, 0.13, 0.23), (0.0, 0.26, 0.29)], 0.010, 12)
    for kz in (0.26, 0.32):
        ring = mu.make_tube_along_points(
            [(math.cos(2.0 * math.pi * k / 16) * 0.032, 0.26 + math.sin(2.0 * math.pi * k / 16) * 0.016, kz + math.sin(2.0 * math.pi * k / 16) * 0.028) for k in range(17)],
            0.008,
            8,
            cap_ends=False,
        )
        _merge_bm(bm_key, ring, 0)
    _create_rigged_part("Duck_WindKey", bm_key, key_mat, col, arm, "WindKey")

    # Webbed feet
    for side, sx in (("L", -0.065), ("R", 0.065)):
        bm_leg = mu.make_tube_along_points([(sx, 0.0, 0.12), (sx, 0.0, 0.015)], 0.014, 10)
        _merge_bm(bm_leg, mu.make_rounded_box(0.065, 0.095, 0.016, bevel=0.004, center=(sx, -0.025, 0.008)))
        _create_rigged_part(f"Duck_Leg_{side}", bm_leg, beak_mat, col, arm, f"Leg_{side}", smooth=False)

    # Animations: idle (innocent closed beak!), walk (hops + jaw snapping + key spinning), search, attack, stun
    anims = {
        "idle": (20, True, {
            1: {"Beak_Top": ((0, 0, 0), (0, 0, 0)), "Beak_Bot": ((0, 0, 0), (0, 0, 0))},
            20: {"Beak_Top": ((0, 0, 0), (0, 0, 0)), "Beak_Bot": ((0, 0, 0), (0, 0, 0))},
        }),
        "walk": (16, True, {
            1: {"Body": ((0, 0, 0.04), (8, 0, 0)), "Beak_Top": ((0, 0, 0), (24, 0, 0)), "Beak_Bot": ((0, 0, 0), (-34, 0, 0)), "WindKey": ((0, 0, 0), (0, 0, 0)), "Leg_L": ((0, 0, 0), (25, 0, 0)), "Leg_R": ((0, 0, 0), (-25, 0, 0))},
            8: {"Body": ((0, 0, 0.12), (-6, 0, 0)), "Beak_Top": ((0, 0, 0), (6, 0, 0)), "Beak_Bot": ((0, 0, 0), (-10, 0, 0)), "WindKey": ((0, 0, 0), (0, 180, 0)), "Leg_L": ((0, 0, 0), (-25, 0, 0)), "Leg_R": ((0, 0, 0), (25, 0, 0))},
            16: {"Body": ((0, 0, 0.04), (8, 0, 0)), "Beak_Top": ((0, 0, 0), (24, 0, 0)), "Beak_Bot": ((0, 0, 0), (-34, 0, 0)), "WindKey": ((0, 0, 0), (0, 359, 0)), "Leg_L": ((0, 0, 0), (25, 0, 0)), "Leg_R": ((0, 0, 0), (-25, 0, 0))},
        }),
        "search": (28, True, {
            1: {"Head": ((0, 0, 0), (0, -32, 8)), "Beak_Top": ((0, 0, 0), (14, 0, 0)), "Beak_Bot": ((0, 0, 0), (-20, 0, 0))},
            14: {"Head": ((0, 0, 0), (0, 32, -8)), "Beak_Top": ((0, 0, 0), (20, 0, 0)), "Beak_Bot": ((0, 0, 0), (-28, 0, 0)), "WindKey": ((0, 0, 0), (0, 180, 0))},
            28: {"Head": ((0, 0, 0), (0, -32, 8)), "Beak_Top": ((0, 0, 0), (14, 0, 0)), "Beak_Bot": ((0, 0, 0), (-20, 0, 0)), "WindKey": ((0, 0, 0), (0, 359, 0))},
        }),
        "attack": (18, False, {
            1: {"Body": ((0, 0, 0.16), (-18, 0, 0)), "Beak_Top": ((0, 0, 0), (34, 0, 0)), "Beak_Bot": ((0, 0, 0), (-45, 0, 0))},
            9: {"Body": ((0, -0.06, 0.04), (18, 0, 0)), "Beak_Top": ((0, 0, 0), (2, 0, 0)), "Beak_Bot": ((0, 0, 0), (-4, 0, 0)), "WindKey": ((0, 0, 0), (0, 180, 0))},
            18: {"Body": ((0, 0, 0.02), (0, 0, 0)), "Beak_Top": ((0, 0, 0), (22, 0, 0)), "Beak_Bot": ((0, 0, 0), (-30, 0, 0)), "WindKey": ((0, 0, 0), (0, 359, 0))},
        }),
        "stun": (24, False, {
            1: {"Body": ((0, 0, 0), (0, 0, 0))},
            10: {"Body": ((0, 0, -0.04), (0, 0, 88)), "Beak_Top": ((0, 0, 0), (18, 0, 0)), "Beak_Bot": ((0, 0, 0), (-24, 0, 0))},
            24: {"Body": ((0, 0, -0.04), (0, 0, 92)), "Beak_Top": ((0, 0, 0), (18, 0, 0)), "Beak_Bot": ((0, 0, 0), (-24, 0, 0))},
        }),
    }
    _bake_nla_animations(arm, anims)
    _export_rigged_asset(os.path.join(out_dir, "trap_duck.blend"), os.path.join(out_dir, "trap_duck.glb"))


# ==============================================================================
# 5. MONSTER ENERGY ORB ($3000 Fragile Loot Sphere)
# ==============================================================================
def build_energy_orb(out_dir):
    mu.clear_scene()
    col = mu.ensure_collection("Energy_Orb")
    core_mat = mats_lib.make_simple_pbr(
        "Mat_Orb_Core", (0.28, 0.92, 1.0), roughness=0.08, emission=(0.20, 0.88, 1.0), emission_strength=4.5
    )
    cage_mat = mats_lib.make_simple_pbr("Mat_Orb_Cage", (0.18, 0.20, 0.24), metallic=0.88, roughness=0.32)

    bm_core = bmesh.new()
    bmesh.ops.create_icosphere(bm_core, subdivisions=2, radius=0.14)
    bmesh.ops.translate(bm_core, vec=(0.0, 0.0, 0.16), verts=bm_core.verts)
    core_obj = mu.create_mesh_object("Energy_Orb_Core", bm_core, core_mat, col)

    bm_cage = bmesh.new()
    for rot_ax in ((0, 0, 0), (math.pi * 0.5, 0, 0), (0, math.pi * 0.5, 0)):
        ring = mu.make_tube_along_points(
            [(math.cos(2.0 * math.pi * k / 24) * 0.155, math.sin(2.0 * math.pi * k / 24) * 0.155, 0.0) for k in range(25)],
            0.011,
            8,
            cap_ends=False,
        )
        bmesh.ops.rotate(ring, cent=(0, 0, 0), matrix=Euler(rot_ax, "XYZ").to_matrix(), verts=ring.verts)
        bmesh.ops.translate(ring, vec=(0.0, 0.0, 0.16), verts=ring.verts)
        _merge_bm(bm_cage, ring, 0)
    cage_obj = mu.create_mesh_object("Energy_Orb_Cage", bm_cage, cage_mat, col)
    cage_obj.parent = core_obj

    mu.pack_and_save(os.path.join(out_dir, "energy_orb.blend"), os.path.join(out_dir, "energy_orb.glb"))


def build_all_monsters_and_orb(base_dir):
    m_dir = os.path.join(base_dir, "models", "monsters")
    l_dir = os.path.join(base_dir, "models", "loot")
    print("Building blind_hunter...")
    build_blind_hunter(m_dir)
    print("Building robe_shadow...")
    build_robe_shadow(m_dir)
    print("Building floating_head...")
    build_floating_head(m_dir)
    print("Building trap_duck...")
    build_trap_duck(m_dir)
    print("Building energy_orb...")
    build_energy_orb(l_dir)
    print("=== ALL MONSTERS & ORB DONE ===")


if __name__ == "__main__":
    build_all_monsters_and_orb(os.getcwd())
