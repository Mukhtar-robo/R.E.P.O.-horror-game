import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

from . import mesh_utils as mu
from . import materials as mats_lib


def _create_bolt_ring(bm, radius, z, count=8, bolt_r=0.009, bolt_len=0.010):
    """Add small protruding rivets around a horizontal circle in BMesh."""
    for i in range(count):
        ang = (2.0 * math.pi * i) / count + (math.pi / count)
        nx, ny = math.cos(ang), math.sin(ang)
        sub = bmesh.new()
        bmesh.ops.create_icosphere(sub, subdivisions=1, radius=bolt_r)
        bmesh.ops.scale(sub, vec=(1.0, 1.0, 0.7), verts=sub.verts)
        # Rotate to face outward
        rot = Matrix.Rotation(ang, 4, "Z") @ Matrix.Rotation(math.pi * 0.5, 4, "Y")
        bmesh.ops.transform(sub, matrix=rot, verts=sub.verts)
        bmesh.ops.translate(sub, vec=(nx * radius, ny * radius, z), verts=sub.verts)
        # Merge into bm
        vmap = {}
        for v in sub.verts:
            vmap[v.index] = bm.verts.new(v.co)
        for f in sub.faces:
            bm.faces.new([vmap[v.index] for v in f.verts])
        sub.free()


def _build_robot_claw(side_sign, mats, collection):
    """Build a segmented arm with shoulder, elbow, forearm, wrist, and C-pincer claw."""
    # side_sign: -1 for Left (-X), +1 for Right (+X)
    sx = side_sign

    # Painted sleeves (upper arm & forearm cylinders)
    bm_paint = bmesh.new()
    # Joint spheres, wrist cuff, C-claws
    bm_joint = bmesh.new()

    p_shoulder = Vector((sx * 0.275, 0.0, 0.61))
    p_elbow = Vector((sx * 0.340, -0.018, 0.455))
    p_wrist = Vector((sx * 0.352, -0.088, 0.315))

    # Shoulder socket collar + ball
    bmesh.ops.create_uvsphere(bm_joint, u_segments=20, v_segments=12, radius=0.045)
    bmesh.ops.translate(bm_joint, vec=p_shoulder, verts=bm_joint.verts)

    # Upper arm tube (painted)
    ua = mu.make_tube_along_points([p_shoulder, p_elbow], [0.032, 0.029], segments=20, cap_ends=True)
    for v in ua.verts:
        pass
    mesh_tmp = bpy.data.meshes.new("_tmp_ua")
    ua.to_mesh(mesh_tmp)
    ua.free()
    bm_paint.from_mesh(mesh_tmp)
    bpy.data.meshes.remove(mesh_tmp)

    # Elbow ball
    el_bm = bmesh.new()
    bmesh.ops.create_uvsphere(el_bm, u_segments=18, v_segments=12, radius=0.036)
    bmesh.ops.translate(el_bm, vec=p_elbow, verts=el_bm.verts)
    mesh_tmp = bpy.data.meshes.new("_tmp_el")
    el_bm.to_mesh(mesh_tmp)
    el_bm.free()
    bm_joint.from_mesh(mesh_tmp)
    bpy.data.meshes.remove(mesh_tmp)

    # Forearm tube (painted)
    fa = mu.make_tube_along_points([p_elbow, p_wrist], [0.028, 0.026], segments=20, cap_ends=True)
    mesh_tmp = bpy.data.meshes.new("_tmp_fa")
    fa.to_mesh(mesh_tmp)
    fa.free()
    bm_paint.from_mesh(mesh_tmp)
    bpy.data.meshes.remove(mesh_tmp)

    # Wrist cuff
    wr_dir = (p_wrist - p_elbow).normalized()
    wr_end = p_wrist + wr_dir * 0.024
    wr = mu.make_tube_along_points([p_wrist - wr_dir * 0.008, wr_end], [0.032, 0.034], segments=20, cap_ends=True)
    mesh_tmp = bpy.data.meshes.new("_tmp_wr")
    wr.to_mesh(mesh_tmp)
    wr.free()
    bm_joint.from_mesh(mesh_tmp)
    bpy.data.meshes.remove(mesh_tmp)

    # C-shaped pincer claws (two curved prongs facing each other, angled so C-profile reads from front)
    claw_center = wr_end + Vector((0.0, -0.018, -0.044))
    for prong_sign in (-1.0, 1.0):
        pts = []
        rads = []
        steps = 9
        for i in range(steps):
            t = i / (steps - 1)
            ang = prong_sign * (0.28 + t * 2.15)
            rad_arc = 0.042
            # Local arc in X-Z rotated slightly toward -Y so it reads from front AND side
            local_open = math.sin(ang) * rad_arc * 0.88
            pz = math.cos(ang) * rad_arc * 1.05
            px = -sx * local_open * 0.65
            py = -local_open * 0.76
            pts.append(claw_center + Vector((px, py, pz)))
            rads.append(0.0125 * (1.0 - 0.30 * t))
        pr = mu.make_tube_along_points(pts, rads, segments=12, cap_ends=True)
        mesh_tmp = bpy.data.meshes.new("_tmp_pr")
        pr.to_mesh(mesh_tmp)
        pr.free()
        bm_joint.from_mesh(mesh_tmp)
        bpy.data.meshes.remove(mesh_tmp)

    side_name = "L" if side_sign < 0 else "R"
    arm_paint = mu.create_mesh_object(f"Arm_Sleeve_{side_name}", bm_paint, mats["paint"], collection)
    mu.smart_uv_project(arm_paint)

    arm_joint = mu.create_mesh_object(f"Arm_JointClaw_{side_name}", bm_joint, mats["joint"], collection)
    mu.smart_uv_project(arm_joint)

    return arm_paint, arm_joint


