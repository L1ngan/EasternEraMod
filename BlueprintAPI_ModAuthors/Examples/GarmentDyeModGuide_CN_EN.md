# 丝袜和半透明面料怎么染色 · Dyeing stockings and sheer fabrics

## 给 MOD 作者

你好，**普通自制丝袜可以染色，半透明花边也能单独调色。** 半透明染色需要支持 `Parent = Translucent` 的游戏和 SDK。原有 MOD 不用改。如果需要兼容旧版游戏，请沿用原材质和原有染色配置，避免引用新版母材质。

| 你的服饰 | 怎么配置 |
|---|---|
| 普通丝袜，袜身用 `Masked`（遮罩）或 `Opaque`（不透明） | 使用兼容的材质实例，在 `CreatorGarmentDye` 登记袜身槽。官方 `W_Silkstockings_02` 已配置可染区。 |
| 袜身可染，花边用 `Translucent`（半透明） | 花边要保持原色就只登记袜身。想单独调色时，按下方示例为花边登记 `Trim` 区。纱袖、纱裙同理。 |
| 整件共用一个半透明槽 | 使用下方的半透明材质实例。整件同色只填 R 区，省略 `Mask`。分区时在 `Mask` 填遮罩贴图路径。RGB 划分区域，遮罩 Alpha 控制染色强度，全白为最强。底图 Alpha 仍控制透明度。 |
| 游戏的丝袜互动组件管理该网格 | 游戏会跳过整张网格，保留拉扯和撕裂效果。官方 `W_Silkstockings_01` 属于这种情况，单改 `bDyeable` 也不会开放染色。 |

### 如何设置

1. **普通布料**用 SDK 的 `Content/Art/Meshes/Actor/F_Materials/` 下的 `M_Build` 或 `M_BuLiao` 创建材质实例，`Parent` 分别填 `Build` 或 `BuLiao`。保留默认的 `Masked` 和静态开关即可。
2. **半透明面料**用 SDK 的 `Content/Configs/CharacterCreator/Ext/Materials/M_GarmentDye_Translucent` 在自己的 MOD 目录创建材质实例，赋给对应槽，`Parent` 填 `Translucent`。把底图填入 `BaseColorTexture`，不透明度等于底图 Alpha 乘以 `Opacity`（默认 0.5），限制在 0～1。染色只改变 RGB。仅切换普通材质的混合模式无法启用染色。
3. 参照下方 JSON，把行名、网格路径和槽名换成自己的。每张网格只登记一行，已发布的行名保持不变。只染色时两类槽都留空 `DyeMaterial`。普通布料若还要[裁剪衣摆或袖长](./GarmentLengthsModGuide_CN.md)，需为相应槽填写裁剪材质实例。半透明染色槽不参与拉扯和长度裁剪。

## For mod authors

**You can dye regular custom stockings and give sheer lace its own color.** Translucent dyeing requires both a game build and an SDK that support `Parent = Translucent`. Existing mods need no changes. For older game builds, keep the original materials and dye registrations so your mod has no dependency on the new parent material.

| Your garment | What to do |
|---|---|
| Regular stockings with a `Masked` or `Opaque` body | Use a compatible material instance and register the body slot in `CreatorGarmentDye`. The game's `W_Silkstockings_02` has a dye zone configured. |
| Dyeable body with `Translucent` lace | To keep the lace unchanged, register only the body. To dye the lace separately, give it the `Trim` zone shown below. The same applies to sheer sleeves and skirt panels. |
| One translucent slot for the whole garment | Use the translucent material instance described below. For one color, define only the R zone and omit `Mask`. For multiple zones, set `Mask` to the mask texture path. RGB defines the zones and mask alpha controls dye strength. Use white for full strength. The base texture's alpha still controls transparency. |
| A mesh managed by the game's stocking interaction component | The game skips the whole mesh to preserve pulling and tearing effects. This applies to `W_Silkstockings_01`. Setting `bDyeable` alone cannot enable dyeing. |

### Setup

