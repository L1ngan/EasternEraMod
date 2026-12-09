"""
High-heel / footwear fitting, 6-view verification rendering, and UE5.6 1:1 cm SkeletalMesh FBX exporter.
Designed for headless Blender execution:
  blender --background --factory-startup --python shoe_fit.py -- \
    --input <shoe.glb|fbx|obj> --params <params.json> --name <entry> \
    --out <output_prefix> --mode <probe|draft|final|export> [--body <body.fbx>]
"""
import argparse
import math
import os
import re
import shutil
import sys
from collections import defaultdict, deque

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_BODY_FBX = os.path.join(SKILL_DIR, "assets", "woman_body2.fbx")


def parse_args():
    raw = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="Fit footwear to reference body and export UE5.6 FBX")
    ap.add_argument("--input", required=True, help="Source shoe mesh path (.glb/.gltf/.fbx/.obj)")
    ap.add_argument("--params", required=True, help="Path to params.json")
    ap.add_argument("--name", required=True, help="Shoe entry key inside params.json")
    ap.add_argument("--out", required=True, help="Output file prefix (without .fbx or _view.png suffix)")
    ap.add_argument("--mode", required=True, choices=("probe", "draft", "final", "export"))
    ap.add_argument("--body", default=DEFAULT_BODY_FBX, help="Reference female body FBX (default: bundled woman_body2.fbx)")
    ap.add_argument("--textures-dir", default=None, help="Texture output directory for export mode (default: <out_dir>/textures)")
    ap.add_argument("--samples", type=int, default=32, help="Cycles samples for final mode (default: 32)")
    return ap.parse_args(raw)


def smoothstep(e0, e1, x):
    if abs(e1 - e0) < 1e-9:
        return 1.0 if x >= e1 else 0.0
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def reset_scene_cm():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 0.01  # 1 Blender Unit == 1 cm


def load_assets(body_path, input_path):
    if not os.path.exists(body_path):
        raise FileNotFoundError(f"Reference body FBX not found: {body_path}")
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Input shoe asset not found: {input_path}")

    bpy.ops.import_scene.fbx(filepath=body_path)
    barm = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    body = next((o for o in bpy.data.objects if o.type == 'MESH'), None)
    if barm is None or body is None:
        raise RuntimeError(f"Body FBX must contain an ARMATURE and MESH: {body_path}")

    before = set(bpy.data.objects)
    ext = os.path.splitext(input_path)[1].lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=input_path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=input_path)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=input_path)
    else:
        raise ValueError(f"Unsupported shoe format '{ext}'; expected .glb/.gltf/.fbx/.obj")

    new_objs = [o for o in bpy.data.objects if o not in before]
    new_meshes = [o for o in new_objs if o.type == 'MESH']
    if not new_meshes:
        raise RuntimeError(f"No MESH object found in shoe asset: {input_path}")

    bpy.context.view_layer.update()
    for mobj in new_meshes:
        if mobj.data.users > 1:
            mobj.data = mobj.data.copy()
        for mod in list(mobj.modifiers):
            if mod.type == 'ARMATURE':
                mobj.modifiers.remove(mod)
        mw = mobj.matrix_world.copy()
        mobj.parent = None
        mobj.matrix_world = Matrix.Identity(4)
        mobj.data.transform(mw)
        mobj.data.update()

    if len(new_meshes) > 1:
        bpy.ops.object.select_all(action='DESELECT')
        for mobj in new_meshes:
            mobj.select_set(True)
        bpy.context.view_layer.objects.active = new_meshes[0]
        bpy.ops.object.join()
    shoe = new_meshes[0]

    for obj in new_objs:
        if obj != shoe and obj.name in bpy.data.objects:
            bpy.data.objects.remove(obj, do_unlink=True)
    shoe.vertex_groups.clear()
    return barm, body, shoe


def pose_body(barm, h_cm, f_deg, b_deg):
    bpy.context.view_layer.objects.active = barm
    bpy.ops.object.mode_set(mode='POSE')
    pb = barm.pose.bones
    for b in pb:
        b.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()

    axes = {}
    for s in "lr":
        foot, ball = pb["foot_" + s], pb["ball_" + s]
        a = foot.head.copy()
        d = ball.head - a
        d.z = 0.0
        d.normalize()
        # Matches runtime ApplyShoeFootTransforms:
        # Side = Cross(Up, HorizontalForward) -> +f_deg pitches toes down, -b_deg pitches toes back up
        axis = Vector((0.0, 0.0, 1.0)).cross(d).normalized()
        axes[s] = axis
        foot.matrix = (Matrix.Translation(a) @ Matrix.Rotation(math.radians(f_deg), 4, axis) @ Matrix.Translation(-a)) @ foot.matrix
        bpy.context.view_layer.update()
        c = ball.head.copy()
        ball.matrix = (Matrix.Translation(c) @ Matrix.Rotation(math.radians(-b_deg), 4, axis) @ Matrix.Translation(-c)) @ ball.matrix
        bpy.context.view_layer.update()

    bpy.ops.object.mode_set(mode='OBJECT')
    barm.location = Vector((0.0, 0.0, h_cm))
    bpy.context.view_layer.update()
    return axes


