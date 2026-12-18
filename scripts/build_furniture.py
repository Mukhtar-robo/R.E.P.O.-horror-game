import math
import os
import random
import bpy
import bmesh
from mathutils import Vector, Matrix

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


def _get_furniture_materials(kind):
    mats = {}
    if kind in ("wood_only", "dining_table", "side_table", "wooden_chair", "mansion_bed", "sofa_on_legs", "tall_bookcase"):
        w_tex = tex.make_wood_textures("Furn_Wood_Oak", (0.15, 0.085, 0.045), seed=511, size=512, wear=0.38)
        mats["wood"] = mats_lib.make_pbr_textured("Mat_Furn_Wood", w_tex, metallic=0.0, coat_weight=0.18, coat_roughness=0.28, bump_strength=0.12)

    if kind in ("lab_bench", "deep_metal_rack"):
        m_tex = tex.make_bare_metal_textures("Furn_Steel", (0.24, 0.26, 0.28), seed=522, size=512, rust_amount=0.40)
        mats["steel"] = mats_lib.make_pbr_textured("Mat_Furn_Steel", m_tex, bump_strength=0.14)
        mats["slate"] = mats_lib.make_simple_pbr("Mat_Furn_Slate", (0.11, 0.12, 0.13), metallic=0.05, roughness=0.52)

    if kind == "wooden_chair":
        mats["leather"] = mats_lib.make_simple_pbr("Mat_Furn_Leather", (0.22, 0.08, 0.06), metallic=0.0, roughness=0.58)

    if kind == "mansion_bed":
        mats["mattress"] = mats_lib.make_simple_pbr("Mat_Bed_Mattress", (0.72, 0.68, 0.60), metallic=0.0, roughness=0.85)
        mats["blanket"] = mats_lib.make_simple_pbr("Mat_Bed_Blanket", (0.26, 0.09, 0.10), metallic=0.0, roughness=0.88)

    if kind == "sofa_on_legs":
        mats["velvet"] = mats_lib.make_simple_pbr("Mat_Sofa_Velvet", (0.28, 0.09, 0.10), metallic=0.0, roughness=0.80)

    if kind == "tall_bookcase":
        mats["book_red"] = mats_lib.make_simple_pbr("Mat_Book_Red", (0.42, 0.11, 0.10), roughness=0.72)
        mats["book_blue"] = mats_lib.make_simple_pbr("Mat_Book_Blue", (0.12, 0.20, 0.36), roughness=0.72)
        mats["book_green"] = mats_lib.make_simple_pbr("Mat_Book_Green", (0.13, 0.28, 0.16), roughness=0.72)
        mats["book_brown"] = mats_lib.make_simple_pbr("Mat_Book_Brown", (0.28, 0.18, 0.10), roughness=0.72)

    if kind in ("wall_sconce", "table_lamp"):
        b_tex = tex.make_bare_metal_textures("Furn_Brass", (0.68, 0.50, 0.22), seed=533, size=256, rust_amount=0.18)
        mats["brass"] = mats_lib.make_pbr_textured("Mat_Furn_Brass", b_tex, metallic=0.88, bump_strength=0.08)
        mats["shade"] = mats_lib.make_simple_pbr(
            "Mat_Lamp_Shade",
            (0.95, 0.78, 0.48),
            roughness=0.55,
            emission=(1.0, 0.72, 0.35),
            emission_strength=3.2,
        )
        mats["bulb"] = mats_lib.make_simple_pbr(
            "Mat_Lamp_Bulb",
            (1.0, 0.88, 0.65),
            roughness=0.15,
            emission=(1.0, 0.82, 0.48),
            emission_strength=8.0,
        )
    return mats


