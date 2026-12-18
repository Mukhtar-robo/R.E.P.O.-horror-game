import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

from . import mesh_utils as mu
from . import materials as mats_lib


def _merge_bm(dst_bm, src_bm, mat_index=0):
    vmap = {}
    for v in src_bm.verts:
        vmap[v.index] = dst_bm.verts.new(v.co)
    for f in src_bm.faces:
        nf = dst_bm.faces.new([vmap[v.index] for v in f.verts])
        nf.material_index = mat_index
    src_bm.free()


def build_porcelain_cup(out_dir):
    """Build a small glossy floral porcelain teacup (~0.14m tall)."""
    mu.clear_scene()
    mats = mats_lib.get_loot_materials("porcelain_cup")
    col = mu.ensure_collection("Porcelain_Cup")

    # Outer bowl profile (0..0.135m) + inner hollow wall
    profile = [
        (0.000, 0.002),
        (0.036, 0.002),
        (0.041, 0.008),
        (0.038, 0.016),
        (0.034, 0.022),
        (0.045, 0.038),
        (0.056, 0.064),
        (0.065, 0.098),
        (0.072, 0.130),
        (0.074, 0.136),
        (0.070, 0.138),
        (0.066, 0.134),
        (0.059, 0.098),
        (0.048, 0.062),
        (0.033, 0.032),
        (0.018, 0.024),
        (0.000, 0.023),
    ]
    bm_cup = mu.make_lathe_bmesh(profile, segments=48, cap_bottom=False, cap_top=False)
    for f in bm_cup.faces:
        # Outer wall uses painted floral porcelain; bottom/inner uses plain porcelain
        if f.normal.z < -0.5 or (f.calc_center_median().z > 0.025 and f.normal.dot(Vector((f.calc_center_median().x, f.calc_center_median().y, 0.0))) < 0):
            f.material_index = 1
        else:
            f.material_index = 0

    cup_obj = mu.create_mesh_object("Porcelain_Cup_Body", bm_cup, [mats["porcelain_cup"], mats["porcelain_plain"]], col)
    mu.cylindrical_uv_project(cup_obj, z_min=0.0, z_max=0.138)

    # Delicate ear handle on +X side
    pts = [
        (0.061, 0.0, 0.112),
        (0.088, 0.0, 0.120),
        (0.104, 0.0, 0.104),
        (0.100, 0.0, 0.078),
        (0.082, 0.0, 0.056),
        (0.050, 0.0, 0.046),
    ]
    rads = [0.007, 0.0085, 0.009, 0.008, 0.007, 0.007]
    bm_h = mu.make_tube_along_points(pts, rads, segments=16, cap_ends=True)
    h_obj = mu.create_mesh_object("Porcelain_Cup_Handle", bm_h, mats["porcelain_plain"], col)
    h_obj.parent = cup_obj

    mu.pack_and_save(
        os.path.join(out_dir, "porcelain_cup.blend"),
        os.path.join(out_dir, "porcelain_cup.glb"),
    )


def build_painted_vase(out_dir):
    """Build a tall painted baluster porcelain vase (~0.42m tall)."""
    mu.clear_scene()
    mats = mats_lib.get_loot_materials("painted_vase")
    col = mu.ensure_collection("Painted_Vase")

    profile = [
        (0.000, 0.000),
        (0.056, 0.000),
        (0.060, 0.014),
        (0.046, 0.030),
        (0.038, 0.050),
        (0.058, 0.095),
        (0.086, 0.155),
        (0.092, 0.205),
        (0.078, 0.255),
        (0.052, 0.305),
        (0.043, 0.345),
        (0.050, 0.378),
        (0.068, 0.415),
        (0.064, 0.420),
        (0.058, 0.412),
        (0.040, 0.372),
        (0.035, 0.340),
        (0.046, 0.280),
        (0.000, 0.260),
    ]
    bm = mu.make_lathe_bmesh(profile, segments=56, cap_bottom=False, cap_top=False)
    # Add gentle scalloped ruffle on top rim (z > 0.395)
    for v in bm.verts:
        if v.co.z > 0.395:
            ang = math.atan2(v.co.y, v.co.x)
            factor = (v.co.z - 0.395) / 0.025
            v.co.z += 0.007 * factor * math.sin(ang * 7.0)
            v.co.x *= 1.0 + 0.04 * factor * math.cos(ang * 7.0)
            v.co.y *= 1.0 + 0.04 * factor * math.cos(ang * 7.0)

    for f in bm.faces:
        c = f.calc_center_median()
        if c.z > 0.255 and f.normal.dot(Vector((c.x, c.y, 0.0))) < 0:
            f.material_index = 1
        else:
            f.material_index = 0

    vase_obj = mu.create_mesh_object("Painted_Vase", bm, [mats["porcelain_vase"], mats["porcelain_plain"]], col)
    mu.cylindrical_uv_project(vase_obj, z_min=0.0, z_max=0.422)

    mu.pack_and_save(
        os.path.join(out_dir, "painted_vase.blend"),
        os.path.join(out_dir, "painted_vase.glb"),
    )