def make_posed_body_mesh(body):
    dg = bpy.context.evaluated_depsgraph_get()
    be = body.evaluated_get(dg)
    pm = bpy.data.meshes.new_from_object(be, preserve_all_data_layers=True, depsgraph=dg)
    posed = bpy.data.objects.new("posed_body", pm)
    bpy.context.scene.collection.objects.link(posed)
    posed.matrix_world = body.matrix_world.copy()
    posed.data.transform(posed.matrix_world)
    posed.matrix_world = Matrix.Identity(4)
    for g in body.vertex_groups:
        posed.vertex_groups.new(name=g.name)
    bm = bmesh.new()
    bm.from_mesh(posed.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(posed.data)
    bm.free()
    posed.data.update()
    posed.hide_render = True
    posed.hide_viewport = True
    return posed


def build_body_bvh(barm, posed):
    verts = [v.co.copy() for v in posed.data.vertices]
    polys = [tuple(p.vertices) for p in posed.data.polygons]
    bvh = BVHTree.FromPolygons(verts, polys)
    pb = barm.pose.bones
    k = barm.matrix_world @ pb["calf_l"].head
    a = barm.matrix_world @ pb["foot_l"].head
    mid = (k + a) * 0.5
    test_pt = Vector((mid.x + 12.0, mid.y, mid.z))
    loc, nrm, _, _ = bvh.find_nearest(test_pt)
    if loc is not None:
        assert (test_pt - loc).dot(nrm) > 0.0, f"Body BVH normal inverted at test_pt: {(test_pt - loc).dot(nrm)}"
    return bvh


def get_welded_components(me, weld_cm=0.05):
    """Find per-side welded connected components so rigid hardware stays intact."""
    adj = defaultdict(set)
    for poly in me.polygons:
        vs = poly.vertices
        n = len(vs)
        for i in range(n):
            a, b = vs[i], vs[(i + 1) % n]
            adj[a].add(b)
            adj[b].add(a)
    weld = defaultdict(list)
    inv_tol = 1.0 / weld_cm
    for i, v in enumerate(me.vertices):
        side = "l" if v.co.x >= 0.0 else "r"
        key = (side, round(v.co.x * inv_tol), round(v.co.y * inv_tol), round(v.co.z * inv_tol))
        weld[key].append(i)
    for grp in weld.values():
        if len(grp) > 1:
            r = grp[0]
            for o in grp[1:]:
                adj[r].add(o)
                adj[o].add(r)

    seen = set()
    comps = []
    for i in range(len(me.vertices)):
        if i in seen:
            continue
        side = "l" if me.vertices[i].co.x >= 0.0 else "r"
        q = deque([i])
        seen.add(i)
        comp = []
        while q:
            u = q.popleft()
            comp.append(u)
            for nb in adj[u]:
                if nb not in seen and ("l" if me.vertices[nb].co.x >= 0.0 else "r") == side:
                    seen.add(nb)
                    q.append(nb)
        comps.append(comp)
    return comps, adj


def fit_base_shoe(shoe, p):
    """Step A+B: ground Z=0 -> per-side pivot scale/pitch/yaw -> re-ground Z=0 -> translate."""
    me = shoe.data
    min_z0 = min(v.co.z for v in me.vertices)
    for v in me.vertices:
        v.co.z -= min_z0

    lx = [v.co for v in me.vertices if v.co.x > 0.0]
    rx = [v.co for v in me.vertices if v.co.x < 0.0]
    if not lx or not rx:
        raise RuntimeError("Shoe mesh must span both left (X>0) and right (X<0) sides symmetrically.")
    piv = Vector((
        (min(pt.x for pt in lx) + max(pt.x for pt in lx)) * 0.5,
        (min(pt.y for pt in lx) + max(pt.y for pt in lx)) * 0.5,
        0.0,
    ))
    s = float(p.get("s", 1.0))
    sy = float(p.get("sy", 1.0))
    pitch_rad = math.radians(float(p.get("pitch", 0.0)))
    yaw_rad = math.radians(float(p.get("yaw", 0.0)))
    rot_m = Matrix.Rotation(yaw_rad, 3, 'Z') @ Matrix.Rotation(pitch_rad, 3, 'X')

    for v in me.vertices:
        sign = 1.0 if v.co.x >= 0.0 else -1.0
        pos = Vector((v.co.x * sign, v.co.y, v.co.z)) - piv
        pos = Vector((pos.x * s, pos.y * s * sy, pos.z * s))
        pos = rot_m @ pos
        pos = pos + piv
        v.co = Vector((pos.x * sign, pos.y, pos.z))

    min_z1 = min(v.co.z for v in me.vertices)
    dx = float(p.get("dx", 0.0))
    dy = float(p.get("dy", 0.0))
    dz = float(p.get("dz", 0.0))
    for v in me.vertices:
        sign = 1.0 if v.co.x >= 0.0 else -1.0
        v.co.x += sign * dx
        v.co.y += dy
        v.co.z = v.co.z - min_z1 + dz
    me.update()


def align_upper_collar(barm, shoe, comps, p):
    """Step C: smooth upper collar / ankle strap alignment toward shin axis."""
    z0 = p.get("col_z0")
    z1 = p.get("col_z1")
    if z0 is None or z1 is None:
        return
    col_dx = float(p.get("col_dx", 0.0))
    col_dy = float(p.get("col_dy", 0.0))
    col_rad_scale = float(p.get("col_rad_scale", 1.0))
    excl_zmax = p.get("col_exclude_comp_zmax")
    hw_max = int(p.get("hw_max_verts", 260))

    me = shoe.data
    pb = barm.pose.bones
    mw = barm.matrix_world
    shin_axes = {
        "l": (mw @ pb["calf_l"].head, mw @ pb["foot_l"].head),
        "r": (mw @ pb["calf_r"].head, mw @ pb["foot_r"].head),
    }

    def shin_center(side, z):
        k, a = shin_axes[side]
        t = (z - a.z) / max(1e-4, (k.z - a.z))
        return a + (k - a) * t

    def eval_disp(pos, side):
        w = smoothstep(z0, z1, pos.z)
        if w <= 0.0:
            return Vector((0.0, 0.0, 0.0))
        sign = 1.0 if side == "l" else -1.0
        disp = Vector((sign * col_dx, col_dy, 0.0)) * w
        if abs(col_rad_scale - 1.0) > 1e-5:
            c = shin_center(side, pos.z)
            p_aligned = pos + disp
            radial = Vector((p_aligned.x - c.x, p_aligned.y - c.y, 0.0))
            eff_scale = 1.0 + (col_rad_scale - 1.0) * w
            disp += radial * (eff_scale - 1.0)
        return disp

    comp_maxz = [max(me.vertices[i].co.z for i in c) for c in comps]
    comp_minz = [min(me.vertices[i].co.z for i in c) for c in comps]
    excluded = set()
    if excl_zmax is not None:
        for ci, _ in enumerate(comps):
            if comp_maxz[ci] <= float(excl_zmax):
                excluded.add(ci)

    for ci, comp in enumerate(comps):
        if ci in excluded or comp_maxz[ci] <= z0:
            continue
        side = "l" if me.vertices[comp[0]].co.x >= 0.0 else "r"
        if len(comp) <= hw_max and comp_minz[ci] >= z0 - 1.0:
            centroid = sum((me.vertices[i].co for i in comp), Vector()) / float(len(comp))
            d = eval_disp(centroid, side)
            for vi in comp:
                me.vertices[vi].co += d
        else:
            for vi in comp:
                v = me.vertices[vi]
                v.co += eval_disp(v.co, side)
    me.update()


def pushout_clear_clipping(shoe, wb_bvh, comps, adj, p):
    """Step D1: BVHTree signed-distance clearance pushout above z_floor_protect."""
    me = shoe.data
    z_fl_lo = float(p.get("z_floor_protect", 1.0))
    z_fl_hi = z_fl_lo + 1.2
    z_upper = float(p.get("z_upper", 14.0))
    clr_lower = float(p.get("clr_lower", 0.18))
    clr_upper = float(p.get("clr_upper", 0.24))
    hw_max = int(p.get("hw_max_verts", 260))

    def target_clr(z):
        if z <= z_fl_lo:
            return 0.0
        fade = smoothstep(z_fl_lo, z_fl_hi, z)
        base = clr_upper if z >= z_upper else clr_lower
        return base * fade

    deltas = [Vector((0.0, 0.0, 0.0)) for _ in me.vertices]
    init_pen = 0
    for vi, v in enumerate(me.vertices):
        clr = target_clr(v.co.z)
        if clr <= 0.0:
            continue
        loc, nrm, _, _ = wb_bvh.find_nearest(v.co)
        if loc is not None:
            sd = (v.co - loc).dot(nrm)
            if sd < clr:
                if sd < 0.0:
                    init_pen += 1
                deltas[vi] = nrm * (clr - sd)

    for comp in comps:
        if len(comp) <= hw_max:
            best_d = max((deltas[vi] for vi in comp), key=lambda d: d.length, default=Vector())
            if best_d.length > 0.0:
                for vi in comp:
                    deltas[vi] = best_d.copy()

    hw_verts = {vi for c in comps if len(c) <= hw_max for vi in c}
    for _ in range(3):
        nd = []
        for vi in range(len(deltas)):
            if vi in hw_verts:
                nd.append(deltas[vi].copy())
                continue
            nbs = adj[vi]
            if not nbs:
                nd.append(deltas[vi].copy())
                continue
            avg = (deltas[vi] * 2.0 + sum((deltas[nb] for nb in nbs), Vector())) / float(len(nbs) + 2)
            if deltas[vi].length > avg.length:
                nd.append(deltas[vi].copy())
            else:
                fade = smoothstep(z_fl_lo, z_fl_hi, me.vertices[vi].co.z)
                nd.append(avg * fade)
        deltas = nd

    for vi, v in enumerate(me.vertices):
        v.co += deltas[vi]
        if v.co.z < 0.0:
            v.co.z = 0.0

    clamped = 0
    for vi, v in enumerate(me.vertices):
        if v.co.z < z_fl_hi:
            continue
        clr = target_clr(v.co.z)
        loc, nrm, _, _ = wb_bvh.find_nearest(v.co)
        if loc is not None:
            sd = (v.co - loc).dot(nrm)
            if sd < clr:
                v.co += nrm * (clr - sd)
                clamped += 1
    me.update()
    print(f"BVH pushout: init_pen={init_pen}, final_clamped={clamped}")


def fix_face_pokes(barm, shoe, posed, comps, adj, p, rounds=6):
    """Step D2: bone-centerline ray test to push out low-poly faces poked by skin."""
    me = shoe.data
    pb = barm.pose.bones
    mw = barm.matrix_world
    polys = {}
    for sd in "lr":
        k = mw @ pb["calf_" + sd].head
        a = mw @ pb["foot_" + sd].head
        bh = mw @ pb["ball_" + sd].head
        h = bh - a
        h.z = 0.0
        t = bh + h.normalized() * 5.0 - Vector((0.0, 0.0, 0.5))
        polys[sd] = [k, a, bh, t]

    margin = float(p.get("poke_margin", 0.18))
    top_s = max(v.co.z for v in me.vertices) + 0.5
    poke_z_min = float(p.get("poke_z_min", 1.5))
    skin = [v.co.copy() for v in posed.data.vertices if (poke_z_min + 0.4) <= v.co.z < top_s and 3.0 < abs(v.co.x) < 30.0]
    hw_max = int(p.get("hw_max_verts", 260))
    hw_comps = [c for c in comps if len(c) <= hw_max]
    hw_verts = {vi for c in hw_comps for vi in c}

    def nearest_c(q, poly):
        best, bd = None, 1e9
        for a, b in zip(poly[:-1], poly[1:]):
            ab = b - a
            t = max(0.0, min(1.0, (q - a).dot(ab) / max(1e-8, ab.length_squared)))
            c = a + ab * t
            dd = (q - c).length
            if dd < bd:
                best, bd = c, dd
        return best

    for rnd in range(rounds):
        tree = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [tuple(poly.vertices) for poly in me.polygons])
        req = {}
        poke_cnt = 0
        for q in skin:
            c = nearest_c(q, polys["l" if q.x >= 0.0 else "r"])
            dv = q - c
            length = dv.length
            if length < 1e-3:
                continue
            u = dv / length
            hit = tree.ray_cast(c, u, length + margin)
            if hit[0] is None:
                continue
            pen = length + margin - hit[3]
            if pen <= 0.0:
                continue
            poke_cnt += 1
            for vi in me.polygons[hit[2]].vertices:
                if me.vertices[vi].co.z <= poke_z_min:
                    continue
                need = u * pen
                cur = req.get(vi)
                if cur is None or need.length > cur.length:
                    req[vi] = need
        if not req:
            print(f"FACE_POKE round {rnd + 1}: 0 pokes")
            break
        for c in hw_comps:
            best = max((req[vi] for vi in c if vi in req), key=lambda d: d.length, default=None)
            if best is not None:
                for vi in c:
                    req[vi] = best.copy()
        req_vec = [req.get(i, Vector()) for i in range(len(me.vertices))]
        disp = [r.copy() for r in req_vec]
        for _ in range(4):
            nd = []
            for i in range(len(disp)):
                if i in hw_verts:
                    nd.append(disp[i].copy())
                    continue
                nbs = adj[i]
                if not nbs:
                    nd.append(disp[i].copy())
                    continue
                cur_d = (disp[i] * 2.0 + sum((disp[j] for j in nbs), Vector())) / float(len(nbs) + 2)
                l2 = req_vec[i].length_squared
                if l2 > 1e-10:
                    along = cur_d.dot(req_vec[i]) / l2
                    if along < 1.0:
                        cur_d = cur_d + req_vec[i] * (1.0 - along)
                if me.vertices[i].co.z <= poke_z_min:
                    cur_d = Vector()
                nd.append(cur_d)
            disp = nd
        for v, dd in zip(me.vertices, disp):
            v.co += dd
            if v.co.z < 0.0:
                v.co.z = 0.0
        me.update()
        print(f"FACE_POKE round {rnd + 1}: skin_pokes={poke_cnt}, moved={len(req)}, max={max((r.length for r in req.values()), default=0.0):.2f}cm")


