import math
import os
import struct
import zlib
import numpy as np


def _write_png(path, rgb_float):
    """Write an (H, W, 3) float32 [0,1] image to an 8-bit RGB PNG file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    h, w, _ = rgb_float.shape
    arr = np.clip(rgb_float * 255.0, 0, 255).astype(np.uint8)
    raw_rows = b"".join(b"\x00" + arr[y].tobytes() for y in range(h))
    compressed = zlib.compress(raw_rows, level=6)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def _fbm(h, w, scale_pairs, seed=42):
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    w_sum = 0.0
    for idx, (sh, sw) in enumerate(scale_pairs):
        gh, gw = max(2, int(sh)), max(2, int(sw))
        grid = rng.random((gh, gw), dtype=np.float32)
        ys = np.linspace(0, gh, h, endpoint=False)
        xs = np.linspace(0, gw, w, endpoint=False)
        y0 = np.floor(ys).astype(np.int32) % gh
        y1 = (y0 + 1) % gh
        fy = (ys - np.floor(ys)).astype(np.float32)[:, None]
        x0 = np.floor(xs).astype(np.int32) % gw
        x1 = (x0 + 1) % gw
        fx = (xs - np.floor(xs)).astype(np.float32)[None, :]
        fy = fy * fy * (3.0 - 2.0 * fy)
        fx = fx * fx * (3.0 - 2.0 * fx)
        layer = (grid[y0][:, x0] * (1.0 - fx) + grid[y0][:, x1] * fx) * (1.0 - fy) + (
            grid[y1][:, x0] * (1.0 - fx) + grid[y1][:, x1] * fx
        ) * fy
        wgt = 0.5 ** idx
        acc += layer * wgt
        w_sum += wgt
    return np.clip(acc / w_sum, 0.0, 1.0)


def generate_all(out_dir):
    s = 512

    # 1. Checkered Aged Marble Floor (Grand Hall)
    n = _fbm(s, s, [(6, 6), (18, 18), (48, 48)], seed=101)
    y, x = np.mgrid[0:s, 0:s]
    tx = (x // 128) % 2
    ty = (y // 128) % 2
    is_light = (tx ^ ty) == 0
    grout = ((x % 128) < 4) | ((y % 128) < 4)
    veins = 0.5 + 0.5 * np.sin(n * 18.0 + x * 0.03 + y * 0.02)
    light_col = np.array([0.48, 0.45, 0.40], dtype=np.float32) * (0.85 + 0.20 * veins[:, :, None])
    dark_col = np.array([0.14, 0.15, 0.17], dtype=np.float32) * (0.82 + 0.25 * veins[:, :, None])
    col = np.where(is_light[:, :, None], light_col, dark_col)
    col = np.where(grout[:, :, None], np.array([0.07, 0.07, 0.08], dtype=np.float32), col)
    _write_png(os.path.join(out_dir, "mansion_marble_floor.png"), col)

    # 2. Dark Hardwood Planks (Dining, Library, Living Room)
    grain = _fbm(s, s, [(48, 4), (96, 8), (180, 16)], seed=202)
    plank_id = (y // 64)
    seam_y = (y % 64) < 3
    seam_x = ((x + plank_id * 180) % 256) < 3
    rng_p = np.random.default_rng(203)
    plank_tint = rng_p.uniform(0.78, 1.15, size=(8,))[plank_id % 8]
    base_wood = np.array([0.20, 0.12, 0.07], dtype=np.float32)
    col = base_wood[None, None, :] * plank_tint[:, :, None] * (0.78 + 0.35 * grain[:, :, None])
    col = np.where((seam_y | seam_x)[:, :, None], np.array([0.05, 0.03, 0.02], dtype=np.float32), col)
    _write_png(os.path.join(out_dir, "mansion_wood_floor.png"), col)

    # 3. Grimy Lab/Kitchen Tile Floor
    n_lab = _fbm(s, s, [(4, 4), (16, 16), (48, 48)], seed=303)
    tile_seam = ((x % 128) < 4) | ((y % 128) < 4)
    tile_col = np.array([0.24, 0.27, 0.25], dtype=np.float32)[None, None, :] * (0.80 + 0.30 * n_lab[:, :, None])
    tile_col = np.where(tile_seam[:, :, None], np.array([0.08, 0.09, 0.09], dtype=np.float32), tile_col)
    _write_png(os.path.join(out_dir, "lab_tile_floor.png"), tile_col)

    # 4. Mansion Wallpaper + Dark Wood Wainscoting Wall (bottom 35% wood, top 65% striped wallpaper)
    n_wall = _fbm(s, s, [(6, 6), (24, 24), (64, 64)], seed=404)
    v_norm = 1.0 - (y.astype(np.float32) / s)  # 0 at bottom, 1 at top
    stripes = 0.88 + 0.12 * np.sin((x.astype(np.float32) / s) * 2.0 * math.pi * 16.0)
    paper = np.array([0.22, 0.24, 0.21], dtype=np.float32)[None, None, :] * stripes[:, :, None] * (0.82 + 0.28 * n_wall[:, :, None])
    wainscot = np.array([0.14, 0.085, 0.048], dtype=np.float32)[None, None, :] * (0.80 + 0.28 * n_wall[:, :, None])
    chair_rail = (np.abs(v_norm - 0.34) < 0.025)
    col = np.where((v_norm < 0.34)[:, :, None], wainscot, paper)
    col = np.where(chair_rail[:, :, None], np.array([0.19, 0.12, 0.07], dtype=np.float32), col)
    _write_png(os.path.join(out_dir, "mansion_wall_wainscot.png"), col)

    # 5. Lab-Storage Concrete & Grimy Lower Wall
    n_lw = _fbm(s, s, [(4, 4), (16, 16), (48, 48)], seed=505)
    upper = np.array([0.26, 0.29, 0.28], dtype=np.float32)[None, None, :] * (0.80 + 0.32 * n_lw[:, :, None])
    lower = np.array([0.16, 0.19, 0.18], dtype=np.float32)[None, None, :] * (0.78 + 0.32 * n_lw[:, :, None])
    col = np.where((v_norm < 0.38)[:, :, None], lower, upper)
    _write_png(os.path.join(out_dir, "lab_wall.png"), col)

    # 6. Courtyard Cobblestone
    n_cb = _fbm(s, s, [(8, 8), (24, 24), (64, 64)], seed=606)
    cob_seam = ((y % 64) < 4) | (((x + (y // 64) * 32) % 96) < 4)
    cb = np.array([0.20, 0.21, 0.23], dtype=np.float32)[None, None, :] * (0.78 + 0.36 * n_cb[:, :, None])
    cb = np.where(cob_seam[:, :, None], np.array([0.08, 0.08, 0.09], dtype=np.float32), cb)
    _write_png(os.path.join(out_dir, "courtyard_stone.png"), cb)

    # 7. Dark Coffered Ceiling
    n_ceil = _fbm(s, s, [(6, 6), (24, 24)], seed=707)
    beam = ((x % 128) < 12) | ((y % 128) < 12)
    ceil = np.array([0.14, 0.11, 0.09], dtype=np.float32)[None, None, :] * (0.84 + 0.24 * n_ceil[:, :, None])
    ceil = np.where(beam[:, :, None], np.array([0.09, 0.06, 0.04], dtype=np.float32), ceil)
    _write_png(os.path.join(out_dir, "ceiling_dark.png"), ceil)
    print("Generated 7 architectural textures in", out_dir)


if __name__ == "__main__":
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    generate_all(os.path.join(root, "assets", "textures"))