def build_golden_crown(out_dir):
    """Build an antique golden crown with 8 peaks and faceted gemstones (~0.24m diameter)."""
    mu.clear_scene()
    mats = mats_lib.get_loot_materials("golden_crown")
    col = mu.ensure_collection("Golden_Crown")

    bm_gold = bmesh.new()
    n_peaks = 8
    segs = 64

    # Circlet band with scalloped peaks
    # Build as a ring of 64 segments with height modulated by 8 peaks
    r_in = 0.098
    r_out = 0.114
    z_bot = 0.0
    rings_out = []
    rings_in = []

    for lvl_idx in range(5):
        t = lvl_idx / 4.0
        ro_ring = []
        ri_ring = []
        for i in range(segs):
            ang = (2.0 * math.pi * i) / segs
            # Peak modulation: sharp gothic crown points
            p_wave = abs(math.cos(ang * n_peaks * 0.5)) ** 2.6
            z_top = 0.056 + 0.068 * p_wave
            z = z_bot + t * z_top
            flare = 1.0 + 0.12 * (t ** 1.5)
            ro_ring.append(bm_gold.verts.new((r_out * flare * math.cos(ang), r_out * flare * math.sin(ang), z)))
            ri_ring.append(bm_gold.verts.new((r_in * flare * math.cos(ang), r_in * flare * math.sin(ang), z)))
        rings_out.append(ro_ring)
        rings_in.append(ri_ring)

    for lvl in range(4):
        for i in range(segs):
            j = (i + 1) % segs
            bm_gold.faces.new((rings_out[lvl][i], rings_out[lvl][j], rings_out[lvl + 1][j], rings_out[lvl + 1][i]))
            bm_gold.faces.new((rings_in[lvl][j], rings_in[lvl][i], rings_in[lvl + 1][i], rings_in[lvl + 1][j]))
    for i in range(segs):
        j = (i + 1) % segs
        bm_gold.faces.new((rings_in[0][i], rings_in[0][j], rings_out[0][j], rings_out[0][i]))
        bm_gold.faces.new((rings_out[-1][i], rings_out[-1][j], rings_in[-1][j], rings_in[-1][i]))

    # Top & bottom beaded rim moldings around the band
    for rz, rr in ((0.008, 0.116), (0.048, 0.119)):
        rim_pts = [(math.cos(2.0 * math.pi * k / 48) * rr, math.sin(2.0 * math.pi * k / 48) * rr, rz) for k in range(49)]
        _merge_bm(bm_gold, mu.make_tube_along_points(rim_pts, 0.0065, segments=10, cap_ends=False), 0)

    # 8 Gold Finial Orbs on top of the 8 peaks + 8 Gem Bezels around the band
    gem_bms = {"ruby": bmesh.new(), "sapphire": bmesh.new(), "emerald": bmesh.new()}
    gem_cycle = ("ruby", "sapphire", "emerald")

    for k in range(n_peaks):
        ang = (2.0 * math.pi * k) / n_peaks
        nx, ny = math.cos(ang), math.sin(ang)

        # Finial pearl on peak
        orb = bmesh.new()
        bmesh.ops.create_uvsphere(orb, u_segments=16, v_segments=10, radius=0.010)
        bmesh.ops.translate(orb, vec=(nx * 0.120, ny * 0.120, 0.130), verts=orb.verts)
        _merge_bm(bm_gold, orb, 0)

        # Bezel setting on outer band
        bez = mu.make_lathe_bmesh([(0.010, 0.0), (0.017, 0.0), (0.015, 0.008), (0.010, 0.008)], segments=16)
        bmesh.ops.rotate(bez, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "Y"), verts=bez.verts)
        bmesh.ops.rotate(bez, cent=(0, 0, 0), matrix=Matrix.Rotation(ang, 3, "Z"), verts=bez.verts)
        bmesh.ops.translate(bez, vec=(nx * 0.115, ny * 0.115, 0.028), verts=bez.verts)
        _merge_bm(bm_gold, bez, 0)

        # Faceted cabochon gemstone inside bezel
        g_type = gem_cycle[k % 3]
        gem = bmesh.new()
        bmesh.ops.create_icosphere(gem, subdivisions=2, radius=0.0115)
        bmesh.ops.scale(gem, vec=(0.6, 1.0, 1.25), verts=gem.verts)
        bmesh.ops.rotate(gem, cent=(0, 0, 0), matrix=Matrix.Rotation(ang, 3, "Z"), verts=gem.verts)
        bmesh.ops.translate(gem, vec=(nx * 0.121, ny * 0.121, 0.028), verts=gem.verts)
        _merge_bm(gem_bms[g_type], gem, 0)

    bmesh.ops.recalc_face_normals(bm_gold, faces=bm_gold.faces)
    crown_obj = mu.create_mesh_object("Golden_Crown_Body", bm_gold, mats["gold"], col)
    mu.smart_uv_project(crown_obj)

    for g_type, g_bm in gem_bms.items():
        g_obj = mu.create_mesh_object(f"Crown_Gems_{g_type}", g_bm, mats[g_type], col, smooth=False)
        g_obj.parent = crown_obj

    mu.pack_and_save(
        os.path.join(out_dir, "golden_crown.blend"),
        os.path.join(out_dir, "golden_crown.glb"),
    )


