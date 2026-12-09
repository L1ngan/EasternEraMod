"""
Standalone UE5.6 Mod SDK Python importer for fitted high-heel FBX meshes and BP_CDA_Apparel_Feet assets.
Run inside the EasternEra Mod SDK via:
  UnrealEditor-Cmd.exe "<SDK>/EasternEra.uproject" -run=pythonscript -script="<skill>/scripts/ue_sdk_import.py" \
    -EnablePlugins=PythonScriptPlugin -unattended -nop4
Set ERW_SHOE_IMPORT_MANIFEST=/path/to/manifest.json (or pass manifest path as first script argument).
"""
import json
import os
import sys

import unreal

SKEL_PATH = "/Game/Art/Animations/Characters/Mannequins/Meshes/SK_Mannequin"
CDA_FEET_CLASS_PATH = "/Game/CharacterEditor/Base/Blueprints/DataAssets/BP_CDA_Apparel_Feet.BP_CDA_Apparel_Feet_C"


def resolve_manifest_path():
    if len(sys.argv) > 1 and os.path.exists(sys.argv[1]):
        return sys.argv[1]
    env_path = os.environ.get("ERW_SHOE_IMPORT_MANIFEST", "")
    if env_path and os.path.exists(env_path):
        return env_path
    raise RuntimeError(
        "Missing import manifest. Pass manifest.json as sys.argv[1] or set ERW_SHOE_IMPORT_MANIFEST."
    )


def apply_anatomies(cda, anatomy_names, overwrite=False):
    if not anatomy_names:
        return "skipped (not requested)"
    existing = list(cda.get_editor_property("Anatomies") or [])
    if existing and not overwrite:
        return f"kept_existing ({len(existing)})"
    enum_cls = getattr(unreal, "EAnatomy", None)
    if enum_cls is None:
        return "manual_required (unreal.EAnatomy not exposed to Python; set ERWFemaleAdult + NPCFemale01~06 in Editor)"
    values = []
    missing = []
    for name in anatomy_names:
        val = getattr(enum_cls, name, None)
        if val is None:
            missing.append(name)
        else:
            values.append(val)
    if missing:
        return f"manual_required (unknown enum keys: {missing})"
    cda.set_editor_property("Anatomies", values)
    return f"set ({len(values)})"