def rebuild_normals_and_uvs(shoe):
    """Clear stale custom split normals, force smooth shading, keep UV0 as UVMap, drop vertex colors."""
    me = shoe.data
    while len(me.uv_layers) > 1:
        me.uv_layers.remove(me.uv_layers[-1])
    if len(me.uv_layers) == 0:
        me.uv_layers.new(name="UVMap")
    else:
        me.uv_layers[0].name = "UVMap"
    while len(me.color_attributes):
        me.color_attributes.remove(me.color_attributes[0])

    bpy.context.view_layer.objects.active = shoe
    bpy.ops.object.select_all(action='DESELECT')
    shoe.select_set(True)
    if me.has_custom_normals:
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
        bpy.ops.object.mode_set(mode='OBJECT')
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()


def _find_diffuse_tex_node(nt, bsdf):
    tex_nodes = [n for n in nt.nodes if n.type == 'TEX_IMAGE' and n.image]
    tokens = ("_d", "_bc", "basecolor", "albedo", "diffuse")
    for n in tex_nodes:
        nm = n.image.name.lower()
        fp_stem = os.path.splitext(os.path.basename(n.image.filepath or ""))[0].lower()
        if any(tok in nm or tok in fp_stem for tok in tokens):
            return n
    # Trace existing Base Color link
    seen = set()
    stack = [l.from_node for l in bsdf.inputs["Base Color"].links]
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        if node.type == 'TEX_IMAGE' and node.image:
            return node
        for inp in node.inputs:
            for l in inp.links:
                stack.append(l.from_node)
    return tex_nodes[0] if len(tex_nodes) == 1 else None