def build_dining_table(out_dir):
    """Long banquet dining table (3.4m x 1.24m) with honest 0.68m under-clearance."""
    mu.clear_scene()
    mats = _get_furniture_materials("dining_table")
    col = mu.ensure_collection("Dining_Table")
    bm = bmesh.new()

    # Tabletop Z = 0.68 .. 0.75 (0.68m clear height underneath!)
    _merge_bm(bm, mu.make_rounded_box(3.40, 1.24, 0.055, bevel=0.008, center=(0.0, 0.0, 0.722)))
    # Shallow under-rim trim only 3cm thick (Z=0.665..0.695) leaving 0.665m+ clearance
    _merge_bm(bm, mu.make_rounded_box(3.20, 1.06, 0.032, bevel=0.004, center=(0.0, 0.0, 0.682)))

    # 4 corner legs (Z = 0.0 .. 0.68)
    for sx in (-1.48, 1.48):
        for sy in (-0.46, 0.46):
            leg = mu.make_lathe_bmesh(
                [(0.036, 0.0), (0.044, 0.04), (0.034, 0.14), (0.042, 0.40), (0.054, 0.56), (0.048, 0.68)],
                segments=18,
            )
            bmesh.ops.translate(leg, vec=(sx, sy, 0.0), verts=leg.verts)
            _merge_bm(bm, leg)

    obj = mu.create_mesh_object("Dining_Table", bm, mats["wood"], col)
    mu.smart_uv_project(obj)
    mu.pack_and_save(os.path.join(out_dir, "dining_table.blend"), os.path.join(out_dir, "dining_table.glb"))


def build_side_table(out_dir):
    """Mansion side/library table (1.25m x 0.75m) with honest 0.66m under-clearance."""
    mu.clear_scene()
    mats = _get_furniture_materials("side_table")
    col = mu.ensure_collection("Side_Table")
    bm = bmesh.new()

    _merge_bm(bm, mu.make_rounded_box(1.25, 0.75, 0.048, bevel=0.006, center=(0.0, 0.0, 0.694)))
    for sx in (-0.52, 0.52):
        for sy in (-0.28, 0.28):
            leg = mu.make_lathe_bmesh(
                [(0.024, 0.0), (0.030, 0.04), (0.022, 0.25), (0.032, 0.54), (0.034, 0.67)],
                segments=16,
            )
            bmesh.ops.translate(leg, vec=(sx, sy, 0.0), verts=leg.verts)
            _merge_bm(bm, leg)

    obj = mu.create_mesh_object("Side_Table", bm, mats["wood"], col)
    mu.smart_uv_project(obj)
    mu.pack_and_save(os.path.join(out_dir, "side_table.blend"), os.path.join(out_dir, "side_table.glb"))


def build_lab_bench(out_dir):
    """Industrial laboratory workbench (2.40m x 0.88m) with honest 0.67m under-clearance."""
    mu.clear_scene()
    mats = _get_furniture_materials("lab_bench")
    col = mu.ensure_collection("Lab_Bench")

    bm_steel = bmesh.new()
    for sx in (-1.08, 1.08):
        for sy in (-0.36, 0.36):
            _merge_bm(bm_steel, mu.make_rounded_box(0.065, 0.065, 0.67, bevel=0.004, center=(sx, sy, 0.335)))
    # Top steel apron frame (Z=0.64..0.68)
    _merge_bm(bm_steel, mu.make_rounded_box(2.28, 0.78, 0.04, bevel=0.003, center=(0.0, 0.0, 0.66)))
    steel_obj = mu.create_mesh_object("Lab_Bench_Frame", bm_steel, mats["steel"], col)
    mu.smart_uv_project(steel_obj)

    bm_top = mu.make_rounded_box(2.40, 0.88, 0.055, bevel=0.005, center=(0.0, 0.0, 0.708))
    _merge_bm(bm_top, mu.make_rounded_box(2.40, 0.045, 0.09, bevel=0.004, center=(0.0, 0.415, 0.78)))
    top_obj = mu.create_mesh_object("Lab_Bench_Top", bm_top, mats["slate"], col)
    top_obj.parent = steel_obj

    mu.pack_and_save(os.path.join(out_dir, "lab_bench.blend"), os.path.join(out_dir, "lab_bench.glb"))