def build_table_clock(out_dir):
    """Build an arched wooden mantel/table clock (~0.31m tall)."""
    mu.clear_scene()
    mats = mats_lib.get_loot_materials("table_clock")
    col = mu.ensure_collection("Table_Clock")

    # 1. Stepped Plinth Base + Arched Body (wood_dark)
    bm_wood = mu.make_rounded_box(0.285, 0.132, 0.036, bevel=0.005, center=(0.0, 0.0, 0.018))
    step2 = mu.make_rounded_box(0.256, 0.114, 0.022, bevel=0.004, center=(0.0, 0.0, 0.044))
    _merge_bm(bm_wood, step2)

    # Arched clock cabinet (arch center Z=0.175, radius=0.118)
    # Build 2D arch profile in X-Z and extrude along Y
    arch_bm = bmesh.new()
    arch_pts = [(-0.118, 0.052), (0.118, 0.052)]
    for i in range(25):
        ang = (math.pi * i) / 24.0
        arch_pts.append((0.118 * math.cos(ang), 0.185 + 0.118 * math.sin(ang)))
    front_v = [arch_bm.verts.new((px, -0.048, pz)) for px, pz in arch_pts]
    back_v = [arch_bm.verts.new((px, 0.048, pz)) for px, pz in arch_pts]
    arch_bm.faces.new(list(reversed(front_v)))
    arch_bm.faces.new(back_v)
    n = len(arch_pts)
    for i in range(n):
        j = (i + 1) % n
        arch_bm.faces.new((front_v[i], front_v[j], back_v[j], back_v[i]))
    bmesh.ops.recalc_face_normals(arch_bm, faces=arch_bm.faces)
    bmesh.ops.bevel(arch_bm, geom=list(arch_bm.edges), offset=0.008, segments=2, affect="EDGES", clamp_overlap=True)
    _merge_bm(bm_wood, arch_bm)

    wood_obj = mu.create_mesh_object("Table_Clock_Body", bm_wood, mats["wood_dark"], col)
    mu.smart_uv_project(wood_obj)

    # 2. Brass Trim Strip + Circular Front Bezel
    bm_brass = mu.make_rounded_box(0.260, 0.118, 0.010, bevel=0.002, center=(0.0, 0.0, 0.055))
    bezel = mu.make_lathe_bmesh(
        [(0.072, 0.0), (0.088, 0.0), (0.088, 0.014), (0.076, 0.018), (0.072, 0.014)],
        segments=40,
        cap_bottom=False,
        cap_top=False,
    )
    bmesh.ops.rotate(bezel, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "X"), verts=bezel.verts)
    bmesh.ops.translate(bezel, vec=(0.0, -0.045, 0.175), verts=bezel.verts)
    _merge_bm(bm_brass, bezel)
    brass_obj = mu.create_mesh_object("Table_Clock_Bezel", bm_brass, mats["brass"], col)
    brass_obj.parent = wood_obj

    # 3. Clock Dial Disc (planar UV to ClockDial texture)
    bm_dial = mu.make_lathe_bmesh([(0.0, 0.0), (0.076, 0.0), (0.076, 0.004), (0.0, 0.004)], segments=36)
    bmesh.ops.rotate(bm_dial, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "X"), verts=bm_dial.verts)
    bmesh.ops.translate(bm_dial, vec=(0.0, -0.050, 0.175), verts=bm_dial.verts)
    dial_obj = mu.create_mesh_object("Table_Clock_Dial", bm_dial, mats["clock_dial"], col)
    mu.planar_front_uv(dial_obj, -0.076, 0.076, 0.175 - 0.076, 0.175 + 0.076)
    dial_obj.parent = wood_obj

    # 4. 3D Clock Hands (hour & minute)
    bm_hands = bmesh.new()
    h_hand = mu.make_rounded_box(0.006, 0.004, 0.042, bevel=0.001, center=(0.0, 0.0, 0.018))
    bmesh.ops.rotate(h_hand, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-10.0), 3, "Y"), verts=h_hand.verts)
    bmesh.ops.translate(h_hand, vec=(0.0, -0.055, 0.175), verts=h_hand.verts)
    m_hand = mu.make_rounded_box(0.004, 0.004, 0.058, bevel=0.001, center=(0.0, 0.0, 0.025))
    bmesh.ops.rotate(m_hand, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(125.0), 3, "Y"), verts=m_hand.verts)
    bmesh.ops.translate(m_hand, vec=(0.0, -0.057, 0.175), verts=m_hand.verts)
    pin = mu.make_lathe_bmesh([(0.0, -0.004), (0.006, -0.004), (0.006, 0.004), (0.0, 0.004)], segments=12)
    bmesh.ops.rotate(pin, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "X"), verts=pin.verts)
    bmesh.ops.translate(pin, vec=(0.0, -0.057, 0.175), verts=pin.verts)
    for sub in (h_hand, m_hand, pin):
        _merge_bm(bm_hands, sub)
    hands_obj = mu.create_mesh_object("Table_Clock_Hands", bm_hands, mats["clock_hands"], col)
    hands_obj.parent = wood_obj

    # 5. Convex Front Glass Lens
    bm_glass = bmesh.new()
    bmesh.ops.create_uvsphere(bm_glass, u_segments=28, v_segments=14, radius=0.075)
    bmesh.ops.scale(bm_glass, vec=(1.0, 0.18, 1.0), verts=bm_glass.verts)
    bmesh.ops.translate(bm_glass, vec=(0.0, -0.055, 0.175), verts=bm_glass.verts)
    glass_obj = mu.create_mesh_object("Table_Clock_Glass", bm_glass, mats["glass"], col)
    glass_obj.parent = wood_obj

    mu.pack_and_save(
        os.path.join(out_dir, "table_clock.blend"),
        os.path.join(out_dir, "table_clock.glb"),
    )


