# Hem and sleeve trimming for Mod authors

Use a game and SDK that both support `CreatorGarmentLengths`. Restart the SDK after updating it. Players can change lengths in the creator and the sect outfit editor without Lua.

## Make the material first

For automatic tiers, register the mesh in `CreatorGarmentDye` and assign a compatible `DyeMaterial` to each slot that needs trimming. Add a length row only to customize the cut. Whole sections such as a belt or an independent left sleeve use `CreatorGarmentParts` instead. Leave the parts table's `Lengths` array empty.

1. In the SDK, open `/Game/Configs/CharacterCreator/Ext/Materials/`. Match your original fabric to a parent below.
2. Keep the mesh's original material instance. Duplicate the instance into `/Game/Mods/MyMod/` and reparent the copy to the matching trimming material. Alternatively create a child instance and set your textures, values and static switches. Check both sides of the fabric. Use **Masked** on the trim instance. Override Blend Mode in Material Property Overrides if necessary. Original slots may be Masked or Opaque. Keep the default `Creator Cut` parameters.
3. Assign the new instance's full object path to `DyeMaterial` on each target dye slot, including lining or trim that should move with the hem. Use the mesh slot name. For trimming alone set `bDyeable=false` and omit color zones. For both features retain your zone definitions.
4. Cook the Mod with its own instances and textures under its Mod directory. Keep the SDK parents at their original paths. Leave `DyeMaterial` empty on `Translucent` dye slots, which do not support trimming. Mixed garments can still trim fabric slots.

| Fabric | Dye slot `Parent` | Trimming parent |
| --- | --- | --- |
| Cotton | `BuLiao` | `M_CreatorDye_BuLiao` |
| Linen | `Build` | `M_CreatorDye_Build` |
| Silk | `Cloth` | `M_CreatorDye_Cloth` |

## Register the garment

Use the same stable row name as the dye table. Register each mesh once, with distinct IDs for different meshes. In the SDK, create a `CreatorGarmentLengthRow` table, assign it to `CreatorGarmentLengths` in `DA_ModDataAsset.DataTables`, and leave `bOverrideData` off. Enable `NewGameLoad` for the new game creator. If you maintain JSON by hand, use the examples below instead of registering the same tables twice. Replace paths, garment ID, slot name and dimensions with your own.

**ModInfo.json** — merge these entries with your existing metadata.

```json
{
  "NewGameLoad": true,
  "DataTableConfigs": [
    {
      "ConfigType": "CreatorGarmentDye",
      "JsonFile": "Config/CreatorGarmentDye.json",
      "StructName": "/Script/EastRimWorld.CreatorGarmentDyeRow",
      "bOverrideData": false
    },
    {
      "ConfigType": "CreatorGarmentLengths",
      "JsonFile": "Config/CreatorGarmentLengths.json",
      "StructName": "/Script/EastRimWorld.CreatorGarmentLengthRow",
      "bOverrideData": false
    }
  ]
}
```

**Config/CreatorGarmentDye.json** — a whole-slot dye zone and an explicit trim instance.

```json
{
  "StructName": "/Script/EastRimWorld.CreatorGarmentDyeRow",
  "Rows": {
    "MyMod_Robe_W": {
      "SkeletalMesh": "/Game/Mods/MyMod/SK_Robe_W.SK_Robe_W",
      "EquipSlotId": "Top",
      "MaterialSlots": [
        {
          "MaterialSlotName": "Robe_Main",
          "Parent": "BuLiao",
          "DyeMaterial": "/Game/Mods/MyMod/MI_Robe_Cut.MI_Robe_Cut",
          "bDyeable": true,
          "SlotIdR": "Body",
          "DisplayNameKeyR": "CE_Dye_Body",
          "RefLumR": 0.35
        }
      ]
    }
  }
}
```

**Config/CreatorGarmentLengths.json** — optional per-garment cuts.

```json
{
  "StructName": "/Script/EastRimWorld.CreatorGarmentLengthRow",
  "Rows": {
    "MyMod_Robe_W": {
      "Kind": "HemAndSleeve",
      "HemCalfZ": 35.0,
      "HemKneeZ": 48.0,
      "SleeveMidDist": 55.0,
      "SleeveShortDist": 35.0,
      "EdgeDarken": 0.35,
      "EdgeWidth": 1.2,
      "MaterialSlots": ["Robe_Main"],
      "bSleeveBaked": false
    }
  }
}
```