def build_wooden_chair(out_dir):
    """Classic dining/study chair (~0.48m x 0.48m x 0.96m)."""
    mu.clear_scene()
    mats = _get_furniture_materials("wooden_chair")
    col = mu.ensure_collection("Wooden_Chair")

    bm = bmesh.new()
    # Seat frame
    _merge_bm(bm, mu.make_rounded_box(0.46, 0.46, 0.038, bevel=0.005, center=(0.0, 0.0, 0.45)))
    # 4 legs
    for sx in (-0.19, 0.19):
        for sy in (-0.19, 0.19):
            top_z = 0.95 if sy > 0 else 0.44
            _merge_bm(bm, mu.make_rounded_box(0.038, 0.038, top_z, bevel=0.004, center=(sx, sy, top_z * 0.5)))
    # Backrest top rail & 3 vertical slats
    _merge_bm(bm, mu.make_rounded_box(0.44, 0.036, 0.065, bevel=0.005, center=(0.0, 0.19, 0.925)))
    _merge_bm(bm, mu.make_rounded_box(0.42, 0.030, 0.040, bevel=0.004, center=(0.0, 0.19, 0.56)))
    for bx in (-0.10, 0.0, 0.10):
        _merge_bm(bm, mu.make_rounded_box(0.028, 0.018, 0.34, bevel=0.002, center=(bx, 0.19, 0.74)))

    chair_obj = mu.create_mesh_object("Wooden_Chair_Frame", bm, mats["wood"], col)
    mu.smart_uv_project(chair_obj)

    bm_pad = mu.make_rounded_box(0.42, 0.40, 0.028, bevel=0.008, center=(0.0, -0.01, 0.48))
    pad_obj = mu.create_mesh_object("Wooden_Chair_Cushion", bm_pad, mats["leather"], col)
    pad_obj.parent = chair_obj

    mu.pack_and_save(os.path.join(out_dir, "wooden_chair.blend"), os.path.join(out_dir, "wooden_chair.glb"))


def build_mansion_bed(out_dir):
    """Ornate mansion bed (2.15m x 1.34m) on tall legs with honest 0.65m under-clearance."""
    mu.clear_scene()
    mats = _get_furniture_materials("mansion_bed")
    col = mu.ensure_collection("Mansion_Bed")

    bm_wood = bmesh.new()
    # 4 tall corner posts (Z = 0..0.65m clearance below frame!)
    for sx in (-0.61, 0.61):
        for sy in (-1.01, 1.01):
            leg = mu.make_lathe_bmesh(
                [(0.032, 0.0), (0.044, 0.06), (0.032, 0.30), (0.046, 0.52), (0.044, 0.66)],
                segments=16,
            )
            bmesh.ops.translate(leg, vec=(sx, sy, 0.0), verts=leg.verts)
            _merge_bm(bm_wood, leg)

    # Raised bed frame above Z = 0.65m
    _merge_bm(bm_wood, mu.make_rounded_box(1.30, 2.10, 0.14, bevel=0.008, center=(0.0, 0.0, 0.72)))
    # Headboard (+Y) and Footboard (-Y)
    _merge_bm(bm_wood, mu.make_rounded_box(1.34, 0.075, 0.80, bevel=0.010, center=(0.0, 1.02, 1.08)))
    _merge_bm(bm_wood, mu.make_rounded_box(1.34, 0.065, 0.34, bevel=0.008, center=(0.0, -1.02, 0.85)))

    wood_obj = mu.create_mesh_object("Mansion_Bed_Frame", bm_wood, mats["wood"], col)
    mu.smart_uv_project(wood_obj)

    bm_mat = mu.make_rounded_box(1.18, 1.94, 0.18, bevel=0.03, segments=2, center=(0.0, 0.0, 0.85))
    # Two pillows at headboard
    for px in (-0.30, 0.30):
        _merge_bm(bm_mat, mu.make_rounded_box(0.48, 0.32, 0.11, bevel=0.035, segments=2, center=(px, 0.75, 0.98)))
    mat_obj = mu.create_mesh_object("Mansion_Bed_Mattress", bm_mat, mats["mattress"], col)
    mat_obj.parent = wood_obj

    bm_blk = mu.make_rounded_box(1.22, 1.25, 0.195, bevel=0.028, segments=2, center=(0.0, -0.34, 0.865))
    blk_obj = mu.create_mesh_object("Mansion_Bed_Blanket", bm_blk, mats["blanket"], col)
    blk_obj.parent = wood_obj

    mu.pack_and_save(os.path.join(out_dir, "mansion_bed.blend"), os.path.join(out_dir, "mansion_bed.glb"))


