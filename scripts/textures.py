import math
import numpy as np
import bpy


def _fbm_aniso(h, w, scale_pairs=((4, 4), (8, 8), (16, 16), (32, 32)), seed=42):
    """Fast tileable multi-scale value noise with independent (vertical, horizontal) scales."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    weight_sum = 0.0
    for idx, (sh, sw) in enumerate(scale_pairs):
        gh = max(2, int(sh))
        gw = max(2, int(sw))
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

        row0 = grid[y0][:, x0] * (1.0 - fx) + grid[y0][:, x1] * fx
        row1 = grid[y1][:, x0] * (1.0 - fx) + grid[y1][:, x1] * fx
        layer = row0 * (1.0 - fy) + row1 * fy

        wgt = 0.5 ** idx
        acc += layer * wgt
        weight_sum += wgt
    return np.clip(acc / weight_sum, 0.0, 1.0)


def _fbm(h, w, scales=(8, 16, 32, 64), seed=42):
    """Fast tileable isotropic multi-scale value noise in [0, 1]."""
    return _fbm_aniso(h, w, scale_pairs=[(s, s) for s in scales], seed=seed)


def _image_from_rgba(name, rgba, colorspace="sRGB"):
    """Create and pack a Blender image from an (H, W, 4) float32 array in [0, 1]."""
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    h, w, _ = rgba.shape
    img = bpy.data.images.new(name=name, width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(np.clip(rgba, 0.0, 1.0).astype(np.float32).ravel())
    img.pack()
    return img


def _image_from_gray(name, gray):
    h, w = gray.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, 0] = gray
    rgba[:, :, 1] = gray
    rgba[:, :, 2] = gray
    return _image_from_rgba(name, rgba, colorspace="Non-Color")


def make_worn_metal_textures(prefix, base_rgb, seed=101, size=512, rust_strength=0.65, chip_strength=0.45):
    """Generate Albedo, Roughness, Metallic, and Bump textures for weathered painted metal."""
    n_coarse = _fbm(size, size, scales=(4, 10, 20), seed=seed)
    n_fine = _fbm(size, size, scales=(20, 48, 96, 160), seed=seed + 17)
    # True vertical rust drips: low vertical freq, high horizontal freq!
    streaks = _fbm_aniso(size, size, scale_pairs=((3, 20), (6, 48), (12, 96)), seed=seed + 31)

    # V coordinate from 0 (bottom) to 1 (top)
    v_grad = np.linspace(0.0, 1.0, size, dtype=np.float32)[:, None]

    # Grime stronger near bottom and seams
    bottom_grime = np.clip(1.0 - v_grad * 2.4, 0.0, 1.0) * 0.45
    seam_band = np.exp(-((v_grad - 0.50) / 0.032) ** 2) * 0.45
    top_seam = np.exp(-((v_grad - 0.91) / 0.028) ** 2) * 0.40

    # Vertical drips originating below seams
    drip_mask = np.clip((streaks - 0.56) * 3.2, 0.0, 1.0) * (
        0.55 + 0.45 * np.clip(1.0 - np.abs(v_grad - 0.42) * 2.5, 0.0, 1.0)
    )
    rust_mask = np.clip(
        drip_mask * 0.85 * rust_strength
        + bottom_grime * 0.55
        + seam_band * 0.65
        + top_seam * 0.55
        + np.clip((n_fine - 0.64) * 1.8, 0.0, 0.35),
        0.0,
        1.0,
    )

    # Paint chip mask (sharp thresholded flecks revealing bare steel)
    chip_noise = n_fine * 0.72 + n_coarse * 0.28
    chip_mask = np.clip((chip_noise - (0.76 - 0.14 * chip_strength)) * 14.0, 0.0, 1.0)
    chip_mask = np.maximum(chip_mask, np.clip((seam_band + top_seam) * n_fine - 0.30, 0.0, 1.0))

    base = np.array(base_rgb, dtype=np.float32)[None, None, :]
    dark_paint = base * 0.62
    rust_col = np.array([0.23, 0.10, 0.045], dtype=np.float32)[None, None, :]
    grime_col = np.array([0.11, 0.09, 0.075], dtype=np.float32)[None, None, :]
    steel_col = np.array([0.50, 0.52, 0.55], dtype=np.float32)[None, None, :]

    paint = base * (0.88 + 0.24 * n_coarse[:, :, None])
    paint = paint * (1.0 - 0.30 * bottom_grime[:, :, None]) + dark_paint * (0.30 * bottom_grime[:, :, None])

    col = paint * (1.0 - rust_mask[:, :, None]) + rust_col * rust_mask[:, :, None]
    grime_extra = np.clip((n_coarse - 0.62) * 1.2, 0.0, 0.32)
    col = col * (1.0 - grime_extra[:, :, None]) + grime_col * grime_extra[:, :, None]
    col = col * (1.0 - chip_mask[:, :, None]) + steel_col * chip_mask[:, :, None]

    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = col

    rough = 0.42 + 0.16 * n_fine + 0.34 * rust_mask - 0.22 * chip_mask
    rough = np.clip(rough, 0.18, 0.94)

    metal = 0.28 * (1.0 - rust_mask) + 0.08 * rust_mask
    metal = metal * (1.0 - chip_mask) + 0.92 * chip_mask
    metal = np.clip(metal, 0.05, 0.95)

    bump = 0.5 + 0.16 * (n_fine - 0.5) - 0.22 * chip_mask + 0.12 * rust_mask
    bump = np.clip(bump, 0.0, 1.0)

    return {
        "albedo": _image_from_rgba(f"{prefix}_Albedo", rgba, "sRGB"),
        "roughness": _image_from_gray(f"{prefix}_Rough", rough),
        "metallic": _image_from_gray(f"{prefix}_Metal", metal),
        "bump": _image_from_gray(f"{prefix}_Bump", bump),
    }


def make_bare_metal_textures(prefix, base_rgb=(0.30, 0.32, 0.34), seed=202, size=512, rust_amount=0.35):
    """Worn industrial bare steel/iron for cart and grabber housing."""
    n1 = _fbm(size, size, scales=(6, 16, 48, 96), seed=seed)
    n2 = _fbm(size, size, scales=(24, 64), seed=seed + 9)
    base = np.array(base_rgb, dtype=np.float32)[None, None, :]
    rust = np.array([0.27, 0.12, 0.05], dtype=np.float32)[None, None, :]
    rust_mask = np.clip((n1 - (0.64 - 0.25 * rust_amount)) * 3.0, 0.0, 1.0)

    col = base * (0.76 + 0.38 * n2[:, :, None])
    col = col * (1.0 - rust_mask[:, :, None]) + rust * rust_mask[:, :, None]

    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = col
    rough = np.clip(0.32 + 0.25 * n2 + 0.40 * rust_mask, 0.20, 0.92)
    metal = np.clip(0.88 - 0.70 * rust_mask, 0.12, 0.92)
    bump = np.clip(0.5 + 0.22 * (n2 - 0.5) + 0.15 * rust_mask, 0.0, 1.0)

    return {
        "albedo": _image_from_rgba(f"{prefix}_Albedo", rgba, "sRGB"),
        "roughness": _image_from_gray(f"{prefix}_Rough", rough),
        "metallic": _image_from_gray(f"{prefix}_Metal", metal),
        "bump": _image_from_gray(f"{prefix}_Bump", bump),
    }


def make_wood_textures(prefix, wood_rgb=(0.17, 0.095, 0.05), seed=303, size=512, wear=0.35):
    """Dark aged wood grain with subtle longitudinal fibers and light wear scratches."""
    # Fine longitudinal grain stretched along horizontal (U)
    grain = _fbm_aniso(size, size, scale_pairs=((48, 4), (96, 8), (180, 16)), seed=seed)
    fine = _fbm_aniso(size, size, scale_pairs=((120, 12), (240, 24)), seed=seed + 5)
    scratches_n = _fbm_aniso(size, size, scale_pairs=((18, 6), (48, 12)), seed=seed + 19)

    rings = 0.5 + 0.5 * np.sin(grain * 18.0 + fine * 2.0)
    base = np.array(wood_rgb, dtype=np.float32)[None, None, :]
    dark = base * 0.62
    light_scratch = np.array([0.42, 0.30, 0.18], dtype=np.float32)[None, None, :]

    col = dark * (1.0 - rings[:, :, None]) + base * rings[:, :, None]
    col = col * (0.88 + 0.22 * fine[:, :, None])

    # Crisp fine wear scratches rather than large blobs
    scratches = np.clip((scratches_n - (0.76 - 0.08 * wear)) * 12.0, 0.0, 1.0) * 0.38
    col = col * (1.0 - scratches[:, :, None]) + light_scratch * scratches[:, :, None]

    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = col
    rough = np.clip(0.36 + 0.18 * (1.0 - rings) + 0.22 * scratches, 0.25, 0.85)
    bump = np.clip(0.5 + 0.12 * (rings - 0.5) - 0.18 * scratches, 0.0, 1.0)

    return {
        "albedo": _image_from_rgba(f"{prefix}_Albedo", rgba, "sRGB"),
        "roughness": _image_from_gray(f"{prefix}_Rough", rough),
        "bump": _image_from_gray(f"{prefix}_Bump", bump),
    }


def _draw_rose_cluster(col, u_grid, v_grid, cu, cv, scale=0.10):
    """Paint a stylized vintage rose & leaves onto a texture array."""
    du = (u_grid - cu)
    du = np.where(du > 0.5, du - 1.0, np.where(du < -0.5, du + 1.0, du)) * 1.65
    dv = v_grid - cv
    r = np.sqrt(du * du + dv * dv) / scale
    ang = np.arctan2(dv, du)

    # Green leaves behind rose
    for la in (0.6, 2.5, 4.3, 5.4):
        da = np.arctan2(np.sin(ang - la), np.cos(ang - la))
        leaf = np.exp(-((r - 0.92) / 0.24) ** 2) * np.exp(-(da / 0.28) ** 2)
        leaf_col = np.array([0.22, 0.40, 0.20], dtype=np.float32)[None, None, :]
        m = np.clip((leaf - 0.25) * 3.0, 0.0, 1.0)[:, :, None]
        col[:] = col * (1.0 - m) + leaf_col * m

    # Rose outer pink petals
    petal_wave = 1.0 + 0.18 * np.cos(ang * 5.0)
    outer = np.clip((0.76 * petal_wave - r) * 14.0, 0.0, 1.0)
    pink = np.array([0.84, 0.42, 0.46], dtype=np.float32)[None, None, :]
    m = outer[:, :, None]
    col[:] = col * (1.0 - m) + pink * m

    # Inner deep crimson petals
    inner_wave = 1.0 + 0.22 * np.sin(ang * 4.0 + 0.5)
    inner = np.clip((0.44 * inner_wave - r) * 16.0, 0.0, 1.0)
    crimson = np.array([0.66, 0.18, 0.24], dtype=np.float32)[None, None, :]
    m2 = inner[:, :, None]
    col[:] = col * (1.0 - m2) + crimson * m2

    # Tiny cream highlight center
    center = np.clip((0.16 - r) * 18.0, 0.0, 1.0)[:, :, None]
    cream = np.array([0.95, 0.85, 0.72], dtype=np.float32)[None, None, :]
    col[:] = col * (1.0 - center) + cream * center


def make_porcelain_textures(prefix, is_vase=False, size=512):
    """Creamy vintage porcelain with painted roses, gold rim, and (for vase) cobalt scrollwork."""
    n = _fbm(size, size, scales=(8, 24, 64), seed=404 if not is_vase else 409)
    vs = np.linspace(0.0, 1.0, size, dtype=np.float32)[:, None]
    us = np.linspace(0.0, 1.0, size, dtype=np.float32)[None, :]
    u_grid = np.broadcast_to(us, (size, size))
    v_grid = np.broadcast_to(vs, (size, size))

    cream = np.array([0.93, 0.90, 0.84], dtype=np.float32)[None, None, :]
    aged = np.array([0.80, 0.75, 0.66], dtype=np.float32)[None, None, :]
    col = cream * (0.94 + 0.08 * n[:, :, None])
    # Subtle vintage stain near bottom/top
    stain = np.clip((n - 0.62) * 1.4, 0.0, 0.35)[:, :, None]
    col = col * (1.0 - stain) + aged * stain

    gold = np.array([0.78, 0.62, 0.26], dtype=np.float32)[None, None, :]

    if is_vase:
        # Cobalt blue ornamental collar & foot bands
        cobalt = np.array([0.16, 0.26, 0.56], dtype=np.float32)[None, None, :]
        wave = 0.03 * np.sin(u_grid * 2.0 * math.pi * 8.0)
        top_band = np.clip((v_grid - (0.76 + wave)) * 40.0, 0.0, 1.0) * (1.0 - np.clip((v_grid - 0.94) * 40.0, 0.0, 1.0))
        bot_band = np.clip((0.16 + wave - v_grid) * 40.0, 0.0, 1.0)
        blue_m = np.clip(top_band + bot_band, 0.0, 1.0)[:, :, None]
        col = col * (1.0 - blue_m) + cobalt * blue_m

        # Gold border trim lines
        trim1 = np.exp(-((v_grid - (0.755 + wave)) / 0.008) ** 2)
        trim2 = np.exp(-((v_grid - (0.165 + wave)) / 0.008) ** 2)
        trim3 = np.exp(-((v_grid - 0.96) / 0.012) ** 2)
        gm = np.clip(trim1 + trim2 + trim3, 0.0, 1.0)[:, :, None]
        col = col * (1.0 - gm) + gold * gm

        # Floral bouquets front & back
        for cu in (0.25, 0.75):
            _draw_rose_cluster(col, u_grid, v_grid, cu, 0.46, scale=0.095)
            _draw_rose_cluster(col, u_grid, v_grid, (cu + 0.07) % 1.0, 0.54, scale=0.065)
            _draw_rose_cluster(col, u_grid, v_grid, (cu - 0.07) % 1.0, 0.41, scale=0.06)
    else:
        # Teacup: gold rim & foot band + delicate rose sprigs around bowl
        rim = np.exp(-((v_grid - 0.96) / 0.014) ** 2)
        foot = np.exp(-((v_grid - 0.06) / 0.012) ** 2)
        gm = np.clip(rim + foot, 0.0, 1.0)[:, :, None]
        col = col * (1.0 - gm) + gold * gm
        for cu in (0.15, 0.45, 0.75):
            _draw_rose_cluster(col, u_grid, v_grid, cu, 0.56, scale=0.085)

    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = col
    rough = np.clip(0.11 + 0.07 * n, 0.08, 0.28)
    return {
        "albedo": _image_from_rgba(f"{prefix}_Albedo", rgba, "sRGB"),
        "roughness": _image_from_gray(f"{prefix}_Rough", rough),
    }


def make_clock_dial_texture(size=512):
    """Aged cream mantel clock face with 12 hour markers and 60 minute ticks."""
    n = _fbm(size, size, scales=(6, 16, 48), seed=505)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    cx = (x / (size - 1)) * 2.0 - 1.0
    cy = (y / (size - 1)) * 2.0 - 1.0
    r = np.sqrt(cx * cx + cy * cy)
    ang = np.arctan2(cx, cy)  # 0 at top (+Y)

    cream = np.array([0.88, 0.83, 0.72], dtype=np.float32)[None, None, :]
    edge_stain = np.array([0.55, 0.46, 0.34], dtype=np.float32)[None, None, :]
    ink = np.array([0.12, 0.10, 0.09], dtype=np.float32)[None, None, :]

    vig = np.clip((r - 0.55) * 1.3, 0.0, 0.7)[:, :, None]
    col = cream * (0.92 + 0.12 * n[:, :, None])
    col = col * (1.0 - vig) + edge_stain * vig

    # Outer & inner circular tracks
    ring1 = np.exp(-((r - 0.86) / 0.015) ** 2)
    ring2 = np.exp(-((r - 0.78) / 0.008) ** 2)
    ring3 = np.exp(-((r - 0.20) / 0.008) ** 2)

    # 12 hour ticks
    hour_a = np.abs(np.sin(ang * 6.0))
    hour_ticks = (hour_a < 0.06) * ((r > 0.66) & (r < 0.84)).astype(np.float32)
    # 60 minute ticks
    min_a = np.abs(np.sin(ang * 30.0))
    min_ticks = (min_a < 0.12) * ((r > 0.79) & (r < 0.85)).astype(np.float32)

    marks = np.clip(ring1 + ring2 + ring3 + hour_ticks + min_ticks, 0.0, 1.0)[:, :, None]
    col = col * (1.0 - marks) + ink * marks

    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = col
    return _image_from_rgba("ClockDial_Albedo", rgba, "sRGB")


def make_radio_grille_texture(size=512):
    """Woven vintage speaker fabric texture."""
    n = _fbm(size, size, scales=(4, 16, 48), seed=606)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    wx = 0.5 + 0.5 * np.sin(x * (2.0 * math.pi / 8.0))
    wy = 0.5 + 0.5 * np.sin(y * (2.0 * math.pi / 8.0))
    weave = 0.6 * wx + 0.4 * wy

    tan = np.array([0.62, 0.55, 0.44], dtype=np.float32)[None, None, :]
    dark = np.array([0.24, 0.20, 0.16], dtype=np.float32)[None, None, :]
    col = dark * (1.0 - weave[:, :, None]) + tan * weave[:, :, None]
    col *= (0.82 + 0.25 * n[:, :, None])

    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = col
    bump = np.clip(weave, 0.0, 1.0)
    return {
        "albedo": _image_from_rgba("RadioGrille_Albedo", rgba, "sRGB"),
        "bump": _image_from_gray("RadioGrille_Bump", bump),
    }


def make_crt_screen_texture(size=512):
    """Dark dusty curved CRT glass texture with faint scanlines."""
    n = _fbm(size, size, scales=(6, 24), seed=707)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    cx = (x / (size - 1)) * 2.0 - 1.0
    cy = (y / (size - 1)) * 2.0 - 1.0
    r2 = cx * cx + cy * cy

    center = np.array([0.24, 0.30, 0.30], dtype=np.float32)[None, None, :]
    edge = np.array([0.07, 0.09, 0.10], dtype=np.float32)[None, None, :]
    falloff = np.clip(r2 * 0.65, 0.0, 1.0)[:, :, None]
    col = center * (1.0 - falloff) + edge * falloff

    scan = 0.94 + 0.06 * np.sin(y * 1.6)
    col *= scan[:, :, None] * (0.94 + 0.10 * n[:, :, None])

    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = col
    return _image_from_rgba("CRTScreen_Albedo", rgba, "sRGB")


def make_sheet_music_texture(size=512):
    """Aged parchment sheet music for the piano stand."""
    n = _fbm(size, size, scales=(4, 16, 48), seed=808)
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    u = x / (size - 1)
    v = y / (size - 1)

    paper = np.array([0.82, 0.75, 0.56], dtype=np.float32)[None, None, :]
    burn = np.array([0.44, 0.34, 0.20], dtype=np.float32)[None, None, :]
    ink = np.array([0.16, 0.12, 0.08], dtype=np.float32)[None, None, :]

    edge_d = np.maximum(np.abs(u - 0.5), np.abs(v - 0.5)) * 2.0
    stain = np.clip((edge_d - 0.65) * 1.8 + (n - 0.55) * 0.5, 0.0, 0.6)[:, :, None]
    col = paper * (1.0 - stain) + burn * stain

    # Musical staff lines
    margin = (u > 0.10) & (u < 0.90) & (v > 0.12) & (v < 0.85)
    staff = np.zeros_like(u)
    for base_v in (0.22, 0.42, 0.62, 0.76):
        for k in range(5):
            lv = base_v + k * 0.015
            staff = np.maximum(staff, np.exp(-((v - lv) / 0.0025) ** 2))
    # Some note dots along staffs
    notes = ((np.sin(u * 90.0) > 0.94) & (np.sin(v * 140.0) > 0.88)).astype(np.float32)
    ink_m = np.clip((staff * 0.75 + notes * 0.9) * margin.astype(np.float32), 0.0, 1.0)[:, :, None]
    col = col * (1.0 - ink_m) + ink * ink_m

    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = col
    return _image_from_rgba("SheetMusic_Albedo", rgba, "sRGB")