def clean_shoe_material(shoe, p):
    """Direct-link diffuse texture to Base Color, strip stray Alpha links, wire optional Emissive."""
    preserve_alpha = bool(p.get("preserve_alpha", False))
    emissive_strength = float(p.get("emissive_strength", 4.0))
    for m in shoe.data.materials:
        if not m or not m.use_nodes or not m.node_tree:
            continue
        nt = m.node_tree
        bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf is None:
            continue
        tex_d = _find_diffuse_tex_node(nt, bsdf)
        if tex_d:
            for l in list(bsdf.inputs["Base Color"].links):
                nt.links.remove(l)
            nt.links.new(tex_d.outputs["Color"], bsdf.inputs["Base Color"])
        if not preserve_alpha:
            for l in list(bsdf.inputs["Alpha"].links):
                nt.links.remove(l)
            bsdf.inputs["Alpha"].default_value = 1.0
            m.surface_render_method = 'DITHERED'
        if "emissive" in m.name.lower() and tex_d:
            nt.links.new(tex_d.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = emissive_strength


def build_ue_armature(barm, h_cm):
    """Build 1:1 cm 89-bone Armature (Armature Null -> root LimbNode at +H_cm -> 88 posed child bones)."""
    arm_data = bpy.data.armatures.new("Armature")
    arm_obj = bpy.data.objects.new("Armature", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode='EDIT')

    edit_bones = {}
    eb_root = arm_data.edit_bones.new("root")
    eb_root.head = Vector((0.0, 0.0, h_cm))
    eb_root.tail = Vector((0.0, 5.0, h_cm))
    eb_root.use_connect = False
    eb_root.matrix = Matrix.Translation((0.0, 0.0, h_cm))
    edit_bones["root"] = eb_root

    for b in barm.data.bones:
        eb = arm_data.edit_bones.new(b.name)
        eb.head = Vector((0.0, 0.0, 0.0))
        eb.tail = Vector((0.0, 5.0, 0.0))
        eb.use_connect = False
        mat = barm.pose.bones[b.name].matrix.copy()
        mat.translation += Vector((0.0, 0.0, h_cm))
        eb.matrix = mat
        edit_bones[b.name] = eb

    for b in barm.data.bones:
        par_name = b.parent.name if b.parent else "root"
        edit_bones[b.name].parent = edit_bones[par_name]

    bpy.ops.object.mode_set(mode='OBJECT')
    return arm_obj


def assign_analytic_weights(barm, shoe, arm_obj, comps, p):
    """Analytic partitioned linear-ramp weights: rigid foot heel, forefoot ball blend, optional calf_twist ramp."""
    me = shoe.data
    shoe.vertex_groups.clear()
    vgroups = {b.name: shoe.vertex_groups.new(name=b.name) for b in arm_obj.data.bones}

    sk = p["skin"]
    use_calf = bool(sk.get("use_calf", True))
    calf_z0 = float(sk.get("calf_z0", 14.0))
    calf_z1 = float(sk.get("calf_z1", 19.0))
    calf_y_tilt = float(sk.get("calf_y_tilt", 0.35))
    calf_y_pivot = float(sk.get("calf_y_pivot", 5.0))
    calf2_z0 = float(sk.get("calf2_z0", 22.0))
    calf2_z1 = float(sk.get("calf2_z1", 27.0))
    calf2_max = float(sk.get("calf2_max", 0.0))

    ball_y_ref = (barm.matrix_world @ barm.pose.bones["ball_l"].head).y
    ball_y_back = ball_y_ref + float(sk.get("ball_y_back_off", 2.0))
    ball_y_front = ball_y_ref + float(sk.get("ball_y_front_off", -2.5))
    ball_z_lo = float(sk.get("ball_z_lo", 4.5))
    ball_z_hi = float(sk.get("ball_z_hi", 8.5))
    heel_y_cut = float(sk.get("heel_y_cutoff", 0.5))
    excl_calf_zmax = sk.get("excl_calf_comp_zmax")
    hw_max = int(p.get("hw_max_verts", 260))

    def weights_for_point(pos, allow_calf, allow_ball):
        y, z = pos.y, pos.z
        w_calf_tot = 0.0
        if allow_calf:
            z_eff = z - calf_y_tilt * max(0.0, y - calf_y_pivot)
            t = max(0.0, min(1.0, (z_eff - calf_z0) / max(1e-4, calf_z1 - calf_z0)))
            w_calf_tot = t if sk.get("calf_linear", True) else smoothstep(calf_z0, calf_z1, z_eff)
        w_rem = 1.0 - w_calf_tot
        w_ball = 0.0
        if allow_ball and w_rem > 1e-5 and y < heel_y_cut and z < ball_z_hi:
            if sk.get("ball_linear", False):
                wb_y = max(0.0, min(1.0, (ball_y_back - y) / max(1e-4, ball_y_back - ball_y_front)))
                wb_z = 1.0 - max(0.0, min(1.0, (z - ball_z_lo) / max(1e-4, ball_z_hi - ball_z_lo)))
            else:
                wb_y = smoothstep(ball_y_back, ball_y_front, y)
                wb_z = 1.0 - smoothstep(ball_z_lo, ball_z_hi, z)
            w_ball = w_rem * wb_y * wb_z
        w_foot = max(0.0, w_rem - w_ball)
        w_c2 = 0.0
        if w_calf_tot > 0.0 and calf2_max > 0.0:
            w_c2 = w_calf_tot * calf2_max * smoothstep(calf2_z0, calf2_z1, z)
        w_c1 = max(0.0, w_calf_tot - w_c2)
        return w_foot, w_ball, w_c1, w_c2

    stats = {"foot": 0, "ball_blend": 0, "calf_blend": 0, "calf_only": 0}
    for comp in comps:
        max_z = max(me.vertices[i].co.z for i in comp)
        side = "l" if me.vertices[comp[0]].co.x >= 0.0 else "r"
        allow_calf = use_calf and (excl_calf_zmax is None or max_z > float(excl_calf_zmax))
        if len(comp) <= hw_max:
            centroid = sum((me.vertices[i].co for i in comp), Vector()) / float(len(comp))
            wf, wb, wc1, wc2 = weights_for_point(centroid, allow_calf, allow_ball=False)
            for vi in comp:
                for bname, w in [(f"foot_{side}", wf), (f"ball_{side}", wb), (f"calf_twist_01_{side}", wc1), (f"calf_twist_02_{side}", wc2)]:
                    if w > 1e-4:
                        vgroups[bname].add([vi], w, 'REPLACE')
            continue

        for vi in comp:
            wf, wb, wc1, wc2 = weights_for_point(me.vertices[vi].co, allow_calf, allow_ball=True)
            for bname, w in [(f"foot_{side}", wf), (f"ball_{side}", wb), (f"calf_twist_01_{side}", wc1), (f"calf_twist_02_{side}", wc2)]:
                if w > 1e-4:
                    vgroups[bname].add([vi], w, 'REPLACE')
            if wc1 + wc2 > 0.999:
                stats["calf_only"] += 1
            elif wc1 + wc2 > 1e-4:
                stats["calf_blend"] += 1
            elif wb > 1e-4:
                stats["ball_blend"] += 1
            else:
                stats["foot"] += 1

    bpy.context.view_layer.objects.active = shoe
    bpy.ops.object.select_all(action='DESELECT')
    shoe.select_set(True)
    bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL', limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL', lock_active=False)
    print("WEIGHT_STATS", stats)