The game processes the same Mod's dye registrations first. Declare dependencies on other Mods whose garments you use. Length rows are add-only. When tables merge, existing rows win even if another entry changes the case or requests an override. Within one JSON file, use each ID only once in `Rows`, regardless of case. The JSON parser may keep only the last occurrence before the tables are merged. Rejected rows are logged and do not block other valid rows.

## Field reference

Use **reference-pose mesh space**, in centimetres. In regular mode an omitted or non-positive cut height or distance requests automatic measurement.

| Field | Meaning |
| --- | --- |
| `Kind` | `Auto` (default) checks the skeleton, bounds and exclusion keywords. Use `Hem`, `Sleeve`, `HemAndSleeve` or `None` for explicit axes or to disable length options. |
| `HemCalfZ`, `HemKneeZ` | Absolute cut heights. Automatic `Calf` and `Knee` keep about 70% and 50% of the waist-to-hem span. When setting both, keep Calf below Knee. The cut cannot go above mid-thigh. |
| `SleeveMidDist`, `SleeveShortDist` | Horizontal reach from the body centre. Mid is about 20% from elbow to wrist and Short about 45% from shoulder to elbow. In regular mode keep Short smaller than Mid when setting both. |
| `MaterialSlots` | Array of dye table slot names shared by both axes. An empty array includes all eligible slots. Each explicit name needs a registered, non-Translucent slot with a trim instance. |
| `EdgeDarken`, `EdgeWidth` | Edge darkening (0–1) and transition width. Negative values use the game defaults. |
| `bSleeveBaked` | Defaults to false for vertical cuts with wrist-height protection. Set true to use the following custom planes. |

For angled or wide sleeves measure on the positive X side. Vectors use `{"X": 1, "Y": 0, "Z": 0}`.

- `SleeveArmS`, `SleeveArmE`, `SleeveArmW` are shoulder, elbow and wrist positions. Both arm segments need length.
- `SleeveMidDir` and `SleeveShortDir` are unit plane normals along the forearm and upper arm respectively. A zero vector (default) disables that tier.
- In baked mode, `SleeveMidDist` and `SleeveShortDist` are signed plane offsets, computed as the dot product of the corresponding unit normal and a point on the plane. Zero and negative offsets are valid and do not trigger automatic measurement.
- `SleeveMidRadius` and `SleeveShortRadius` limit trimming to points near the arm segments. Non-positive values disable the limit. `SleeveMidMinZ` and `SleeveShortMinZ` protect fabric below a height. The default −100000 removes the height limit.

## Lua and troubleshooting

Query while the garment is worn. Set only an available tier on the requested axis.

```lua
local L = UE.UModLuaLibrary
local A = UE.ECEGarmentLengthAxis
local id = "MyMod_Robe_W"
for _, opt in pairs(L.GetGarmentLengthOptions(Character, id)) do
    if opt.bAvailable and opt.Axis == A.Hem and tostring(opt.TierId) == "Calf" then
        L.SetCharacterGarmentLength(Character, id, A.Hem, opt.TierId)
        break
    end
end
```

For sleeves use `A.Sleeve` and `"Mid"` or `"Short"`. Read with `L.GetCharacterGarmentLength(Character, id, A.Hem)` and restore the original hem with `L.SetCharacterGarmentLength(Character, id, A.Hem, "")`.

- `bCanCut=true` means there are parts or length options. Original length is always selectable when listed. If Calf and Knee are both listed but disabled, check the slot name, cooked `DyeMaterial`, blend mode and cut parameters. A dye-only setup can work without an explicit instance.
- Missing tiers can indicate mesh bounds, bones, mid-thigh protection or a zero baked normal. If the row is missing, search the Mod log for `CreatorGarmentLengths` and the ID.
- If a tier is enabled but leaves fabric uncut, check the Masked override, plane position and every layer's material slot. Test each axis and both together, dye and restore, re-equip and compare the preview with the outfit in game.