def main():
    manifest_path = resolve_manifest_path()
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    skel = unreal.load_asset(manifest.get("skeleton_path", SKEL_PATH))
    if not skel:
        raise RuntimeError(f"Failed to load skeleton: {SKEL_PATH}")

    cda_class = unreal.load_class(None, CDA_FEET_CLASS_PATH)
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    mgr = unreal.InterchangeManager.get_interchange_manager_scripted()

    results = []
    for entry in manifest.get("shoes", []):
        fbx_path = entry["fbx_path"]
        dest_dir = entry["dest_dir"].rstrip("/")
        if not os.path.exists(fbx_path):
            raise FileNotFoundError(f"FBX not found: {fbx_path}")

        fbx_stem = os.path.splitext(os.path.basename(fbx_path))[0]
        mesh_asset_path = entry.get("mesh_asset_path") or f"{dest_dir}/{fbx_stem}"

        pipe = unreal.InterchangeGenericAssetsPipeline()
        pipe.set_editor_property("reimport_strategy", unreal.ReimportStrategyFlags.APPLY_NO_PROPERTIES)
        pipe.set_editor_property("use_source_name_for_asset", True)
        pipe.material_pipeline.set_editor_property("import_materials", bool(entry.get("import_materials", True)))
        pipe.animation_pipeline.set_editor_property("import_animations", False)

        common_skel = pipe.common_skeletal_meshes_and_animations_properties
        common_skel.set_editor_property("skeleton", skel)
        common_skel.set_editor_property("use_t0_as_ref_pose", False)
        common_skel.set_editor_property("import_meshes_in_bone_hierarchy", True)

        mesh_pipe = pipe.mesh_pipeline
        mesh_pipe.set_editor_property("import_skeletal_meshes", True)
        mesh_pipe.set_editor_property("import_static_meshes", False)
        # Hard rule: never let a shoe FBX overwrite SK_Mannequin reference pose
        mesh_pipe.set_editor_property("update_skeleton_reference_pose", False)

        phys_path = entry.get("physics_asset")
        if phys_path:
            phys = unreal.load_asset(phys_path)
            if not phys:
                raise RuntimeError(f"Failed to load physics_asset: {phys_path}")
            mesh_pipe.set_editor_property("create_physics_asset", False)
            mesh_pipe.set_editor_property("physics_asset", phys)
        else:
            phys = None
            mesh_pipe.set_editor_property("create_physics_asset", bool(entry.get("create_physics_asset", True)))

        params = unreal.ImportAssetParameters()
        params.is_automated = True
        params.replace_existing = True
        params.override_pipelines = [unreal.SoftObjectPath(pipe.get_path_name())]

        source_data = unreal.InterchangeManager.create_source_data(fbx_path)
        imported = mgr.import_asset(dest_dir, source_data, params)
        if not imported:
            raise RuntimeError(f"Interchange import_asset returned False for {fbx_path}")

        shoe = unreal.load_asset(mesh_asset_path)
        if not shoe:
            raise RuntimeError(f"Failed to load imported SkeletalMesh: {mesh_asset_path}")

        if shoe.get_editor_property("skeleton") != skel:
            shoe.set_skeleton(skel)
        if phys is not None:
            shoe.set_editor_property("physics_asset", phys)

        mat_slots = entry.get("material_slots") or {}
        if mat_slots:
            new_mats = []
            for slot in shoe.get_editor_property("materials"):
                sname = str(slot.get_editor_property("material_slot_name"))
                imp_name = str(slot.get_editor_property("imported_material_slot_name"))
                mp = mat_slots.get(sname) or mat_slots.get(imp_name)
                if mp:
                    mat_obj = unreal.load_asset(mp)
                    if not mat_obj:
                        raise RuntimeError(f"Failed to load material override: {mp}")
                    slot.set_editor_property("material_interface", mat_obj)
                new_mats.append(slot)
            shoe.set_editor_property("materials", new_mats)

        if not unreal.EditorAssetLibrary.save_asset(mesh_asset_path, only_if_is_dirty=False):
            raise RuntimeError(f"Failed to save SkeletalMesh: {mesh_asset_path}")

        cda_report = None
        cda_path = entry.get("cda_path")
        if cda_path:
            cda = unreal.load_asset(cda_path) if unreal.EditorAssetLibrary.does_asset_exist(cda_path) else None
            created_new = cda is None
            if created_new:
                if not cda_class:
                    raise RuntimeError(f"Cannot load BP_CDA_Apparel_Feet class: {CDA_FEET_CLASS_PATH}")
                pkg_path, asset_name = cda_path.rsplit("/", 1)
                factory = unreal.DataAssetFactory()
                factory.set_editor_property("data_asset_class", cda_class)
                cda = asset_tools.create_asset(asset_name, pkg_path, cda_class, factory)
                if not cda:
                    raise RuntimeError(f"Failed to create CDA asset at {cda_path}")

            cda.set_editor_property("RootOffset", float(entry["RootOffset"]))
            cda.set_editor_property("FootRotation", float(entry["FootRotation"]))
            cda.set_editor_property("BallRotation", float(entry["BallRotation"]))
            cda.set_editor_property("SkeletalMesh", shoe)
            if entry.get("display_name"):
                cda.set_editor_property("DisplayName", unreal.Text(str(entry["display_name"])))
            anat_status = apply_anatomies(
                cda,
                entry.get("anatomies"),
                overwrite=created_new or bool(entry.get("overwrite_anatomies", False)),
            )
            if not unreal.EditorAssetLibrary.save_asset(cda_path, only_if_is_dirty=False):
                raise RuntimeError(f"Failed to save CDA: {cda_path}")

            cda_v = unreal.load_asset(cda_path)
            cda_report = {
                "cda_path": cda_path,
                "created_new": created_new,
                "RootOffset": float(cda_v.get_editor_property("RootOffset")),
                "FootRotation": float(cda_v.get_editor_property("FootRotation")),
                "BallRotation": float(cda_v.get_editor_property("BallRotation")),
                "SkeletalMesh": cda_v.get_editor_property("SkeletalMesh").get_path_name() if cda_v.get_editor_property("SkeletalMesh") else None,
                "anatomies_status": anat_status,
            }

        shoe_v = unreal.load_asset(mesh_asset_path)
        bounds = shoe_v.get_imported_bounds()
        results.append({
            "fbx_path": fbx_path,
            "mesh_asset_path": mesh_asset_path,
            "skeleton": shoe_v.get_editor_property("skeleton").get_path_name() if shoe_v.get_editor_property("skeleton") else None,
            "bounds_extent": [round(float(bounds.box_extent.x), 3), round(float(bounds.box_extent.y), 3), round(float(bounds.box_extent.z), 3)],
            "materials": [str(m.get_editor_property("material_slot_name")) for m in shoe_v.get_editor_property("materials")],
            "cda": cda_report,
        })

    report_path = manifest.get("report_path")
    if report_path:
        os.makedirs(os.path.dirname(os.path.abspath(report_path)), exist_ok=True)
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump({"shoes": results}, f, ensure_ascii=False, indent=2)

    print("UE_SDK_IMPORT_OK")


if __name__ == "__main__":
    main()