def export_fbx(shoe, arm_obj, name, out_prefix, p, textures_dir=None):
    mesh_name = p.get("mesh_name") or f"SK_{name}_Shoes_W"
    shoe.name = mesh_name
    shoe.data.name = mesh_name
    shoe.parent = arm_obj
    shoe.matrix_parent_inverse = Matrix.Identity(4)
    shoe.matrix_basis = Matrix.Identity(4)
    am = shoe.modifiers.new("Armature", 'ARMATURE')
    am.object = arm_obj

    out_abs = os.path.abspath(out_prefix)
    os.makedirs(os.path.dirname(out_abs), exist_ok=True)
    tdir = os.path.abspath(textures_dir) if textures_dir else os.path.join(os.path.dirname(out_abs), "textures")
    os.makedirs(tdir, exist_ok=True)

    exported_imgs = {}
    for m in shoe.data.materials:
        if not m or not m.use_nodes or not m.node_tree:
            continue
        for n in m.node_tree.nodes:
            if n.type != 'TEX_IMAGE' or not n.image:
                continue
            img = n.image
            if img.name in exported_imgs:
                continue
            raw_base = os.path.basename(bpy.path.abspath(img.filepath)) if img.filepath else img.name
            raw_base = re.sub(r"\.\d{3}$", "", raw_base)
            stem = os.path.splitext(raw_base)[0] or "texture"
            fp = os.path.join(tdir, stem + ".png")
            if img.packed_file is not None:
                img.filepath_raw = fp
                img.file_format = 'PNG'
                if not os.path.exists(fp):
                    img.save()
                img.unpack(method='REMOVE')
                img.filepath = fp
            else:
                src_fp = bpy.path.abspath(img.filepath) if img.filepath else ""
                if src_fp and os.path.exists(src_fp):
                    if src_fp.lower().endswith(".png"):
                        if os.path.abspath(src_fp) != os.path.abspath(fp):
                            shutil.copy2(src_fp, fp)
                        img.filepath = fp
                    else:
                        img.filepath_raw = fp
                        img.file_format = 'PNG'
                        img.save()
                        img.filepath = fp
                elif img.has_data:
                    img.filepath_raw = fp
                    img.file_format = 'PNG'
                    img.save()
                    img.filepath = fp
            exported_imgs[img.name] = fp

    bpy.ops.object.select_all(action='DESELECT')
    shoe.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    fbx = out_abs if out_abs.lower().endswith(".fbx") else out_abs + ".fbx"
    bpy.ops.export_scene.fbx(
        filepath=fbx,
        use_selection=True,
        object_types={'ARMATURE', 'MESH'},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Z',
        axis_up='Y',
        primary_bone_axis='Y',
        secondary_bone_axis='X',
        armature_nodetype='NULL',
        use_mesh_modifiers=False,
        mesh_smooth_type='FACE',
        add_leaf_bones=False,
        bake_anim=False,
        path_mode='RELATIVE',
        embed_textures=False,
    )
    print("EXPORTED", fbx)