def build_robot(color_key, out_dir):
    """Build a 1.2m R.E.P.O.-style collector robot in the specified color."""
    mu.clear_scene()
    col = mu.ensure_collection(f"Robot_{color_key}")
    mats = mats_lib.get_robot_materials(color_key)

    # 1. TORSO (Barrel with rolled rims, waist seam, hollow dark interior)
    # Profile from inner floor up to top rim and down outer barrel
    outer_profile = [
        (0.000, 0.215),
        (0.220, 0.215),
        (0.252, 0.222),
        (0.264, 0.236),
        (0.264, 0.252),
        (0.254, 0.262),
        (0.260, 0.360),
        (0.264, 0.475),
        (0.271, 0.485),  # waist band
        (0.271, 0.505),
        (0.264, 0.515),
        (0.258, 0.630),
        (0.253, 0.720),
        (0.268, 0.732),  # top collar
        (0.273, 0.752),
        (0.273, 0.778),
        (0.255, 0.786),
        (0.228, 0.782),  # inner mouth lip
        (0.224, 0.740),
        (0.220, 0.320),
        (0.180, 0.295),
        (0.000, 0.290),
    ]
    bm_torso = mu.make_lathe_bmesh(outer_profile, segments=56, cap_bottom=False, cap_top=False)
    # Assign interior material to inner faces (radius < 0.235 and z > 0.285)
    for f in bm_torso.faces:
        c = f.calc_center_median()
        r_xy = math.hypot(c.x, c.y)
        if r_xy < 0.232 and c.z > 0.285:
            f.material_index = 1  # interior
        else:
            f.material_index = 0  # paint

    torso_obj = mu.create_mesh_object("Torso", bm_torso, [mats["paint"], mats["interior"]], col)
    mu.cylindrical_uv_project(torso_obj, z_min=0.20, z_max=0.80)

    # Bolts/rivets on torso collar and waist
    bm_rivets = bmesh.new()
    _create_bolt_ring(bm_rivets, 0.272, 0.755, count=10, bolt_r=0.0085)
    _create_bolt_ring(bm_rivets, 0.270, 0.495, count=10, bolt_r=0.008)
    _create_bolt_ring(bm_rivets, 0.263, 0.244, count=10, bolt_r=0.0075)
    # Rear torso hinge bracket
    hinge_base = mu.make_rounded_box(0.11, 0.042, 0.055, bevel=0.006, center=(0.0, 0.268, 0.768))
    mesh_tmp = bpy.data.meshes.new("_tmp_hb")
    hinge_base.to_mesh(mesh_tmp)
    hinge_base.free()
    bm_rivets.from_mesh(mesh_tmp)
    bpy.data.meshes.remove(mesh_tmp)

    rivets_obj = mu.create_mesh_object("Torso_Rivets_Hinge", bm_rivets, mats["joint"], col)
    mu.smart_uv_project(rivets_obj)
    rivets_obj.parent = torso_obj

    # 2. TWO SHORT LEGS (X = +-0.132, Z = 0.0 .. 0.255)
    leg_profile = [
        (0.000, 0.000),
        (0.036, 0.006),
        (0.055, 0.022),
        (0.062, 0.045),
        (0.063, 0.095),
        (0.067, 0.165),
        (0.072, 0.240),
        (0.000, 0.245),
    ]
    for side_name, sx in (("Leg_L", -0.132), ("Leg_R", 0.132)):
        bm_leg = mu.make_lathe_bmesh(leg_profile, segments=32, cap_bottom=False, cap_top=False)
        bmesh.ops.translate(bm_leg, vec=(sx, 0.0, 0.0), verts=bm_leg.verts)
        leg_obj = mu.create_mesh_object(side_name, bm_leg, mats["paint"], col)
        mu.cylindrical_uv_project(leg_obj, z_min=0.0, z_max=0.25)
        leg_obj.parent = torso_obj

    # 3. CLAW ARMS
    for sx in (-1.0, 1.0):
        ap, aj = _build_robot_claw(sx, mats, col)
        ap.parent = torso_obj
        aj.parent = torso_obj

    # 4. HINGED HEAD-LID (Pivot at rear hinge (0, 0.272, 0.788))
    hinge_pivot = Vector((0.0, 0.272, 0.788))
    # Build dome lid profile centered at (0, 0, 0) in world first, then shift origin to hinge_pivot
    lid_profile = [
        (0.226, 0.790),
        (0.255, 0.788),
        (0.275, 0.793),
        (0.275, 0.822),
        (0.262, 0.834),
    ]
    # Smooth dome arc from z=0.834 up to z=1.105
    dome_steps = 12
    for i in range(1, dome_steps + 1):
        t = i / dome_steps
        ang = t * (math.pi * 0.5)
        r = 0.262 * math.cos(ang)
        z = 0.834 + 0.272 * math.sin(ang)
        lid_profile.append((r, z))
    # Inner dome cavity for mouth underside
    lid_inner = [
        (0.000, 0.990),
        (0.180, 0.975),
        (0.226, 0.835),
        (0.226, 0.790),
    ]
    full_lid_profile = lid_inner + lid_profile[1:]
    bm_lid = mu.make_lathe_bmesh(full_lid_profile, segments=56, cap_bottom=False, cap_top=False)
    for f in bm_lid.faces:
        c = f.calc_center_median()
        r_xy = math.hypot(c.x, c.y)
        if c.z < 0.995 and r_xy < 0.230 and f.normal.z < 0.25:
            f.material_index = 1  # dark interior underside
        else:
            f.material_index = 0  # paint

    lid_obj = mu.create_mesh_object("Head_Lid", bm_lid, [mats["paint"], mats["interior"]], col)
    mu.cylindrical_uv_project(lid_obj, z_min=0.78, z_max=1.12)

    # Lid rivets & upper hinge knuckle
    bm_lid_hw = bmesh.new()
    _create_bolt_ring(bm_lid_hw, 0.273, 0.808, count=10, bolt_r=0.008)
    hinge_top = mu.make_rounded_box(0.075, 0.044, 0.045, bevel=0.006, center=(0.0, 0.270, 0.802))
    mesh_tmp = bpy.data.meshes.new("_tmp_ht")
    hinge_top.to_mesh(mesh_tmp)
    hinge_top.free()
    bm_lid_hw.from_mesh(mesh_tmp)
    bpy.data.meshes.remove(mesh_tmp)
    # Hinge pin cylinder along X
    pin = mu.make_tube_along_points([(-0.068, 0.272, 0.788), (0.068, 0.272, 0.788)], 0.011, segments=16)
    mesh_tmp = bpy.data.meshes.new("_tmp_pin")
    pin.to_mesh(mesh_tmp)
    pin.free()
    bm_lid_hw.from_mesh(mesh_tmp)
    bpy.data.meshes.remove(mesh_tmp)

    lid_hw_obj = mu.create_mesh_object("Head_Lid_Hardware", bm_lid_hw, mats["joint"], col)
    mu.smart_uv_project(lid_hw_obj)

    # Shift Head_Lid origin to hinge_pivot so rotating X opens the mouth cleanly!
    mu.set_origin_to_world_pos(lid_obj, hinge_pivot)
    mu.set_origin_to_world_pos(lid_hw_obj, hinge_pivot)
    lid_hw_obj.parent = lid_obj
    lid_hw_obj.location = Vector((0.0, 0.0, 0.0))
    lid_obj.parent = torso_obj

    # 5. TWO LARGE BULGING EYES SEPARATELY (Eye_L, Eye_R)
    for eye_name, ex, ez_off, pupil_yaw in (
        ("Eye_L", -0.102, 0.962, 0.05),
        ("Eye_R", 0.102, 0.966, -0.04),
    ):
        eye_center = Vector((ex, -0.194, ez_off))
        bm_eye = bmesh.new()
        # White spherical eyeball
        bmesh.ops.create_uvsphere(bm_eye, u_segments=28, v_segments=18, radius=0.052)
        for f in bm_eye.faces:
            f.material_index = 0  # sclera

        # Dark glossy pupil disc/dome at front (-Y) of eyeball
        bm_pup = bmesh.new()
        bmesh.ops.create_uvsphere(bm_pup, u_segments=20, v_segments=12, radius=0.020)
        bmesh.ops.scale(bm_pup, vec=(1.0, 0.42, 1.0), verts=bm_pup.verts)
        bmesh.ops.translate(bm_pup, vec=(0.0, -0.046, 0.005), verts=bm_pup.verts)
        rot_p = Matrix.Rotation(pupil_yaw, 4, "Z")
        bmesh.ops.transform(bm_pup, matrix=rot_p, verts=bm_pup.verts)
        for f in bm_pup.faces:
            f.material_index = 1  # pupil

        # Socket collar ring around base of eyeball seated against dome
        ring = mu.make_tube_along_points(
            [
                (math.cos(a) * 0.051, -0.012, math.sin(a) * 0.051)
                for a in [2.0 * math.pi * k / 24 for k in range(25)]
            ],
            0.009,
            segments=10,
            cap_ends=False,
        )
        bmesh.ops.rotate(ring, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(24.0), 3, "X"), verts=ring.verts)
        for f in ring.faces:
            f.material_index = 2  # paint collar

        for sub in (bm_pup, ring):
            vmap = {}
            for v in sub.verts:
                vmap[v.index] = bm_eye.verts.new(v.co)
            for f in sub.faces:
                nf = bm_eye.faces.new([vmap[v.index] for v in f.verts])
                nf.material_index = f.material_index
            sub.free()

        bmesh.ops.translate(bm_eye, vec=eye_center, verts=bm_eye.verts)
        eye_obj = mu.create_mesh_object(eye_name, bm_eye, [mats["sclera"], mats["pupil"], mats["paint"]], col)
        mu.set_origin_to_world_pos(eye_obj, eye_center)
        eye_obj.parent = lid_obj
        eye_obj.location = eye_center - hinge_pivot

    # Open the hinged head-lid ~15 degrees so mouth is open like reference image (~1.20m height!)
    lid_obj.rotation_euler = Euler((math.radians(-15.0), 0.0, 0.0), "XYZ")

    # Verify total height & save
    blend_path = os.path.join(out_dir, f"robot_{color_key}.blend")
    glb_path = os.path.join(out_dir, f"robot_{color_key}.glb")
    mu.pack_and_save(blend_path, glb_path)


