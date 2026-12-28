# Body tattoos for mods

Use a game build and SDK that include `CreatorBodyTattoos`. Restart the editor after updating. Each character can wear one custom tattoo over the original skin. JSON registers patterns. Your mod applies a pattern to a character through Lua.

| Goal | API |
| --- | --- |
| Apply a custom body tattoo | Register a pattern and call `SetCharacterBodyTattoo` |
| Recolor the skin's existing tattoo | `SetCharacterColorParam(ch, "TattooTint", color)` |
| Apply forehead or cheek ornaments | `SetCharacterDecal` with `Huadian` or `Mianye` |

## 1. Prepare the textures and skin

1. Place your mask and optional normal map in `/Game/Mods/MyInk/`. The mask's red channel controls coverage. Black preserves skin, white applies the full tint, and gray softens the ink. Use Masks compression with sRGB off. Use Normalmap compression for a tangent-space normal map. Omit `NormalTexture` for flat ink. Both must be regular 2D textures with virtual texture streaming off. Leave a black border and set addressing to Clamp.
2. The standard adult bodies (AG04) and `/Game/CharacterEditor/Base/Materials/M_Skin` already support this layer. For a **custom body skin**, use the SDK function `/Game/CharacterEditor/Base/Materials/MaterialFunctions/MF_CreatorBodyTattoo`. Connect the original base color and tangent normal to `SkinColor` and `SkinNormal`. Route the `BaseColor` and `Normal` outputs back to those channels. Preserve clothing and opacity masks, roughness and static switches. Use this function only on body skin slots. Skins using the updated `MF_Tattoo` already include it, so connect it only once.
3. The game writes only to compatible slots on the body component. Keep the function's texture parameters `Mask` and `Normal`, vector parameters `Tint`, `Offset` and `Scale`, and scalar parameters `Opacity`, `Angle` and `Use Normal`. Each name starts with `Creator Tattoo `. Keep the defaults, especially `Creator Tattoo Opacity = 0`. A skin with only the old `Tattoo Tint` parameter cannot display this layer.
4. Use the body's **UV0** layout. At default settings the pattern covers the full UV square. Positive X moves right and positive Y moves down. The pattern scales about its center, then rotates clockwise for positive angles. The center is `(0.5, 0.5) + OffsetUV`. Skin outside the rectangle stays unchanged. Check seams, overlapping islands and mirrored UVs. To fit a sleeve tattoo across islands, paint on the full body UV layout and use zero offset, zero rotation and unit scale.

## 2. Register patterns

Copy the empty SDK table `/Game/Configs/CharacterCreator/Ext/DT_CreatorBodyTattoos` into your mod folder, rename the copy and fill it in. Add it to `DA_ModDataAsset.DataTables`, select `CreatorBodyTattoos` and disable overrides. You can also register the same data by hand with the two JSON blocks below. Choose one method.

Merge this fragment into **ModInfo.json**, retaining your other metadata and tables. Enable `NewGameLoad` for new-game loading.

```json
{
  "NewGameLoad": true,
  "DataTableConfigs": [
    {
      "ConfigType": "CreatorBodyTattoos",
      "JsonFile": "Config/CreatorBodyTattoos.json",
      "StructName": "/Script/EastRimWorld.CreatorBodyTattooRow",
      "bOverrideData": false
    }
  ]
}
```

In **Config/CreatorBodyTattoos.json**, the row name is the stable pattern ID. Replace the texture paths and body types with your own. Remove the normal field if you have no normal map.

```json
{
  "StructName": "/Script/EastRimWorld.CreatorBodyTattooRow",
  "Rows": {
    "MyInk_Crane": {
      "Mask": "/Game/Mods/MyInk/T_Crane_Mask.T_Crane_Mask",
      "NormalTexture": "/Game/Mods/MyInk/T_Crane_N.T_Crane_N",
      "BodyTypeIds": [
        "ERWFemaleAdult",
        "ERWMaleAdult"
      ],
      "DefaultColor": {
        "R": 0.08,
        "G": 0.04,
        "B": 0.02,
        "A": 1
      },
      "DefaultOpacity": 0.85,
      "DefaultOffsetUV": {
        "X": 0.1,
        "Y": -0.18
      },
      "DefaultScaleUV": {
        "X": 0.18,
        "Y": 0.22
      },
      "DefaultRotationDegrees": 15
    }
  }
}
```