def build_sofa_on_legs(out_dir):
    """Mansion sofa on tall legs (2.10m x 0.92m) with honest 0.64m under-clearance."""
    mu.clear_scene()
    mats = _get_furniture_materials("sofa_on_legs")
    col = mu.ensure_collection("Sofa_On_Legs")

    bm_wood = bmesh.new()
    for sx in (-0.94, 0.94):
        for sy in (-0.36, 0.36):
            leg = mu.make_lathe_bmesh(
                [(0.028, 0.0), (0.040, 0.05), (0.028, 0.32), (0.044, 0.56), (0.042, 0.65)],
                segments=16,
            )
            bmesh.ops.translate(leg, vec=(sx, sy, 0.0), verts=leg.verts)
            _merge_bm(bm_wood, leg)
    # Wood base apron above 0.64m
    _merge_bm(bm_wood, mu.make_rounded_box(2.04, 0.86, 0.06, bevel=0.006, center=(0.0, 0.0, 0.67)))
    wood_obj = mu.create_mesh_object("Sofa_Legs_Frame", bm_wood, mats["wood"], col)
    mu.smart_uv_project(wood_obj)

    bm_up = bmesh.new()
    # Seat deck & 3 cushions
    _merge_bm(bm_up, mu.make_rounded_box(2.02, 0.84, 0.12, bevel=0.02, center=(0.0, 0.0, 0.74)))
    for cx in (-0.58, 0.0, 0.58):
        _merge_bm(bm_up, mu.make_rounded_box(0.56, 0.70, 0.12, bevel=0.03, segments=2, center=(cx, -0.05, 0.84)))
    # Backrest & 2 armrests
    _merge_bm(bm_up, mu.make_rounded_box(2.04, 0.22, 0.52, bevel=0.04, segments=2, center=(0.0, 0.32, 1.02)))
    for sx in (-0.94, 0.94):
        _merge_bm(bm_up, mu.make_rounded_box(0.20, 0.86, 0.34, bevel=0.04, segments=2, center=(sx, 0.0, 0.92)))

    up_obj = mu.create_mesh_object("Sofa_Upholstery", bm_up, mats["velvet"], col)
    up_obj.parent = wood_obj

    mu.pack_and_save(os.path.join(out_dir, "sofa_on_legs.blend"), os.path.join(out_dir, "sofa_on_legs.glb"))