def build_grabber_device(out_dir):
    """Build the handheld capture/grabbing gun with glowing cyan coil in front."""
    mu.clear_scene()
    col = mu.ensure_collection("Grabber_Device")
    mats = mats_lib.get_grabber_materials()

    # Axis along Y: front emitter at Y=-0.23, barrel axis at Z=0.175, pistol grip base at Z=0.0
    z_axis = 0.175

    # 1. Main Receiver Body (gunmetal)
    bm_body = mu.make_rounded_box(0.112, 0.210, 0.125, bevel=0.012, segments=3, center=(0.0, 0.075, z_axis))
    # Front heavy collar shroud
    shroud = mu.make_lathe_bmesh(
        [
            (0.052, -0.055),
            (0.088, -0.055),
            (0.092, -0.042),
            (0.092, -0.015),
            (0.082, -0.005),
            (0.052, -0.005),
        ],
        segments=36,
        cap_bottom=False,
        cap_top=False,
    )
    bmesh.ops.rotate(shroud, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "X"), verts=shroud.verts)
    bmesh.ops.translate(shroud, vec=(0.0, 0.0, z_axis), verts=shroud.verts)
    mesh_tmp = bpy.data.meshes.new("_tmp_sh")
    shroud.to_mesh(mesh_tmp)
    shroud.free()
    bm_body.from_mesh(mesh_tmp)
    bpy.data.meshes.remove(mesh_tmp)

    # 3 Curved Front Clamp Prongs around the glowing coil (top, bottom-left, bottom-right)
    for angle_deg in (90.0, 210.0, 330.0):
        ang = math.radians(angle_deg)
        nx, nz = math.cos(ang), math.sin(ang)
        pts = [
            Vector((nx * 0.082, -0.030, z_axis + nz * 0.082)),
            Vector((nx * 0.094, -0.095, z_axis + nz * 0.094)),
            Vector((nx * 0.088, -0.170, z_axis + nz * 0.088)),
            Vector((nx * 0.068, -0.225, z_axis + nz * 0.068)),
        ]
        pr_bm = mu.make_tube_along_points(pts, [0.020, 0.022, 0.019, 0.015], segments=12, cap_ends=True)
        # Flatten slightly radially via scaling before rotating? Already looks chunky & clean!
        mesh_tmp = bpy.data.meshes.new("_tmp_pr")
        pr_bm.to_mesh(mesh_tmp)
        pr_bm.free()
        bm_body.from_mesh(mesh_tmp)
        bpy.data.meshes.remove(mesh_tmp)

    body_obj = mu.create_mesh_object("Grabber_Body", bm_body, mats["body"], col)
    mu.smart_uv_project(body_obj)

    # 2. Dark Steel Trim, Side Plates, Rear Cap, Trigger Guard
    bm_dark = bmesh.new()
    # Top sight/rib ridge
    rib = mu.make_rounded_box(0.056, 0.195, 0.024, bevel=0.004, center=(0.0, 0.080, z_axis + 0.068))
    # Rear cylindrical capacitor housing
    rear_cap = mu.make_lathe_bmesh(
        [(0.0, 0.0), (0.044, 0.0), (0.048, 0.015), (0.042, 0.055), (0.030, 0.068), (0.0, 0.068)],
        segments=28,
    )
    bmesh.ops.rotate(rear_cap, cent=(0, 0, 0), matrix=Matrix.Rotation(-math.pi * 0.5, 3, "X"), verts=rear_cap.verts)
    bmesh.ops.translate(rear_cap, vec=(0.0, 0.178, z_axis), verts=rear_cap.verts)
    # Trigger guard
    tg = mu.make_tube_along_points(
        [(0.0, 0.020, 0.115), (0.0, 0.025, 0.065), (0.0, 0.085, 0.065), (0.0, 0.110, 0.105)],
        0.008,
        segments=10,
    )
    # Trigger
    trig = mu.make_tube_along_points(
        [(0.0, 0.068, 0.115), (0.0, 0.072, 0.092), (0.0, 0.082, 0.082)],
        0.006,
        segments=8,
    )
    # Side gauge bezels (both sides)
    for sx in (-1.0, 1.0):
        bez = mu.make_lathe_bmesh([(0.028, 0.0), (0.034, 0.0), (0.034, 0.016), (0.028, 0.016)], segments=24)
        bmesh.ops.rotate(bez, cent=(0, 0, 0), matrix=Matrix.Rotation(sx * math.pi * 0.5, 3, "Y"), verts=bez.verts)
        bmesh.ops.translate(bez, vec=(sx * 0.054, 0.072, z_axis + 0.012), verts=bez.verts)
        for sub in (bez,):
            mt = bpy.data.meshes.new("_tmp_sub")
            sub.to_mesh(mt)
            sub.free()
            bm_dark.from_mesh(mt)
            bpy.data.meshes.remove(mt)

    for sub in (rib, rear_cap, tg, trig):
        mt = bpy.data.meshes.new("_tmp_sub")
        sub.to_mesh(mt)
        sub.free()
        bm_dark.from_mesh(mt)
        bpy.data.meshes.remove(mt)

    dark_obj = mu.create_mesh_object("Grabber_Trim", bm_dark, mats["dark"], col)
    mu.smart_uv_project(dark_obj)
    dark_obj.parent = body_obj

    # 3. Ergonomic Pistol Grip (resting at Z=0)
    bm_grip = mu.make_rounded_box(0.044, 0.062, 0.128, bevel=0.009, segments=2, center=(0.0, 0.0, 0.064))
    bmesh.ops.rotate(bm_grip, cent=(0.0, 0.0, 0.064), matrix=Matrix.Rotation(math.radians(-18.0), 3, "X"), verts=bm_grip.verts)
    bmesh.ops.translate(bm_grip, vec=(0.0, 0.132, 0.003), verts=bm_grip.verts)
    grip_obj = mu.create_mesh_object("Grabber_Grip", bm_grip, mats["grip"], col)
    mu.smart_uv_project(grip_obj)
    grip_obj.parent = body_obj

    # 4. Glowing Cyan Coil Rings + Core Rod
    bm_core = mu.make_tube_along_points([(0.0, -0.185, z_axis), (0.0, -0.025, z_axis)], 0.028, segments=24)
    core_obj = mu.create_mesh_object("Grabber_Core", bm_core, mats["core"], col)
    core_obj.parent = body_obj

    bm_coils = bmesh.new()
    for cy in (-0.170, -0.132, -0.094, -0.056):
        ring_pts = [
            (math.cos(2.0 * math.pi * k / 28) * 0.054, cy, z_axis + math.sin(2.0 * math.pi * k / 28) * 0.054)
            for k in range(29)
        ]
        r_bm = mu.make_tube_along_points(ring_pts, 0.012, segments=12, cap_ends=False)
        mt = bpy.data.meshes.new("_tmp_ring")
        r_bm.to_mesh(mt)
        r_bm.free()
        bm_coils.from_mesh(mt)
        bpy.data.meshes.remove(mt)
    coil_obj = mu.create_mesh_object("Grabber_Blue_Coil", bm_coils, mats["coil"], col)
    coil_obj.parent = body_obj

    # 5. Side Gauge Faces (cyan glow) & Red Accent Knobs
    bm_gauges = bmesh.new()
    bm_red = bmesh.new()
    for sx in (-1.0, 1.0):
        # Cyan dial disc inside bezel
        g = mu.make_lathe_bmesh([(0.0, 0.0), (0.027, 0.0), (0.027, 0.006), (0.0, 0.006)], segments=20)
        bmesh.ops.rotate(g, cent=(0, 0, 0), matrix=Matrix.Rotation(sx * math.pi * 0.5, 3, "Y"), verts=g.verts)
        bmesh.ops.translate(g, vec=(sx * 0.062, 0.072, z_axis + 0.012), verts=g.verts)
        mt = bpy.data.meshes.new("_tmp_g")
        g.to_mesh(mt)
        g.free()
        bm_gauges.from_mesh(mt)
        bpy.data.meshes.remove(mt)

        # Small red side knob below gauge
        rk = mu.make_lathe_bmesh([(0.0, 0.0), (0.016, 0.0), (0.016, 0.012), (0.0, 0.012)], segments=16)
        bmesh.ops.rotate(rk, cent=(0, 0, 0), matrix=Matrix.Rotation(sx * math.pi * 0.5, 3, "Y"), verts=rk.verts)
        bmesh.ops.translate(rk, vec=(sx * 0.056, 0.088, z_axis - 0.032), verts=rk.verts)
        mt = bpy.data.meshes.new("_tmp_rk")
        rk.to_mesh(mt)
        rk.free()
        bm_red.from_mesh(mt)
        bpy.data.meshes.remove(mt)

    gauge_obj = mu.create_mesh_object("Grabber_Gauges", bm_gauges, mats["coil"], col)
    gauge_obj.parent = body_obj
    red_obj = mu.create_mesh_object("Grabber_Accent_Knobs", bm_red, mats["accent_red"], col)
    red_obj.parent = body_obj

    mu.pack_and_save(
        os.path.join(out_dir, "grabber_device.blend"),
        os.path.join(out_dir, "grabber_device.glb"),
    )