def build_retro_radio(out_dir):
    """Build a vintage portable retro radio with speaker grille, knobs, handle & antenna."""
    mu.clear_scene()
    mats = mats_lib.get_loot_materials("retro_radio")
    col = mu.ensure_collection("Retro_Radio")

    # 1. Rounded Wooden Cabinet + 4 small feet
    bm_wood = mu.make_rounded_box(0.360, 0.145, 0.205, bevel=0.016, segments=3, center=(0.0, 0.0, 0.114))
    for fx in (-0.14, 0.14):
        for fy in (-0.048, 0.048):
            ft = mu.make_lathe_bmesh([(0.0, 0.0), (0.015, 0.0), (0.018, 0.012), (0.0, 0.012)], segments=16)
            bmesh.ops.translate(ft, vec=(fx, fy, 0.0), verts=ft.verts)
            _merge_bm(bm_wood, ft)
    wood_obj = mu.create_mesh_object("Retro_Radio_Body", bm_wood, mats["wood_dark"], col)
    mu.smart_uv_project(wood_obj)

    # 2. Cream/Beige Front Faceplate Frame + Knobs
    bm_face = mu.make_rounded_box(0.332, 0.018, 0.176, bevel=0.008, segments=2, center=(0.0, -0.068, 0.114))
    # Two rotary knobs on right panel
    for kz, kr in ((0.112, 0.025), (0.060, 0.016)):
        kn = mu.make_lathe_bmesh(
            [(0.0, 0.0), (kr, 0.0), (kr, 0.015), (kr * 0.85, 0.020), (0.0, 0.020)],
            segments=24,
        )
        bmesh.ops.rotate(kn, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "X"), verts=kn.verts)
        bmesh.ops.translate(kn, vec=(0.105, -0.074, kz), verts=kn.verts)
        _merge_bm(bm_face, kn)
    face_obj = mu.create_mesh_object("Retro_Radio_Face", bm_face, mats["radio_face"], col)
    face_obj.parent = wood_obj

    # 3. Woven Speaker Grille (left side)
    bm_grille = mu.make_rounded_box(0.190, 0.010, 0.146, bevel=0.003, center=(-0.055, -0.075, 0.114))
    grille_obj = mu.create_mesh_object("Retro_Radio_Grille", bm_grille, mats["radio_grille"], col)
    mu.planar_front_uv(grille_obj, -0.150, 0.040, 0.041, 0.187)
    grille_obj.parent = wood_obj

    # 4. Tuning Scale Window (right top)
    bm_dial = mu.make_rounded_box(0.068, 0.008, 0.028, bevel=0.002, center=(0.105, -0.076, 0.162))
    dial_obj = mu.create_mesh_object("Retro_Radio_Dial", bm_dial, mats["radio_dial"], col)
    dial_obj.parent = wood_obj

    # 5. Chrome Carrying Handle, Nameplate Badge, and Folding Antenna
    bm_chrome = bmesh.new()
    # Handle bracket + top bar
    handle_pts = [
        (-0.145, 0.0, 0.214),
        (-0.140, 0.0, 0.252),
        (0.140, 0.0, 0.252),
        (0.145, 0.0, 0.214),
    ]
    _merge_bm(bm_chrome, mu.make_tube_along_points(handle_pts, 0.007, segments=12))
    # Small nameplate badge on grille top-left
    _merge_bm(bm_chrome, mu.make_rounded_box(0.044, 0.006, 0.014, bevel=0.001, center=(-0.108, -0.080, 0.166)))
    # Telescopic antenna folded slightly up-right on top
    ant = mu.make_tube_along_points([(-0.135, 0.032, 0.216), (0.145, 0.032, 0.285)], [0.005, 0.0025], segments=10)
    _merge_bm(bm_chrome, ant)
    tip = bmesh.new()
    bmesh.ops.create_uvsphere(tip, u_segments=10, v_segments=8, radius=0.005)
    bmesh.ops.translate(tip, vec=(0.145, 0.032, 0.285), verts=tip.verts)
    _merge_bm(bm_chrome, tip)

    chrome_obj = mu.create_mesh_object("Retro_Radio_Hardware", bm_chrome, mats["chrome"], col)
    chrome_obj.parent = wood_obj

    mu.pack_and_save(
        os.path.join(out_dir, "retro_radio.blend"),
        os.path.join(out_dir, "retro_radio.glb"),
    )


