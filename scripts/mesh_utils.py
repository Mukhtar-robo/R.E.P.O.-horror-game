import math
import os
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler


def clear_scene():
    """Remove all objects, meshes, materials, images, and lights from the scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)


def ensure_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_obj(obj, collection=None):
    target = collection or bpy.context.scene.collection
    if obj.name not in target.objects:
        target.objects.link(obj)
    return obj


def create_mesh_object(name, bm, material=None, collection=None, smooth=True):
    """Create a Blender object from a BMesh, auto-generate clean UVs, and free BMesh."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    obj = bpy.data.objects.new(name, mesh)
    link_obj(obj, collection)

    if material is not None:
        if isinstance(material, (list, tuple)):
            for m in material:
                obj.data.materials.append(m)
        else:
            obj.data.materials.append(material)

    return obj


def smart_uv_project(obj, angle_limit=66.0, island_margin=0.02):
    """Project clean UVs onto an object without requiring UI viewport context."""
    mesh = obj.data
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")
    uv_layer = mesh.uv_layers.active.data

    # Triplanar / box projection in object space normalized by bounding box
    verts = mesh.vertices
    if not verts:
        return
    xs = [v.co.x for v in verts]
    ys = [v.co.y for v in verts]
    zs = [v.co.z for v in verts]
    span = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs), 1e-4)
    cx = 0.5 * (max(xs) + min(xs))
    cy = 0.5 * (max(ys) + min(ys))
    cz = min(zs)

    for poly in mesh.polygons:
        n = poly.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop_idx in poly.loop_indices:
            v = verts[mesh.loops[loop_idx].vertex_index].co
            vx = (v.x - cx) / span + 0.5
            vy = (v.y - cy) / span + 0.5
            vz = (v.z - cz) / span
            if az >= ax and az >= ay:
                uv_layer[loop_idx].uv = (vx, vy)
            elif ay >= ax and ay >= az:
                uv_layer[loop_idx].uv = (vx, vz)
            else:
                uv_layer[loop_idx].uv = (vy, vz)


def cylindrical_uv_project(obj, z_min=None, z_max=None):
    """Cylindrical UV mapping around Z axis so vertical streaks flow downward cleanly."""
    mesh = obj.data
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")
    uv_layer = mesh.uv_layers.active.data
    verts = mesh.vertices
    if not verts:
        return
    if z_min is None:
        z_min = min(v.co.z for v in verts)
    if z_max is None:
        z_max = max(v.co.z for v in verts)
    z_span = max(z_max - z_min, 1e-4)

    for poly in mesh.polygons:
        us = []
        vs = []
        for loop_idx in poly.loop_indices:
            co = verts[mesh.loops[loop_idx].vertex_index].co
            u = (math.atan2(co.y, co.x) / (2.0 * math.pi)) + 0.5
            v = (co.z - z_min) / z_span
            us.append(u)
            vs.append(v)
        # Fix seam wrap-around per polygon
        if max(us) - min(us) > 0.5:
            us = [u + 1.0 if u < 0.5 else u for u in us]
        for idx, loop_idx in enumerate(poly.loop_indices):
            uv_layer[loop_idx].uv = (us[idx], vs[idx])


def planar_front_uv(obj, x_min, x_max, z_min, z_max):
    """Map front (-Y facing) quad/face UVs cleanly to [0, 1] x [0, 1]."""
    mesh = obj.data
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")
    uv_layer = mesh.uv_layers.active.data
    verts = mesh.vertices
    x_span = max(x_max - x_min, 1e-4)
    z_span = max(z_max - z_min, 1e-4)
    for poly in mesh.polygons:
        for loop_idx in poly.loop_indices:
            co = verts[mesh.loops[loop_idx].vertex_index].co
            u = (co.x - x_min) / x_span
            v = (co.z - z_min) / z_span
            uv_layer[loop_idx].uv = (u, v)


def add_bevel_modifier(obj, width=0.004, segments=2, angle_limit=30.0):
    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(angle_limit)
    mod.harden_normals = False
    return mod


def add_weighted_normal(obj):
    mod = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
    mod.keep_sharp = True
    return mod


def apply_all_modifiers(obj):
    """Apply all modifiers on a single object safely in background mode."""
    if not obj.modifiers:
        return
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    new_mesh = bpy.data.meshes.new_from_object(eval_obj)
    old_mesh = obj.data
    obj.modifiers.clear()
    obj.data = new_mesh
    if old_mesh.users == 0:
        bpy.data.meshes.remove(old_mesh)