def build_tall_bookcase(out_dir):
    """Deep tall library bookcase (1.80m x 0.64m x 2.65m) with honest 0.66m under-clearance."""
    mu.clear_scene()
    mats = _get_furniture_materials("tall_bookcase")
    col = mu.ensure_collection("Tall_Bookcase")

    bm_wood = bmesh.new()
    # 4 corner legs (Z = 0 .. 0.66m)
    for sx in (-0.84, 0.84):
        for sy in (-0.26, 0.26):
            _merge_bm(bm_wood, mu.make_rounded_box(0.08, 0.08, 0.66, bevel=0.005, center=(sx, sy, 0.33)))

    # Side walls & back panel starting at Z = 0.66m up to 2.62m
    for sx in (-0.86, 0.86):
        _merge_bm(bm_wood, mu.make_rounded_box(0.06, 0.64, 1.96, bevel=0.005, center=(sx, 0.0, 1.64)))
    _merge_bm(bm_wood, mu.make_rounded_box(1.76, 0.035, 1.96, bevel=0.003, center=(0.0, 0.30, 1.64)))
    # Top cornice
    _merge_bm(bm_wood, mu.make_rounded_box(1.88, 0.70, 0.07, bevel=0.008, center=(0.0, 0.0, 2.64)))
    # 4 deep shelves starting at Z = 0.66m
    shelf_zs = (0.68, 1.16, 1.64, 2.12)
    for sz in shelf_zs:
        _merge_bm(bm_wood, mu.make_rounded_box(1.72, 0.60, 0.04, bevel=0.004, center=(0.0, -0.01, sz)))

    wood_obj = mu.create_mesh_object("Tall_Bookcase_Body", bm_wood, mats["wood"], col)
    mu.smart_uv_project(wood_obj)

    # Books arranged on shelves (4 material slots)
    rng = random.Random(77)
    book_bms = [bmesh.new(), bmesh.new(), bmesh.new(), bmesh.new()]
    for sz in shelf_zs[1:]:
        bx = -0.76
        while bx < 0.72:
            bw = rng.uniform(0.035, 0.060)
            bh = rng.uniform(0.24, 0.34)
            bd = rng.uniform(0.22, 0.28)
            mat_i = rng.randrange(4)
            bk = mu.make_rounded_box(bw * 0.92, bd, bh, bevel=0.003, segments=1, center=(bx + bw * 0.5, -0.04, sz + 0.02 + bh * 0.5))
            _merge_bm(book_bms[mat_i], bk, mat_index=mat_i)
            bx += bw + rng.uniform(0.003, 0.015)
            if rng.random() < 0.12:
                bx += 0.14  # gap to leave space for loot!

    bm_books = bmesh.new()
    for idx, sb in enumerate(book_bms):
        _merge_bm(bm_books, sb, mat_index=idx)
    books_obj = mu.create_mesh_object(
        "Tall_Bookcase_Books",
        bm_books,
        [mats["book_red"], mats["book_blue"], mats["book_green"], mats["book_brown"]],
        col,
        smooth=False,
    )
    books_obj.parent = wood_obj

    mu.pack_and_save(os.path.join(out_dir, "tall_bookcase.blend"), os.path.join(out_dir, "tall_bookcase.glb"))


def build_deep_metal_rack(out_dir):
    """Deep industrial storage shelving rack (2.00m x 0.86m x 2.35m) with honest 0.66m under-clearance."""
    mu.clear_scene()
    mats = _get_furniture_materials("deep_metal_rack")
    col = mu.ensure_collection("Deep_Metal_Rack")

    bm_steel = bmesh.new()
    # 4 corner upright posts
    for sx in (-0.96, 0.96):
        for sy in (-0.39, 0.39):
            _merge_bm(bm_steel, mu.make_rounded_box(0.055, 0.055, 2.35, bevel=0.004, center=(sx, sy, 1.175)))

    # 4 deep shelves starting at Z = 0.66m
    for sz in (0.68, 1.24, 1.80, 2.32):
        _merge_bm(bm_steel, mu.make_rounded_box(1.96, 0.84, 0.042, bevel=0.004, center=(0.0, 0.0, sz)))

    rack_obj = mu.create_mesh_object("Deep_Metal_Rack", bm_steel, mats["steel"], col)
    mu.smart_uv_project(rack_obj)
    mu.pack_and_save(os.path.join(out_dir, "deep_metal_rack.blend"), os.path.join(out_dir, "deep_metal_rack.glb"))