def build_crt_tv(out_dir):
    """Build a bulky vintage CRT television with curved screen, dials, vents & rabbit-ear antennas."""
    mu.clear_scene()
    mats = mats_lib.get_loot_materials("crt_tv")
    col = mu.ensure_collection("CRT_TV")

    # 1. Main Wooden Cabinet + Rear CRT Tube Hump + 4 Feet
    bm_wood = mu.make_rounded_box(0.510, 0.280, 0.370, bevel=0.014, segments=3, center=(0.0, -0.010, 0.205))
    rear_hump = mu.make_rounded_box(0.300, 0.130, 0.240, bevel=0.016, segments=2, center=(-0.030, 0.165, 0.210))
    _merge_bm(bm_wood, rear_hump)
    for fx in (-0.21, 0.21):
        for fy in (-0.11, 0.10):
            ft = mu.make_lathe_bmesh([(0.0, 0.0), (0.018, 0.0), (0.022, 0.022), (0.0, 0.022)], segments=16)
            bmesh.ops.translate(ft, vec=(fx, fy, 0.0), verts=ft.verts)
            _merge_bm(bm_wood, ft)
    wood_obj = mu.create_mesh_object("CRT_TV_Cabinet", bm_wood, mats["wood_dark"], col)
    mu.smart_uv_project(wood_obj)

    # 2. Front Molded Bezel, Control Panel, Dials & Speaker Louvers
    bm_bez = mu.make_rounded_box(0.485, 0.032, 0.345, bevel=0.010, segments=2, center=(0.0, -0.145, 0.205))
    # Two rotary channel/volume dials on right column (X = +0.165)
    for dz in (0.285, 0.210):
        kn = mu.make_lathe_bmesh(
            [(0.0, 0.0), (0.028, 0.0), (0.028, 0.018), (0.020, 0.025), (0.0, 0.025)],
            segments=24,
        )
        bmesh.ops.rotate(kn, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "X"), verts=kn.verts)
        bmesh.ops.translate(kn, vec=(0.168, -0.156, dz), verts=kn.verts)
        _merge_bm(bm_bez, kn)

    # Horizontal speaker vent slats below dials
    for k in range(6):
        vz = 0.068 + k * 0.014
        slat = mu.make_rounded_box(0.088, 0.010, 0.006, bevel=0.001, center=(0.168, -0.162, vz))
        _merge_bm(bm_bez, slat)

    # Top antenna base puck
    ant_base = mu.make_lathe_bmesh([(0.0, 0.0), (0.040, 0.0), (0.034, 0.018), (0.0, 0.018)], segments=20)
    bmesh.ops.translate(ant_base, vec=(0.02, -0.02, 0.390), verts=ant_base.verts)
    _merge_bm(bm_bez, ant_base)

    bez_obj = mu.create_mesh_object("CRT_TV_Bezel", bm_bez, mats["tv_plastic"], col)
    bez_obj.parent = wood_obj

    # 3. Curved Bulging CRT Glass Screen (left-center at X=-0.062, Z=0.208)
    bm_scr = bmesh.new()
    nx, nz = 18, 14
    sw, sh = 0.300, 0.240
    grid = []
    for j in range(nz):
        v = j / (nz - 1)
        row = []
        for i in range(nx):
            u = i / (nx - 1)
            px = -0.062 + (u - 0.5) * sw
            pz = 0.208 + (v - 0.5) * sh
            # Rounded CRT bulge toward -Y
            dx = (u - 0.5) * 2.0
            dz = (v - 0.5) * 2.0
            bulge = max(0.0, 1.0 - 0.45 * (dx * dx + dz * dz))
            py = -0.158 - 0.024 * bulge
            row.append(bm_scr.verts.new((px, py, pz)))
        grid.append(row)
    for j in range(nz - 1):
        for i in range(nx - 1):
            bm_scr.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
    bmesh.ops.recalc_face_normals(bm_scr, faces=bm_scr.faces)

    scr_obj = mu.create_mesh_object("CRT_TV_Screen", bm_scr, mats["crt_screen"], col)
    mu.planar_front_uv(scr_obj, -0.062 - sw * 0.5, -0.062 + sw * 0.5, 0.208 - sh * 0.5, 0.208 + sh * 0.5)
    scr_obj.parent = wood_obj

    # 4. V-Shaped Rabbit-Ear Antennas
    bm_ant = bmesh.new()
    for sx in (-1.0, 1.0):
        p0 = Vector((0.02 + sx * 0.012, -0.02, 0.404))
        p1 = Vector((0.02 + sx * 0.135, 0.015, 0.560))
        _merge_bm(bm_ant, mu.make_tube_along_points([p0, p1], [0.0045, 0.0025], segments=10))
        tip = bmesh.new()
        bmesh.ops.create_uvsphere(tip, u_segments=10, v_segments=8, radius=0.006)
        bmesh.ops.translate(tip, vec=p1, verts=tip.verts)
        _merge_bm(bm_ant, tip)
    ant_obj = mu.create_mesh_object("CRT_TV_Antennas", bm_ant, mats["chrome"], col)
    ant_obj.parent = wood_obj

    mu.pack_and_save(
        os.path.join(out_dir, "crt_tv.blend"),
        os.path.join(out_dir, "crt_tv.glb"),
    )