def foot_metrics(barm, body, shoe, wb_bvh, name):
    dg = bpy.context.evaluated_depsgraph_get()
    be = body.evaluated_get(dg)
    bme = be.to_mesh()
    vg = {g.index: g.name for g in body.vertex_groups}
    bm_world = body.matrix_world
    low = []
    heel_pts = []
    for v, src in zip(bme.vertices, body.data.vertices):
        names = {vg[g.group] for g in src.groups if g.weight > 0.3}
        if names & {"foot_l", "ball_l"}:
            pt = bm_world @ v.co
            low.append(pt)
            if pt.y > 6.0 and pt.z < (barm.matrix_world @ barm.pose.bones["foot_l"].head).z:
                heel_pts.append(pt)
    be.to_mesh_clear()

    s_verts = [v.co.copy() for v in shoe.data.vertices]
    s_polys = [tuple(poly.vertices) for poly in shoe.data.polygons]
    stree = BVHTree.FromPolygons(s_verts, s_polys)
    sl = [pt for pt in s_verts if pt.x > 0.0]

    pen = 0
    for pt in sl:
        if pt.z >= 2.5:
            loc, nrm, _, _ = wb_bvh.find_nearest(pt)
            if loc is not None and (pt - loc).dot(nrm) < -0.01:
                pen += 1

    f_miny, f_maxy, f_minz = min(pt.y for pt in low), max(pt.y for pt in low), min(pt.z for pt in low)
    s_miny, s_maxy, s_minz = min(pt.y for pt in sl), max(pt.y for pt in sl), min(pt.z for pt in sl)
    front_zs = [pt.z for pt in sl if pt.y < 0.0]
    rear_zs = [pt.z for pt in sl if pt.y > 2.0]
    s_front_z = min(front_zs) if front_zs else s_minz
    s_rear_z = min(rear_zs) if rear_zs else s_minz

    hg = []
    for q in heel_pts:
        h = stree.ray_cast(q, Vector((0.0, 1.0, 0.0)), 8.0)
        if h[0] is not None:
            hg.append(h[3])
    hg.sort()

    sole = sorted(low, key=lambda pt: pt.z)[:max(1, len(low) // 7)]
    sole_gaps = []
    for pt in sole:
        h = stree.ray_cast(pt + Vector((0.0, 0.0, 0.2)), Vector((0.0, 0.0, -1.0)), 12.0)
        if h[0] is not None:
            sole_gaps.append(h[3] - 0.2)
    sole_gaps.sort()

    print(
        "METRIC %s: body_foot_minZ=%.2fcm Y=[%.1f..%.1f] | shoe_minZ=%.2f(front=%.2f,rear=%.2f) Y=[%.1f..%.1f] | toe_over=%.2fcm heel_over=%.2fcm | heel_gap_p50=%.2fcm | sole_gap(p10/p50/p90)=%s | pen=%d"
        % (
            name,
            f_minz,
            f_miny,
            f_maxy,
            s_minz,
            s_front_z,
            s_rear_z,
            s_miny,
            s_maxy,
            f_miny - s_miny,
            s_maxy - f_maxy,
            (hg[len(hg) // 2] if hg else -1.0),
            ([round(sole_gaps[int(len(sole_gaps) * q)], 2) for q in (0.1, 0.5, 0.9)] if sole_gaps else None),
            pen,
        )
    )


def skin_material(body):
    m = bpy.data.materials.new("Skin")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.62, 0.42, 0.33, 1.0)
    b.inputs["Roughness"].default_value = 0.55
    b.inputs["Subsurface Weight"].default_value = 0.15
    body.data.materials.clear()
    body.data.materials.append(m)


def cam_setup(sc, loc, tgt, ortho=None, lens=50.0):
    cam = sc.camera
    if cam is None:
        cd = bpy.data.cameras.new("cam")
        cd.clip_start = 1.0
        cd.clip_end = 5000.0
        cam = bpy.data.objects.new("cam", cd)
        sc.collection.objects.link(cam)
        sc.camera = cam
    cam.data.type = 'ORTHO' if ortho else 'PERSP'
    if ortho:
        cam.data.ortho_scale = ortho
    cam.data.lens = lens
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.view_layer.update()


def render_draft(body, shoe, out_prefix):
    os.makedirs(os.path.dirname(os.path.abspath(out_prefix)), exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_WORKBENCH'
    sh = sc.display.shading
    sh.light = 'STUDIO'
    sh.color_type = 'OBJECT'
    sh.show_xray = True
    sh.xray_alpha = 0.55
    body.color = (0.95, 0.75, 0.6, 1.0)
    shoe.color = (0.2, 0.35, 0.9, 1.0)
    sc.render.resolution_x, sc.render.resolution_y = 800, 600
    views = {
        "heel": ((55, 55, 12), (13, 8, 8), 26),
        "side": ((80, -2, 10), (13, -2, 10), 36),
        "front": ((13, -80, 10), (13, 0, 10), 36),
        "top": ((13, -2, 90), (13, -2, 0), 36),
    }
    for n, (l, t, o) in views.items():
        cam_setup(sc, l, t, ortho=o)
        sc.render.filepath = out_prefix + "_draft_" + n + ".png"
        bpy.ops.render.render(write_still=True)


def render_final(barm, body, shoe, arm_obj, axes, out_prefix, samples):
    os.makedirs(os.path.dirname(os.path.abspath(out_prefix)), exist_ok=True)
    sc = bpy.context.scene
    skin_material(body)
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 1000, 1000
    sc.view_settings.view_transform = 'AgX'

    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.57, 0.62, 1.0)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35

    bpy.ops.mesh.primitive_plane_add(size=3000.0, location=(0.0, 0.0, 0.0))
    g = bpy.context.object
    gm = bpy.data.materials.new("Ground")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.30, 0.29, 0.28, 1.0)
    gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
    g.data.materials.append(gm)

    def light(name, loc, energy, size):
        ld = bpy.data.lights.new(name, 'AREA')
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector((0.0, 0.0, 30.0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()

    light("key", (120, -160, 160), 1600000, 150)
    light("fill", (-160, -100, 80), 500000, 200)
    light("rim", (20, 180, 120), 1100000, 150)

    views = {
        "q34": ((62, -70, 36), (0, 0, 11), 50),
        "side": ((95, 0, 16), (0, 0, 11), 50),
        "back": ((32, 85, 32), (0, 3, 11), 50),
        "legs": ((90, -150, 55), (0, 0, 30), 50),
        "heel": ((55, 62, 26), (12, 6, 10), 70),
    }
    for n, (l, t, lens) in views.items():
        cam_setup(sc, l, t, lens=lens)
        sc.render.filepath = out_prefix + "_final_" + n + ".png"
        bpy.ops.render.render(write_still=True)

    # 6th view: walk flex (foot_l -15 deg, ball_l +20 deg)
    shoe.parent = arm_obj
    shoe.matrix_parent_inverse = Matrix.Identity(4)
    shoe.matrix_basis = Matrix.Identity(4)
    am = shoe.modifiers.new("Armature", 'ARMATURE')
    am.object = arm_obj

    for target_arm in (barm, arm_obj):
        bpy.context.view_layer.objects.active = target_arm
        bpy.ops.object.mode_set(mode='POSE')
        pb = target_arm.pose.bones
        ax = axes["l"]
        foot = pb["foot_l"]
        # foot.matrix / ball.matrix are already in armature-local space
        a = foot.head.copy()
        foot.matrix = (Matrix.Translation(a) @ Matrix.Rotation(math.radians(-15.0), 4, ax) @ Matrix.Translation(-a)) @ foot.matrix
        bpy.context.view_layer.update()
        ball = pb["ball_l"]
        c = ball.head.copy()
        ball.matrix = (Matrix.Translation(c) @ Matrix.Rotation(math.radians(-20.0), 4, ax) @ Matrix.Translation(-c)) @ ball.matrix
        bpy.context.view_layer.update()
        bpy.ops.object.mode_set(mode='OBJECT')

    cam_setup(sc, (68, -12, 18), (12, -1, 13), lens=60)
    sc.render.filepath = out_prefix + "_final_walk.png"
    bpy.ops.render.render(write_still=True)


def main():
    args = parse_args()
    with open(args.params, "r", encoding="utf-8") as f:
        all_params = json.load(f)
    if args.name not in all_params:
        raise KeyError(f"Entry '{args.name}' not found in {args.params}")
    p = all_params[args.name]

    import json as _json  # ensure available when run inside Blender
    _ = _json

    reset_scene_cm()
    barm, body, shoe = load_assets(args.body, args.input)
    h_cm = float(p["H_cm"])
    f_deg = float(p["F"])
    b_deg = float(p["B"])
    axes = pose_body(barm, h_cm, f_deg, b_deg)
    posed = make_posed_body_mesh(body)
    wb_bvh = build_body_bvh(barm, posed)

    fit_base_shoe(shoe, p)
    comps, adj = get_welded_components(shoe.data)
    align_upper_collar(barm, shoe, comps, p)
    pushout_clear_clipping(shoe, wb_bvh, comps, adj, p)
    fix_face_pokes(barm, shoe, posed, comps, adj, p)
    rebuild_normals_and_uvs(shoe)
    clean_shoe_material(shoe, p)
    foot_metrics(barm, body, shoe, wb_bvh, args.name)

    if args.mode == "probe":
        return

    arm_obj = build_ue_armature(barm, h_cm)
    assign_analytic_weights(barm, shoe, arm_obj, comps, p)

    if args.mode == "draft":
        render_draft(body, shoe, args.out)
    elif args.mode == "final":
        render_final(barm, body, shoe, arm_obj, axes, args.out, args.samples)
    elif args.mode == "export":
        export_fbx(shoe, arm_obj, args.name, args.out, p, args.textures_dir)


if __name__ == "__main__":
    import json
    main()