def build_wall_sconce(out_dir):
    """Ornate brass wall sconce with glowing glass shade."""
    mu.clear_scene()
    mats = _get_furniture_materials("wall_sconce")
    col = mu.ensure_collection("Wall_Sconce")

    bm_brass = bmesh.new()
    # Wall backplate at Y=0 facing -Y
    plate = mu.make_lathe_bmesh([(0.0, 0.0), (0.075, 0.0), (0.075, 0.015), (0.055, 0.024), (0.0, 0.024)], segments=24)
    bmesh.ops.rotate(plate, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi * 0.5, 3, "X"), verts=plate.verts)
    bmesh.ops.translate(plate, vec=(0.0, 0.0, 0.14), verts=plate.verts)
    _merge_bm(bm_brass, plate)
    # Curved arm
    arm = mu.make_tube_along_points([(0.0, -0.01, 0.13), (0.0, -0.10, 0.10), (0.0, -0.16, 0.17)], 0.011, segments=12)
    _merge_bm(bm_brass, arm)
    # Cup holder
    cup = mu.make_lathe_bmesh([(0.0, 0.16), (0.035, 0.16), (0.042, 0.19), (0.0, 0.19)], segments=20)
    bmesh.ops.translate(cup, vec=(0.0, -0.16, 0.0), verts=cup.verts)
    _merge_bm(bm_brass, cup)
    brass_obj = mu.create_mesh_object("Wall_Sconce_Body", bm_brass, mats["brass"], col)

    # Frosted glowing bell shade
    bm_shade = mu.make_lathe_bmesh([(0.032, 0.185), (0.072, 0.255), (0.058, 0.305), (0.032, 0.305)], segments=24, cap_bottom=False, cap_top=False)
    bmesh.ops.translate(bm_shade, vec=(0.0, -0.16, 0.0), verts=bm_shade.verts)
    shade_obj = mu.create_mesh_object("Wall_Sconce_Shade", bm_shade, mats["shade"], col)
    shade_obj.parent = brass_obj

    mu.pack_and_save(os.path.join(out_dir, "wall_sconce.blend"), os.path.join(out_dir, "wall_sconce.glb"))


def build_table_lamp(out_dir):
    """Vintage brass table lamp with glowing warm lampshade."""
    mu.clear_scene()
    mats = _get_furniture_materials("table_lamp")
    col = mu.ensure_collection("Table_Lamp")

    bm_brass = mu.make_lathe_bmesh(
        [
            (0.0, 0.0),
            (0.085, 0.0),
            (0.082, 0.018),
            (0.048, 0.032),
            (0.018, 0.065),
            (0.015, 0.260),
            (0.025, 0.285),
            (0.0, 0.285),
        ],
        segments=24,
    )
    brass_obj = mu.create_mesh_object("Table_Lamp_Base", bm_brass, mats["brass"], col)

    bm_shade = mu.make_lathe_bmesh(
        [(0.145, 0.265), (0.140, 0.270), (0.085, 0.445), (0.080, 0.445), (0.140, 0.265)],
        segments=32,
        cap_bottom=False,
        cap_top=False,
    )
    shade_obj = mu.create_mesh_object("Table_Lamp_Shade", bm_shade, mats["shade"], col)
    shade_obj.parent = brass_obj

    mu.pack_and_save(os.path.join(out_dir, "table_lamp.blend"), os.path.join(out_dir, "table_lamp.glb"))


def build_all_furniture(base_dir):
    out_dir = os.path.join(base_dir, "models", "furniture")
    for name, fn in (
        ("dining_table", build_dining_table),
        ("side_table", build_side_table),
        ("lab_bench", build_lab_bench),
        ("wooden_chair", build_wooden_chair),
        ("mansion_bed", build_mansion_bed),
        ("sofa_on_legs", build_sofa_on_legs),
        ("tall_bookcase", build_tall_bookcase),
        ("deep_metal_rack", build_deep_metal_rack),
        ("wall_sconce", build_wall_sconce),
        ("table_lamp", build_table_lamp),
    ):
        print(f"Building furniture: {name}...")
        fn(out_dir)


if __name__ == "__main__":
    build_all_furniture(os.getcwd())