def build_gramophone(out_dir):
    """Build an antique gramophone with wooden box, vinyl record, crank, and flared brass horn."""
    mu.clear_scene()
    mats = mats_lib.get_loot_materials("gramophone")
    col = mu.ensure_collection("Gramophone")

    # 1. Stepped Mahogany Wood Box Base + Corner Feet
    bm_wood = mu.make_rounded_box(0.320, 0.320, 0.024, bevel=0.004, center=(0.0, 0.02, 0.026))
    body_box = mu.make_rounded_box(0.286, 0.286, 0.105, bevel=0.005, center=(0.0, 0.02, 0.088))
    top_trim = mu.make_rounded_box(0.310, 0.310, 0.020, bevel=0.004, center=(0.0, 0.02, 0.146))
    _merge_bm(bm_wood, body_box)
    _merge_bm(bm_wood, top_trim)
    for fx in (-0.135, 0.135):
        for fy in (-0.115, 0.155):
            ft = mu.make_lathe_bmesh([(0.0, 0.0), (0.016, 0.0), (0.020, 0.016), (0.0, 0.016)], segments=16)
            bmesh.ops.translate(ft, vec=(fx, fy, 0.0), verts=ft.verts)
            _merge_bm(bm_wood, ft)

    # Wooden crank grip knob on right side (+X)
    knob = mu.make_lathe_bmesh([(0.0, 0.0), (0.010, 0.0), (0.013, 0.022), (0.009, 0.044), (0.0, 0.044)], segments=16)
    bmesh.ops.rotate(knob, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "Y"), verts=knob.verts)
    bmesh.ops.translate(knob, vec=(0.205, 0.030, 0.056), verts=knob.verts)
    _merge_bm(bm_wood, knob)

    wood_obj = mu.create_mesh_object("Gramophone_Box", bm_wood, mats["wood_mahogany"], col)
    mu.smart_uv_project(wood_obj)

    # 2. Brass Hardware, Platter, Tonearm, Crank, and Flared Scalloped Brass Horn
    bm_brass = bmesh.new()

    # Turntable platter
    platter = mu.make_lathe_bmesh([(0.0, 0.156), (0.126, 0.156), (0.126, 0.172), (0.0, 0.172)], segments=48)
    _merge_bm(bm_brass, platter)
    # Center spindle
    spindle = mu.make_lathe_bmesh([(0.0, 0.172), (0.004, 0.172), (0.004, 0.190), (0.0, 0.190)], segments=12)
    _merge_bm(bm_brass, spindle)

    # Front brass keyhole plaque
    _merge_bm(bm_brass, mu.make_rounded_box(0.042, 0.006, 0.024, bevel=0.001, center=(0.0, -0.124, 0.088)))

    # Hand crank arm on +X side
    crank_pts = [(0.140, 0.020, 0.092), (0.185, 0.020, 0.092), (0.200, 0.030, 0.056)]
    _merge_bm(bm_brass, mu.make_tube_along_points(crank_pts, 0.0065, segments=10))

    # Rear horn mounting bracket & elbow
    bracket = mu.make_rounded_box(0.046, 0.046, 0.095, bevel=0.004, center=(0.0, 0.135, 0.200))
    _merge_bm(bm_brass, bracket)

    # Tonearm & soundbox resting on record
    arm_pts = [(0.020, 0.135, 0.215), (0.068, 0.060, 0.212), (0.082, -0.035, 0.192)]
    _merge_bm(bm_brass, mu.make_tube_along_points(arm_pts, 0.007, segments=12))
    soundbox = mu.make_lathe_bmesh([(0.0, 0.0), (0.022, 0.0), (0.022, 0.012), (0.0, 0.012)], segments=20)
    bmesh.ops.rotate(soundbox, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(70.0), 3, "X"), verts=soundbox.verts)
    bmesh.ops.translate(soundbox, vec=(0.082, -0.042, 0.194), verts=soundbox.verts)
    _merge_bm(bm_brass, soundbox)

    # Large Flared Scalloped Brass Horn (curved gooseneck rising and flaring forward to -Y)
    horn_spine = [
        (Vector((0.0, 0.135, 0.235)), 0.014),
        (Vector((0.0, 0.140, 0.295)), 0.016),
        (Vector((0.0, 0.122, 0.345)), 0.021),
        (Vector((0.0, 0.082, 0.382)), 0.028),
        (Vector((0.0, 0.035, 0.400)), 0.040),
        (Vector((0.0, -0.015, 0.406)), 0.056),
        (Vector((0.0, -0.060, 0.408)), 0.080),
        (Vector((0.0, -0.100, 0.410)), 0.110),
        (Vector((0.0, -0.138, 0.412)), 0.144),
        (Vector((0.0, -0.168, 0.414)), 0.168),
    ]
    n_seg = 64
    n_petals = 10
    outer_rings = []
    inner_rings = []
    wall_t = 0.0045
    for idx, (pt, rad) in enumerate(horn_spine):
        if idx < len(horn_spine) - 1:
            tang = (horn_spine[idx + 1][0] - pt).normalized()
        else:
            tang = (pt - horn_spine[idx - 1][0]).normalized()
        up = Vector((1.0, 0.0, 0.0))
        norm = tang.cross(up).normalized()
        binorm = tang.cross(norm).normalized()
        flare_fac = max(0.0, (idx - 4) / 5.0)
        ro, ri = [], []
        for s in range(n_seg):
            ang = (2.0 * math.pi * s) / n_seg
            scallop = 1.0 + 0.045 * flare_fac * math.cos(ang * n_petals)
            dir_v = norm * math.cos(ang) + binorm * math.sin(ang)
            ro.append(bm_brass.verts.new(pt + dir_v * (rad * scallop)))
            ri.append(bm_brass.verts.new(pt + dir_v * (max(0.006, rad * scallop - wall_t))))
        outer_rings.append(ro)
        inner_rings.append(ri)

    for idx in range(len(horn_spine) - 1):
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            bm_brass.faces.new((outer_rings[idx][s], outer_rings[idx][sn], outer_rings[idx + 1][sn], outer_rings[idx + 1][s]))
            bm_brass.faces.new((inner_rings[idx][sn], inner_rings[idx][s], inner_rings[idx + 1][s], inner_rings[idx + 1][sn]))
    # Rolled bell lip connecting outer_rings[-1] and inner_rings[-1]
    for s in range(n_seg):
        sn = (s + 1) % n_seg
        bm_brass.faces.new((outer_rings[-1][s], outer_rings[-1][sn], inner_rings[-1][sn], inner_rings[-1][s]))

    bmesh.ops.recalc_face_normals(bm_brass, faces=bm_brass.faces)
    brass_obj = mu.create_mesh_object("Gramophone_Brass_Horn", bm_brass, mats["brass"], col)
    mu.smart_uv_project(brass_obj)
    brass_obj.parent = wood_obj

    # 3. Black Vinyl Record + Red Center Label
    bm_rec = mu.make_lathe_bmesh([(0.005, 0.172), (0.120, 0.172), (0.120, 0.178), (0.005, 0.178)], segments=48)
    rec_obj = mu.create_mesh_object("Gramophone_Vinyl", bm_rec, mats["vinyl"], col)
    rec_obj.parent = wood_obj

    bm_lbl = mu.make_lathe_bmesh([(0.005, 0.178), (0.038, 0.178), (0.038, 0.1795), (0.005, 0.1795)], segments=32)
    lbl_obj = mu.create_mesh_object("Gramophone_Record_Label", bm_lbl, mats["record_label"], col)
    lbl_obj.parent = wood_obj

    mu.pack_and_save(
        os.path.join(out_dir, "gramophone.blend"),
        os.path.join(out_dir, "gramophone.glb"),
    )