1. **Regular fabric** uses an instance of `M_Build` or `M_BuLiao` from `Content/Art/Meshes/Actor/F_Materials/` in the SDK. Set `Parent` to `Build` or `BuLiao`, respectively. Keep the default `Masked` blend mode and static switches.
2. **Sheer fabric** uses an instance of `Content/Configs/CharacterCreator/Ext/Materials/M_GarmentDye_Translucent`. Create the instance in your mod, assign it to the slot, and set `Parent` to `Translucent`. Assign your texture to `BaseColorTexture`. Its alpha multiplied by `Opacity` (default 0.5) determines opacity, clamped to 0–1. Dyeing changes only RGB. Switching the blend mode of an ordinary material alone cannot enable dyeing.
3. Replace the example row name, mesh path, and slot names. Use one row per mesh and keep published row names unchanged. For dyeing alone, leave `DyeMaterial` empty for both types of slots. To [trim hems or sleeves](./GarmentLengthsModGuide_EN.md) on regular fabric, set `DyeMaterial` to a compatible material instance for each affected slot. Translucent dye slots skip pulling and length trimming.

## 最小示例 · Minimal example

假设你的下装网格（`Bottom`）已经能穿。袜身 `Stocking_Body` 用 `M_Build` 实例，花边 `Sheer_Lace` 用半透明染色实例。两个槽各用一个独立的染色区。`MaterialSlotName` 填骨骼网格编辑器里显示的槽名。

This example uses a wearable lower-body garment (`Bottom`) with two independent dye zones. `Stocking_Body` uses an instance of `M_Build`, and `Sheer_Lace` uses the translucent dye instance. For `MaterialSlotName`, copy the slot name from the Skeletal Mesh Editor.

**1. `ModInfo.json`**

在现有 `DataTableConfigs` 数组中加入以下对象。已有染色表配置时，直接在它指向的文件里加行。

Add this object to the existing `DataTableConfigs` array. If you already have a dye table entry, add the row to the file it points to.

```json
{
  "ConfigType": "CreatorGarmentDye",
  "JsonFile": "Config/CreatorGarmentDye.json",
  "StructName": "/Script/EastRimWorld.CreatorGarmentDyeRow",
  "bOverrideData": false
}
```

**2. `Config/CreatorGarmentDye.json`**

```json
{
  "StructName": "/Script/EastRimWorld.CreatorGarmentDyeRow",
  "Rows": {
    "MyMod_Stockings_W": {
      "SkeletalMesh": "/Game/Mods/MyMod/SK_Stockings_W.SK_Stockings_W",
      "EquipSlotId": "Bottom",
      "MaterialSlots": [
        {
          "MaterialSlotName": "Stocking_Body",
          "bDyeable": true,
          "Parent": "Build",
          "SlotIdR": "Body",
          "DisplayNameKeyR": "CE_Dye_Body",
          "RefLumR": 0.35
        },
        {
          "MaterialSlotName": "Sheer_Lace",
          "bDyeable": true,
          "Parent": "Translucent",
          "SlotIdR": "Trim",
          "DisplayNameKeyR": "CE_Dye_Trim",
          "RefLumR": 0.35
        }
      ]
    }
  }
}
```

## 游戏内自检 · In-game checks

| 中文 | English |
|---|---|
| 穿上示例下装，在「染色·裁剪」里先改变袜身颜色，再单独改变花边颜色。两区应互不串色，花边的透明度保持不变。重置后两区都应回到原色。 | Equip the garment in **Dye & Trim**. Recolor the body, then the lace. Each zone should change independently and the lace should retain its transparency. Reset should restore both original colors. |
| 没有可染区时，核对网格路径、槽名、`bDyeable` 和 `SlotIdR`，并检查网格是否由丝袜互动组件管理。 | If no zones appear, check the mesh path, slot name, `bDyeable`, and `SlotIdR`. Check whether the stocking interaction component manages the mesh. |
| 色块变灰时，检查门派锁和共用同一可染区 ID 的所有槽。一个不兼容的槽就可能让整个区变灰。 | If a zone is greyed out, check the sect color lock and every slot sharing that zone ID. One incompatible slot can disable the whole zone. |
| 穿上衣件后用 Lua 调用 `GetGarmentDyeSlots(Character, "MyMod_Stockings_W")`，示例的 `Body` 和 `Trim` 两个区都应返回 `bAvailable = true`。 | In Lua, call `GetGarmentDyeSlots(Character, "MyMod_Stockings_W")` after equipping the garment. Both `Body` and `Trim` should report `bAvailable = true`. |
