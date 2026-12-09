"""
Hard-gate QA validator for exported UE5.6 high-heel / footwear FBX assets (1:1 cm space).
Exits non-zero if any structural, pose, grounding, penetration, normal, material, or dynamic-flex check fails.
Usage:
  blender --background --factory-startup --python check_export.py -- \
    --fbx <shoe.fbx> --params <params.json> --name <entry> [--body <body.fbx>]
"""
import argparse
import json
import math
import os
import sys

import addon_utils
import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_BODY_FBX = os.path.join(SKILL_DIR, "assets", "woman_body2.fbx")


def parse_args():
    raw = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="Validate exported high-heel FBX against reference body and runtime rules")
    ap.add_argument("--fbx", required=True, help="Exported shoe FBX path")
    ap.add_argument("--params", required=True, help="Path to params.json")
    ap.add_argument("--name", required=True, help="Shoe entry key inside params.json")
    ap.add_argument("--body", default=DEFAULT_BODY_FBX, help="Reference body FBX (default: bundled woman_body2.fbx)")
    return ap.parse_args(raw)


def has_upstream_tex_image(socket):
    """Check recursively whether a BSDF input links to at least one existing TEX_IMAGE file."""
    seen = set()
    stack = [l.from_node for l in socket.links]
    found_valid = False
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        if node.type == 'TEX_IMAGE' and node.image:
            abs_p = bpy.path.abspath(node.image.filepath)
            if abs_p and os.path.exists(abs_p):
                found_valid = True
        for inp in node.inputs:
            for l in inp.links:
                stack.append(l.from_node)
    return found_valid