def build_wooden_piano(out_dir):
    """Build a large upright dark wooden piano (~1.42m wide, 1.20m tall) with keys, pedals & sheet music."""
    mu.clear_scene()
    mats = mats_lib.get_loot_materials("wooden_piano")
    col = mu.ensure_collection("Wooden_Piano")

    bm_wood = bmesh.new()
    # Main upright body cabinet (W=1.38, D=0.33, Z=0.06..1.17)
    _merge_bm(bm_wood, mu.make_rounded_box(1.38, 0.33, 1.11, bevel=0.008, center=(0.0, 0.08, 0.615)))
    # Bottom plinth rail & side caster blocks
    _merge_bm(bm_wood, mu.make_rounded_box(1.42, 0.37, 0.055, bevel=0.005, center=(0.0, 0.06, 0.028)))
    # Top cornice lid
    _merge_bm(bm_wood, mu.make_rounded_box(1.45, 0.38, 0.038, bevel=0.006, center=(0.0, 0.06, 1.185)))

    # Recessed upper front panel frame & lower knee panel trim
    _merge_bm(bm_wood, mu.make_rounded_box(1.24, 0.022, 0.30, bevel=0.004, center=(0.0, -0.092, 0.96)))
    _merge_bm(bm_wood, mu.make_rounded_box(1.22, 0.018, 0.44, bevel=0.004, center=(0.0, -0.090, 0.36)))

    # Protruding Keybed shelf (Y=-0.27..-0.07, Z=0.66..0.715)
    _merge_bm(bm_wood, mu.make_rounded_box(1.42, 0.25, 0.052, bevel=0.006, center=(0.0, -0.185, 0.688)))
    # Cheek blocks flanking the keyboard
    for sx in (-0.675, 0.675):
        _merge_bm(bm_wood, mu.make_rounded_box(0.065, 0.24, 0.095, bevel=0.006, center=(sx, -0.180, 0.745)))
    # Angled wooden fallboard / key cover lip behind keys
    _merge_bm(bm_wood, mu.make_rounded_box(1.30, 0.045, 0.068, bevel=0.005, center=(0.0, -0.115, 0.755)))

    # Two Front Carved Console Legs + Foot Toe Blocks (X = +-0.635, Y = -0.24)
    for sx in (-0.635, 0.635):
        # Toe block touching Z=0
        _merge_bm(bm_wood, mu.make_rounded_box(0.088, 0.16, 0.065, bevel=0.005, center=(sx, -0.22, 0.032)))
        # Turned leg column
        leg = mu.make_lathe_bmesh(
            [
                (0.026, 0.060),
                (0.038, 0.110),
                (0.024, 0.220),
                (0.032, 0.420),
                (0.044, 0.560),
                (0.038, 0.670),
            ],
            segments=20,
        )
        bmesh.ops.translate(leg, vec=(sx, -0.255, 0.0), verts=leg.verts)
        _merge_bm(bm_wood, leg)

    wood_obj = mu.create_mesh_object("Wooden_Piano_Case", bm_wood, mats["wood_piano"], col)
    mu.smart_uv_project(wood_obj)

    # 2. Keyboard: 52 White Keys & 36 Black Sharp Keys
    bm_white = bmesh.new()
    bm_black = bmesh.new()
    kb_width = 1.26
    n_white = 52
    wk_w = kb_width / n_white
    x0 = -0.5 * kb_width + 0.5 * wk_w

    sharp_after = {0, 2, 3, 5, 6}
    for i in range(n_white):
        kx = x0 + i * wk_w
        wk = mu.make_rounded_box(wk_w * 0.90, 0.145, 0.020, bevel=0.002, segments=1, center=(kx, -0.225, 0.722))
        _merge_bm(bm_white, wk)
        if i < n_white - 1 and (i % 7) in sharp_after:
            bk = mu.make_rounded_box(wk_w * 0.56, 0.092, 0.018, bevel=0.002, segments=1, center=(kx + 0.5 * wk_w, -0.195, 0.738))
            _merge_bm(bm_black, bk)

    white_obj = mu.create_mesh_object("Piano_White_Keys", bm_white, mats["ivory"], col, smooth=False)
    white_obj.parent = wood_obj
    black_obj = mu.create_mesh_object("Piano_Black_Keys", bm_black, mats["ebony"], col, smooth=False)
    black_obj.parent = wood_obj

    # 3. Brass Foot Pedals & Music Desk Shelf
    bm_brass = bmesh.new()
    for px in (-0.068, 0.0, 0.068):
        ped = mu.make_rounded_box(0.026, 0.085, 0.014, bevel=0.003, center=(px, -0.125, 0.048))
        _merge_bm(bm_brass, ped)
    _merge_bm(bm_brass, mu.make_rounded_box(0.46, 0.036, 0.012, bevel=0.002, center=(0.0, -0.118, 0.840)))
    brass_obj = mu.create_mesh_object("Piano_Brass_Hardware", bm_brass, mats["brass"], col)
    brass_obj.parent = wood_obj

    # 4. Aged Sheet Music Page resting on Music Desk
    bm_sheet = mu.make_rounded_box(0.32, 0.004, 0.21, bevel=0.001, center=(0.0, 0.0, 0.0))
    bmesh.ops.rotate(bm_sheet, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-10.0), 3, "X"), verts=bm_sheet.verts)
    bmesh.ops.translate(bm_sheet, vec=(0.0, -0.118, 0.948), verts=bm_sheet.verts)
    sheet_obj = mu.create_mesh_object("Piano_Sheet_Music", bm_sheet, mats["sheet_music"], col)
    mu.planar_front_uv(sheet_obj, -0.16, 0.16, 0.84, 1.055)
    sheet_obj.parent = wood_obj

    mu.pack_and_save(
        os.path.join(out_dir, "wooden_piano.blend"),
        os.path.join(out_dir, "wooden_piano.glb"),
    )


def build_all_loot_assets(base_dir):
    out_dir = os.path.join(base_dir, "models", "loot")

    builders = [
        ("porcelain_cup", build_porcelain_cup),
        ("painted_vase", build_painted_vase),
        ("golden_crown", build_golden_crown),
        ("table_clock", build_table_clock),
        ("retro_radio", build_retro_radio),
        ("crt_tv", build_crt_tv),
        ("gramophone", build_gramophone),
        ("wooden_piano", build_wooden_piano),
    ]
    for name, fn in builders:
        print(f"Building {name}...")
        fn(out_dir)


if __name__ == "__main__":
    build_all_loot_assets(os.getcwd())