def _build_caster_wheel(name, x, y, mats, col, parent):
    """Build one separate caster wheel assembly touching Z=0."""
    bm = bmesh.new()
    # Wheel radius 0.050, center Z = 0.050
    wheel_r = 0.050
    wheel_z = wheel_r

    # Rubber tire (material 0)
    tire = mu.make_lathe_bmesh(
        [
            (0.028, -0.016),
            (0.046, -0.016),
            (0.050, -0.010),
            (0.050, 0.010),
            (0.046, 0.016),
            (0.028, 0.016),
        ],
        segments=28,
        cap_bottom=False,
        cap_top=False,
    )
    bmesh.ops.rotate(tire, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "Y"), verts=tire.verts)
    bmesh.ops.translate(tire, vec=(0.0, 0.015, wheel_z), verts=tire.verts)
    for f in tire.faces:
        f.material_index = 0  # rubber

    # Metal hub + axle (material 1)
    hub = mu.make_lathe_bmesh(
        [(0.0, -0.022), (0.029, -0.022), (0.029, 0.022), (0.0, 0.022)],
        segments=20,
    )
    bmesh.ops.rotate(hub, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "Y"), verts=hub.verts)
    bmesh.ops.translate(hub, vec=(0.0, 0.015, wheel_z), verts=hub.verts)
    for f in hub.faces:
        f.material_index = 1  # hub

    # Swivel fork bracket & top plate (material 2 = frame)
    plate = mu.make_rounded_box(0.068, 0.068, 0.012, bevel=0.002, center=(0.0, 0.0, 0.148))
    for f in plate.faces:
        f.material_index = 2
    fork_l = mu.make_rounded_box(0.010, 0.036, 0.092, bevel=0.002, center=(-0.024, 0.008, 0.098))
    for f in fork_l.faces:
        f.material_index = 2
    fork_r = mu.make_rounded_box(0.010, 0.036, 0.092, bevel=0.002, center=(0.024, 0.008, 0.098))
    for f in fork_r.faces:
        f.material_index = 2

    for sub in (tire, hub, plate, fork_l, fork_r):
        vmap = {}
        for v in sub.verts:
            vmap[v.index] = bm.verts.new(v.co)
        for f in sub.faces:
            nf = bm.faces.new([vmap[v.index] for v in f.verts])
            nf.material_index = f.material_index
        sub.free()

    bmesh.ops.translate(bm, vec=(x, y, 0.0), verts=bm.verts)
    w_obj = mu.create_mesh_object(name, bm, [mats["rubber"], mats["hub"], mats["frame"]], col)
    mu.set_origin_to_world_pos(w_obj, (x, y, 0.0))
    mu.smart_uv_project(w_obj)
    w_obj.parent = parent
    return w_obj