def make_lathe_bmesh(profile_rz, segments=48, cap_bottom=True, cap_top=True, flip_normals=False):
    """
    Create a BMesh of revolution around the Z axis.
    profile_rz: list of (radius, z) tuples from bottom to top.
    """
    bm = bmesh.new()
    rings = []
    for r, z in profile_rz:
        if r <= 1e-6:
            v = bm.verts.new((0.0, 0.0, z))
            rings.append([v])
        else:
            ring = []
            for i in range(segments):
                ang = (2.0 * math.pi * i) / segments
                ring.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), z)))
            rings.append(ring)

    for idx in range(len(rings) - 1):
        r0 = rings[idx]
        r1 = rings[idx + 1]
        if len(r0) == 1 and len(r1) > 1:
            c = r0[0]
            for i in range(segments):
                j = (i + 1) % segments
                bm.faces.new((c, r1[j], r1[i]))
        elif len(r0) > 1 and len(r1) == 1:
            c = r1[0]
            for i in range(segments):
                j = (i + 1) % segments
                bm.faces.new((r0[i], r0[j], c))
        elif len(r0) > 1 and len(r1) > 1:
            for i in range(segments):
                j = (i + 1) % segments
                bm.faces.new((r0[i], r0[j], r1[j], r1[i]))

    if cap_bottom and len(rings[0]) > 1:
        bm.faces.new(list(reversed(rings[0])))
    if cap_top and len(rings[-1]) > 1:
        bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if flip_normals:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    return bm


def make_tube_along_points(points, radii, segments=16, cap_ends=True):
    """Build a smooth swept tube along a 3D polyline."""
    bm = bmesh.new()
    n_pts = len(points)
    if isinstance(radii, (int, float)):
        radii = [float(radii)] * n_pts

    rings = []
    prev_normal = None
    for idx, p in enumerate(points):
        p_vec = Vector(p)
        if idx == 0:
            tangent = (Vector(points[1]) - p_vec).normalized()
        elif idx == n_pts - 1:
            tangent = (p_vec - Vector(points[-2])).normalized()
        else:
            tangent = (Vector(points[idx + 1]) - Vector(points[idx - 1])).normalized()

        if tangent.length < 1e-6:
            tangent = Vector((0, 0, 1))

        if prev_normal is None:
            up = Vector((0, 0, 1)) if abs(tangent.z) < 0.9 else Vector((1, 0, 0))
            normal = tangent.cross(up).normalized()
        else:
            normal = (prev_normal - tangent * prev_normal.dot(tangent))
            if normal.length < 1e-6:
                up = Vector((0, 0, 1)) if abs(tangent.z) < 0.9 else Vector((1, 0, 0))
                normal = tangent.cross(up).normalized()
            else:
                normal.normalize()
        prev_normal = normal
        binormal = tangent.cross(normal).normalized()

        r = radii[idx]
        ring = []
        for s in range(segments):
            ang = (2.0 * math.pi * s) / segments
            offset = (normal * math.cos(ang) + binormal * math.sin(ang)) * r
            ring.append(bm.verts.new(p_vec + offset))
        rings.append(ring)

    for idx in range(len(rings) - 1):
        r0 = rings[idx]
        r1 = rings[idx + 1]
        for s in range(segments):
            sn = (s + 1) % segments
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))

    if cap_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def make_rounded_box(size_x, size_y, size_z, bevel=0.01, segments=2, center=(0, 0, 0)):
    """Create a beveled box BMesh centered at `center`."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(size_x, size_y, size_z), verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel,
            segments=segments,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )
    bmesh.ops.translate(bm, vec=Vector(center), verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def set_origin_to_world_pos(obj, world_pos):
    """Shift object geometry so its origin sits at `world_pos` without moving the mesh."""
    delta = Vector(world_pos) - obj.location
    obj.data.transform(Matrix.Translation(-delta))
    obj.location = Vector(world_pos)


def pack_and_save(blend_path, glb_path=None):
    """Pack all external/generated images, save .blend, and optionally export .glb."""
    os.makedirs(os.path.dirname(blend_path), exist_ok=True)
    for img in bpy.data.images:
        if img.source == "GENERATED" or not img.packed_file:
            try:
                img.pack()
            except Exception:
                pass
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    if glb_path:
        os.makedirs(os.path.dirname(glb_path), exist_ok=True)
        bpy.ops.export_scene.gltf(
            filepath=glb_path,
            export_format="GLB",
            export_yup=True,
            export_apply=True,
            export_materials="EXPORT",
            export_texcoords=True,
            export_normals=True,
            use_selection=False,
        )