def main():
    args = parse_args()
    if not os.path.exists(args.body):
        raise FileNotFoundError(f"Reference body FBX not found: {args.body}")
    if not os.path.exists(args.fbx):
        raise FileNotFoundError(f"Exported FBX not found: {args.fbx}")

    with open(args.params, "r", encoding="utf-8") as f:
        all_params = json.load(f)
    if args.name not in all_params:
        raise KeyError(f"Entry '{args.name}' not found in {args.params}")
    p = all_params[args.name]

    h_cm = float(p["H_cm"])
    f_deg = float(p["F"])
    b_deg = float(p["B"])

    failures = []

    def fail(msg):
        failures.append(msg)
        print("FAIL:", msg)

    # 1. Raw FBX binary hierarchy & scale validation
    for m in addon_utils.modules():
        if m.__name__ == 'io_scene_fbx':
            mod_dir = os.path.dirname(m.__file__)
            if mod_dir not in sys.path:
                sys.path.insert(0, mod_dir)
    from io_scene_fbx import parse_fbx

    root_elem, _ = parse_fbx.parse(args.fbx)
    unit_scale = None
    id2name = {0: ("SceneRoot",)}
    models = {}
    conns = []
    for el in root_elem.elems:
        if el.id == b'GlobalSettings':
            for prop_grp in el.elems:
                if prop_grp.id == b'Properties70':
                    for prop in prop_grp.elems:
                        pn = prop.props[0].decode('utf-8', 'ignore')
                        if pn == 'UnitScaleFactor':
                            unit_scale = float(prop.props[4])
        elif el.id == b'Objects':
            for obj in el.elems:
                if obj.id == b'Model':
                    uid = obj.props[0]
                    short = obj.props[1].decode('utf-8', 'ignore').split('\x00')[0]
                    tp = obj.props[2].decode('utf-8', 'ignore')
                    id2name[uid] = (short, tp)
                    props_out = {}
                    for prop_grp in obj.elems:
                        if prop_grp.id == b'Properties70':
                            for prop in prop_grp.elems:
                                pn = prop.props[0].decode('utf-8', 'ignore')
                                if pn in ('Lcl Translation', 'Lcl Rotation', 'Lcl Scaling'):
                                    props_out[pn] = tuple(float(x) for x in prop.props[4:])
                    models[(short, tp)] = props_out
        elif el.id == b'Connections':
            for c in el.elems:
                if c.id == b'C' and c.props[0] == b'OO':
                    conns.append((c.props[1], c.props[2]))

    if unit_scale is None or abs(unit_scale - 1.0) > 0.01:
        fail(f"FBX Global.UnitScaleFactor={unit_scale} != 1.0")
    if ("Armature", "Null") not in models:
        fail("Missing Armature(Null) container in FBX")
    if ("root", "LimbNode") not in models:
        fail("Missing root(LimbNode) bone in FBX")
    else:
        rt = models[("root", "LimbNode")].get("Lcl Translation", (0.0, 0.0, 0.0))
        if abs(rt[0]) > 0.01 or abs(rt[1]) > 0.01 or abs(rt[2] - h_cm) > 0.02:
            fail(f"root Lcl Translation {rt} != (0, 0, {h_cm})")

    oo_names = {(id2name.get(ch), id2name.get(pa)) for ch, pa in conns}
    if not any(id2name.get(ch) == ("Armature", "Null") and pa == 0 for ch, pa in conns):
        fail("Armature(Null) not connected to SceneRoot")
    if (("root", "LimbNode"), ("Armature", "Null")) not in oo_names:
        fail("root(LimbNode) not parented under Armature(Null)")

    # 2. Load and pose reference body in 1:1 cm Blender scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = 'METRIC'
    bpy.context.scene.unit_settings.scale_length = 0.01
    bpy.ops.import_scene.fbx(filepath=args.body)
    barm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    body = next(o for o in bpy.data.objects if o.type == 'MESH')

    bpy.context.view_layer.objects.active = barm
    bpy.ops.object.mode_set(mode='POSE')
    pb = barm.pose.bones
    axes = {}
    for s in "lr":
        foot, ball = pb["foot_" + s], pb["ball_" + s]
        a = foot.head.copy()
        d = ball.head - a
        d.z = 0.0
        d.normalize()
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

    ref_bones = {}
    for b in barm.data.bones:
        par = b.parent.name if b.parent else "root"
        m = barm.matrix_world @ barm.pose.bones[b.name].matrix
        ref_bones[b.name] = (m.copy(), par)
    ref_bones["root"] = (Matrix.Translation((0.0, 0.0, h_cm)), None)

    dg = bpy.context.evaluated_depsgraph_get()
    be = body.evaluated_get(dg)
    bme = be.to_mesh()
    bm_world = body.matrix_world
    bvg = {g.index: g.name for g in body.vertex_groups}
    body_foot_minz = min(
        (bm_world @ v.co).z
        for v, src in zip(bme.vertices, body.data.vertices)
        if any(bvg[g.group] in ("foot_l", "ball_l", "foot_r", "ball_r") and g.weight > 0.3 for g in src.groups)
    )
    if body_foot_minz < 0.15:
        fail(f"Posed body foot minZ={body_foot_minz:.3f}cm < 0.15cm (too close/below ground)")

    posed_mesh = bpy.data.meshes.new_from_object(be, preserve_all_data_layers=True, depsgraph=dg)
    posed_obj = bpy.data.objects.new("posed_check", posed_mesh)
    bpy.context.scene.collection.objects.link(posed_obj)
    posed_obj.data.transform(bm_world)
    bm = bmesh.new()
    bm.from_mesh(posed_obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(posed_obj.data)
    bm.free()
    posed_obj.data.update()
    wb_bvh = BVHTree.FromPolygons([v.co.copy() for v in posed_obj.data.vertices], [tuple(poly.vertices) for poly in posed_obj.data.polygons])
    be.to_mesh_clear()

    # 3. Re-import exported shoe FBX and verify skeleton & transform fidelity
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=args.fbx)
    sarm = next(o for o in bpy.data.objects if o not in before and o.type == 'ARMATURE')
    shoe = next(o for o in bpy.data.objects if o not in before and o.type == 'MESH')

    expected_bones = len(ref_bones)
    if len(sarm.data.bones) != expected_bones:
        fail(f"Bone count {len(sarm.data.bones)} != {expected_bones}")
    if any(abs(s - 1.0) > 0.001 for s in sarm.scale) or any(abs(s - 1.0) > 0.001 for s in shoe.scale):
        fail(f"Object scale mismatch: arm={tuple(sarm.scale)}, shoe={tuple(shoe.scale)}")

    max_pos_err = 0.0
    max_rot_err = 0.0
    for b in sarm.data.bones:
        if b.name not in ref_bones:
            fail(f"Extra bone {b.name}")
            continue
        par = b.parent.name if b.parent else None
        if par != ref_bones[b.name][1]:
            fail(f"Parent mismatch {b.name}: got {par}, expected {ref_bones[b.name][1]}")
        ls = models.get((b.name, "LimbNode"), {}).get("Lcl Scaling")
        if ls and any(abs(v - 1.0) > 0.001 for v in ls):
            fail(f"Bone {b.name} Lcl Scaling {ls} != (1,1,1)")
        gm = sarm.matrix_world @ b.matrix_local
        rm = ref_bones[b.name][0]
        pe = (gm.translation - rm.translation).length
        re = math.degrees(gm.to_quaternion().rotation_difference(rm.to_quaternion()).angle)
        max_pos_err = max(max_pos_err, pe)
        max_rot_err = max(max_rot_err, re)

    missing_bones = set(ref_bones) - {b.name for b in sarm.data.bones}
    if missing_bones:
        fail(f"Missing bones: {sorted(missing_bones)}")
    if max_pos_err > 0.02:
        fail(f"Max bone position diff {max_pos_err:.4f}cm > 0.02cm")
    if max_rot_err > 0.05:
        fail(f"Max bone rotation diff {max_rot_err:.4f}deg > 0.05deg")

    # 4. Mesh, UV, grounding, clipping, normals, materials
    me = shoe.data
    if [u.name for u in me.uv_layers] != ["UVMap"]:
        fail(f"UV layers {[u.name for u in me.uv_layers]} != ['UVMap']")
    if len(me.color_attributes) != 0:
        fail(f"Color attributes {len(me.color_attributes)} != 0")

    mw_shoe = shoe.matrix_world
    ws = [mw_shoe @ v.co for v in me.vertices]
    l_pts = [w for w in ws if w.x > 0.0]
    r_pts = [w for w in ws if w.x < 0.0]
    l_minz = min(w.z for w in l_pts) if l_pts else 999.0
    r_minz = min(w.z for w in r_pts) if r_pts else 999.0
    if not (-0.05 <= l_minz <= 0.10) or not (-0.05 <= r_minz <= 0.10):
        fail(f"Ground contact minZ out of [-0.05, 0.10]cm: L={l_minz:.3f}, R={r_minz:.3f}")

    pen_cnt = 0
    for w in ws:
        if w.z >= 2.5:
            loc, nrm, _, _ = wb_bvh.find_nearest(w)
            if loc is not None and (w - loc).dot(nrm) < -0.01:
                pen_cnt += 1
    if pen_cnt > 0:
        fail(f"BVHTree body penetration vertices={pen_cnt} > 0")

    shoe_bvh = BVHTree.FromPolygons([v.copy() for v in ws], [tuple(poly.vertices) for poly in me.polygons])
    top_s = max(w.z for w in ws) + 0.5
    bmw = barm.matrix_world
    c_polys = {}
    for sd in "lr":
        k = bmw @ barm.pose.bones["calf_" + sd].head
        a = bmw @ barm.pose.bones["foot_" + sd].head
        bh = bmw @ barm.pose.bones["ball_" + sd].head
        h = bh - a
        h.z = 0.0
        t = bh + h.normalized() * 5.0 - Vector((0.0, 0.0, 0.5))
        c_polys[sd] = [k, a, bh, t]
    face_poke = 0
    for v in posed_obj.data.vertices:
        q = v.co
        if not (2.5 <= q.z < top_s and 3.0 < abs(q.x) < 30.0):
            continue
        poly = c_polys["l" if q.x >= 0.0 else "r"]
        best, bd = None, 1e9
        for a, b in zip(poly[:-1], poly[1:]):
            ab = b - a
            t = max(0.0, min(1.0, (q - a).dot(ab) / max(1e-8, ab.length_squared)))
            c = a + ab * t
            dd = (q - c).length
            if dd < bd:
                best, bd = c, dd
        dv = q - best
        length = dv.length
        if length > 1e-3:
            hit = shoe_bvh.ray_cast(best, dv / length, max(0.0, length - 0.05))
            if hit[0] is not None:
                face_poke += 1
    if face_poke > 0:
        fail(f"Face poke-through skin vertices={face_poke} > 0")

    max_x_l = max(w.x for w in l_pts) if l_pts else 0.0
    outer_nxs = [
        (mw_shoe.to_3x3() @ v.normal).normalized().x
        for v, w in zip(me.vertices, ws)
        if w.x > max_x_l - 0.5 and 1.5 < w.z < 10.0
    ]
    mean_outer_nx = sum(outer_nxs) / float(len(outer_nxs)) if outer_nxs else 0.0
    if mean_outer_nx <= 0.30:
        fail(f"Outer normal mean_outer_nx={mean_outer_nx:.3f} <= 0.30 (possible inverted normals)")

    ck = p.get("check", {})
    require_normal = bool(ck.get("require_normal", True))
    for m in me.materials:
        if not m or not m.use_nodes or not m.node_tree:
            continue
        nt = m.node_tree
        bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf is None:
            continue
        if not bsdf.inputs["Base Color"].links or not has_upstream_tex_image(bsdf.inputs["Base Color"]):
            fail(f"Material {m.name} Base Color has no valid texture link")
        if require_normal and not bsdf.inputs["Normal"].links:
            fail(f"Material {m.name} Normal has no texture link")
        for n in nt.nodes:
            if n.type == 'TEX_IMAGE' and n.image:
                abs_p = bpy.path.abspath(n.image.filepath)
                if not abs_p or not os.path.exists(abs_p):
                    fail(f"Material {m.name} texture missing on disk: {abs_p}")

    # 5. Skinning integrity & dynamic walk-flex tests
    vg = {g.index: g.name for g in shoe.vertex_groups}
    unweighted = 0
    bad_sum = 0
    cross_side = 0
    for v, w in zip(me.vertices, ws):
        other = "_r" if w.x > 0.0 else "_l"
        tot = sum(g.weight for g in v.groups)
        if tot < 0.01:
            unweighted += 1
        elif abs(tot - 1.0) > 0.02:
            bad_sum += 1
        for g in v.groups:
            if g.weight > 0.01 and vg[g.group].endswith(other):
                cross_side += 1
    if unweighted or bad_sum or cross_side:
        fail(f"Weights error: unweighted={unweighted}, bad_sum={bad_sum}, cross_side={cross_side}")

    bpy.context.view_layer.objects.active = sarm
    bpy.ops.object.mode_set(mode='POSE')
    spb = sarm.pose.bones
    ax_l = axes["l"]
    ball_l = spb["ball_l"]
    c = (sarm.matrix_world @ ball_l.head).copy()
    ball_l.matrix = (Matrix.Translation(c) @ Matrix.Rotation(math.radians(-30.0), 4, ax_l) @ Matrix.Translation(-c)) @ ball_l.matrix
    bpy.context.view_layer.update()
    ev = shoe.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    def_ball = [mw_shoe @ v.co for v in ev.vertices]
    shoe.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh_clear()
    heel_disp = max(
        ((def_ball[i] - ws[i]).length for i in range(len(ws)) if ws[i].x > 0.0 and ws[i].y > 2.0 and ws[i].z < 6.0),
        default=0.0,
    )
    if heel_disp > 0.05:
        fail(f"Ball +30deg heel displacement={heel_disp:.3f}cm > 0.05cm")

    sk = p.get("skin", {})
    default_stretch = 1.05 if not sk.get("use_calf", True) else 1.35
    max_stretch_limit = float(ck.get("max_stretch", default_stretch))
    worst_stretch = 1.0
    worst_info = None
    for deg in (-25.0, 25.0):
        ball_l.matrix_basis = Matrix.Identity(4)
        spb["foot_l"].matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()
        foot_l = spb["foot_l"]
        a = (sarm.matrix_world @ foot_l.head).copy()
        foot_l.matrix = (Matrix.Translation(a) @ Matrix.Rotation(math.radians(deg), 4, ax_l) @ Matrix.Translation(-a)) @ foot_l.matrix
        bpy.context.view_layer.update()
        ev2 = shoe.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        def_w = [mw_shoe @ v.co for v in ev2.vertices]
        for e in me.edges:
            i0, i1 = e.vertices
            if ws[i0].x <= 0.0:
                continue
            l0 = (ws[i0] - ws[i1]).length
            l1 = (def_w[i0] - def_w[i1]).length
            if l0 > 0.2:
                r = max(l1 / l0, l0 / l1 if l1 > 1e-4 else 99.0)
                if r > worst_stretch:
                    worst_stretch = r
                    worst_info = (deg, round(l0, 2), round(l1, 2), tuple(round(x, 1) for x in ws[i0]))
        shoe.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh_clear()
    bpy.ops.object.mode_set(mode='OBJECT')

    if worst_stretch > max_stretch_limit:
        fail(f"Ankle ±25deg max edge stretch={worst_stretch:.2f}x > {max_stretch_limit:.2f}x at {worst_info}")

    print(
        f"SUMMARY {args.name}: bones={expected_bones} pos_err={max_pos_err:.5f}cm rot_err={max_rot_err:.5f}deg | "
        f"body_foot_minZ={body_foot_minz:.2f}cm shoe_minZ=({l_minz:.2f},{r_minz:.2f})cm pen={pen_cnt} face_poke={face_poke} | "
        f"outer_nx={mean_outer_nx:.3f} heel_disp={heel_disp:.4f}cm max_stretch={worst_stretch:.3f}x"
    )
    if failures:
        print(f"CHECK_RESULT {args.name}: FAILED ({len(failures)} errors)")
        sys.exit(1)
    print(f"CHECK_RESULT {args.name}: PASS")


if __name__ == "__main__":
    main()