Rows are add-only. Existing IDs win even with `bOverrideData`. Use a mod prefix and up to 128 letters, digits, underscores or hyphens. Avoid `None`. Names are case-insensitive. Use each ID only once per JSON file and keep IDs stable after release so saved tattoos still resolve.

| JSON field | Default and range | Lua state field |
| --- | --- | --- |
| `Mask` | Required mask asset path | Select by `PatternId` |
| `NormalTexture` | Optional normal asset path | Follows the pattern |
| `BodyTypeIds` | Empty accepts all compatible body types. Match the exact IDs returned by `GetCharacterBodyTypeId(ch)` | Filters listing and application |
| `DefaultColor` | Black. Linear RGB in 0–1. Alpha is ignored | `Color` |
| `DefaultOpacity` | 1. Range 0–1. Zero hides the ink and keeps the record | `Opacity` |
| `DefaultOffsetUV` | (0, 0). Each axis −1 to 1 | `OffsetUV` |
| `DefaultScaleUV` | (1, 1). Each axis 0.001 to 4 | `ScaleUV` |
| `DefaultRotationDegrees` | 0 degrees. Wrapped to [−180, 180) | `RotationDegrees` |

## 3. Apply, read and clear in Lua

Call `ApplyCrane(ch)` from your mod's Lua callback on a loaded character. Each list entry is a ready-to-use `FModBodyTattooState`. Omit any assignments below to keep the corresponding row defaults.

```lua
local L = UE.UModLuaLibrary
local function ApplyCrane(ch)
    if not L.IsBodyTattooSupported(ch) then return false end
    local patterns = L.GetBodyTattooPatterns(ch)
    for i = 1, patterns:Num() do
        local ink = patterns[i]
        if tostring(ink.PatternId) == "MyInk_Crane" then
            ink.Color = UE.FLinearColor(0.1, 0.05, 0.02, 1.0)
            ink.Opacity = 0.75
            ink.OffsetUV = UE.FVector2D(0.10, -0.18)
            ink.ScaleUV = UE.FVector2D(0.18, 0.22)
            ink.RotationDegrees = 30
            return L.SetCharacterBodyTattoo(ch, ink)
        end
    end
    return false
end
```

| Function on `UE.UModLuaLibrary` | Result |
| --- | --- |
| `IsBodyTattooSupported(ch)` | True when the body mesh and a compatible skin are ready |
| `GetBodyTattooPatterns(ch)` | Array of default states for this body type, sorted by ID. Listing does not load every texture |
| `GetCharacterBodyTattoo(ch)` | Saved state from the active mod override. An empty state has `tostring(state.PatternId) == "None"` |
| `SetCharacterBodyTattoo(ch, state)` | Takes a complete state and returns a boolean. A new `UE.FModBodyTattooState()` starts with struct defaults. Use the array entry for row defaults |
| `ClearCharacterBodyTattoo(ch)` | Clears the custom tattoo while preserving skin, face and garment settings. Also works with a missing pattern or an incompatible body type |

The tattoo shares the character's existing extended appearance record. The last mod to change that record owns it. Disabling the owner suspends the whole override. Temporary characters are excluded. Edit the sect master for characters that share the master's appearance. Changes are saved and reapplied after loading or changing apparel. An incompatible body type or missing pattern hides the tattoo but keeps the record. A successful write updates the record. Rendering follows on the next appearance refresh.

## 4. Before release

- Cook your custom mask, normal and skin assets. Keep the SDK's shared function at its original path.
- If support is false, check the body component, material function and loading state. If the list is empty, check the config type, row struct and body IDs. For rejected writes, search the mod log for `CreatorBodyTattoos`, `SetCharacterBodyTattoo` and the ID. Invalid assets or values leave the previous state intact.
- For a saved but invisible tattoo, check clothing coverage, UV islands, the red channel, opacity and the active body type. Test with and without a normal map, change clothes, save, reload, clear and check the original skin.