def build_loot_cart(out_dir):
    """Build the iron loot cart with cage rails, push handle, and 4 separate caster wheels."""
    mu.clear_scene()
    col = mu.ensure_collection("Loot_Cart")
    mats = mats_lib.get_cart_materials()

    # Cart dimensions: W=0.56 (X: -0.28..+0.28), L=0.92 (Y: -0.46..+0.46), deck Z=0.165, top rail Z=0.68
    hx, hy = 0.270, 0.450
    z_deck = 0.168
    z_top = 0.680

    # 1. Steel Tray Deck
    bm_tray = mu.make_rounded_box(0.556, 0.916, 0.024, bevel=0.004, center=(0.0, 0.0, z_deck))
    tray_obj = mu.create_mesh_object("Cart_Tray", bm_tray, mats["tray"], col)
    mu.smart_uv_project(tray_obj)

    # 2. Tubular Steel Cage Frame + Push Handle
    bm_frame = bmesh.new()

    def _add_sub(sub):
        mt = bpy.data.meshes.new("_tmp_cf")
        sub.to_mesh(mt)
        sub.free()
        bm_frame.from_mesh(mt)
        bpy.data.meshes.remove(mt)

    # Bottom perimeter rim around tray
    rim_pts = [
        (-hx, -hy, z_deck + 0.015),
        (hx, -hy, z_deck + 0.015),
        (hx, hy, z_deck + 0.015),
        (-hx, hy, z_deck + 0.015),
        (-hx, -hy, z_deck + 0.015),
    ]
    _add_sub(mu.make_tube_along_points(rim_pts, 0.015, segments=12, cap_ends=False))

    # Top perimeter rail (at z_top)
    top_pts = [
        (-hx, -hy, z_top),
        (hx, -hy, z_top),
        (hx, hy, z_top),
        (-hx, hy, z_top),
        (-hx, -hy, z_top),
    ]
    _add_sub(mu.make_tube_along_points(top_pts, 0.014, segments=12, cap_ends=False))

    # 4 corner vertical posts
    for sx in (-hx, hx):
        for sy in (-hy, hy):
            _add_sub(mu.make_tube_along_points([(sx, sy, z_deck - 0.01), (sx, sy, z_top + 0.005)], 0.015, segments=12))

    # Side vertical cage bars (6 along each long side)
    for k in range(1, 7):
        by = -hy + (2.0 * hy * k) / 7.0
        for sx in (-hx, hx):
            _add_sub(mu.make_tube_along_points([(sx, by, z_deck + 0.015), (sx, by, z_top)], 0.0075, segments=10))

    # Front & Back end vertical cage bars (3 on each short end)
    for k in range(1, 4):
        bx = -hx + (2.0 * hx * k) / 4.0
        for sy in (-hy, hy):
            _add_sub(mu.make_tube_along_points([(bx, sy, z_deck + 0.015), (bx, sy, z_top)], 0.0075, segments=10))

    # Rear Push Handle extending up and back (+Y)
    handle_z = 0.915
    handle_y = hy + 0.115
    for sx in (-hx, hx):
        _add_sub(
            mu.make_tube_along_points(
                [(sx, hy, z_top), (sx, hy + 0.04, z_top + 0.10), (sx, handle_y, handle_z)],
                0.015,
                segments=12,
            )
        )
    # Cross handle bar
    _add_sub(mu.make_tube_along_points([(-hx, handle_y, handle_z), (hx, handle_y, handle_z)], 0.015, segments=12))

    frame_obj = mu.create_mesh_object("Cart_Frame", bm_frame, mats["frame"], col)
    mu.smart_uv_project(frame_obj)
    frame_obj.parent = tray_obj

    # Rubber Handle Grip Sleeve
    bm_grip = mu.make_tube_along_points([(-hx + 0.04, handle_y, handle_z), (hx - 0.04, handle_y, handle_z)], 0.022, segments=16)
    grip_obj = mu.create_mesh_object("Cart_Handle_Grip", bm_grip, mats["rubber"], col)
    grip_obj.parent = tray_obj

    # 3. Four Separate Caster Wheels
    for w_name, wx, wy in (
        ("Wheel_FL", -0.215, -0.380),
        ("Wheel_FR", 0.215, -0.380),
        ("Wheel_BL", -0.215, 0.380),
        ("Wheel_BR", 0.215, 0.380),
    ):
        _build_caster_wheel(w_name, wx, wy, mats, col, tray_obj)

    mu.pack_and_save(
        os.path.join(out_dir, "loot_cart.blend"),
        os.path.join(out_dir, "loot_cart.glb"),
    )


def build_all_player_assets(base_dir):
    out_dir = os.path.join(base_dir, "models", "player")
    for color in ("orange", "blue", "green", "yellow"):
        print(f"Building robot_{color}...")
        build_robot(color, out_dir)
    print("Building grabber_device...")
    build_grabber_device(out_dir)
    print("Building loot_cart...")
    build_loot_cart(out_dir)


if __name__ == "__main__":
    build_all_player_assets(os.getcwd())
