# 衣摆与袖长裁剪 · Mod 作者指南

适用于配置类型列表中已有 `CreatorGarmentLengths` 的游戏和 SDK。请同步更新两端并重新打开 SDK。玩家穿上衣件后，可以在「染色·裁剪 → 裁剪 → 长度」调整下摆与袖长。只提供选项无需写 Lua。

## 1. 已经能染色，下一步做什么

| 目标 | 需要做的事 |
| --- | --- |
| 使用自动计算的七分、五分、中袖、短袖 | 按第 2 节制作裁剪材质实例，在已有 `CreatorGarmentDye` 的目标槽填写 `DyeMaterial`。可以不建长度表。 |
| 指定衣摆或袖口位置、只裁某几个槽、只开放一个方向 | 再按第 3 节登记同名 `CreatorGarmentLengths` 行。 |
| 宽袖、斜袖出现残片或切到衣身 | 依照第 5 节定制袖长切面，或让袖子使用独立材质槽。 |
| 整个左袖、右袖、腰带独立显隐 | 使用 [服饰部件显隐指南](./GarmentPartsModGuide_CN.md) 中的 `CreatorGarmentParts`。部件行的 `Lengths` 保持为空。 |

`GetCharacterGarments` 的 `bCanCut=true` 表示能列出部件或长度选项。Lua 中列出的原长总能恢复。**当原长可用而 Calf、Knee 均为 false 时，先查 DyeMaterial。** 长度表控制切口位置，材质负责实际裁切。只写表不能让普通染色材质产生切口。

## 2. 制作每个槽的裁剪材质

在 SDK 内容浏览器的 `/Game/Configs/CharacterCreator/Ext/Materials/` 中选择与原槽同族的母材质。

| 原材质族 | 染色槽的 `Parent` | 裁剪母材质 |
| --- | --- | --- |
| 棉布 | `BuLiao` | `M_CreatorDye_BuLiao` |
| 麻 | `Build` | `M_CreatorDye_Build` |
| 丝 | `Cloth` | `M_CreatorDye_Cloth` |

1. 保留网格上的原材质实例。复制该实例到 `/Game/Mods/你的Mod名/` 下，给副本换成上表对应的母材质。也可以新建该母材质的实例，填入原来的贴图和数值。核对静态开关、双面、透明遮罩与原槽一致。
2. 裁剪实例的混合模式使用 **Masked**。如果母材质默认是 Opaque，在实例的 Material Property Overrides 中勾选 Blend Mode 并选 Masked。原槽可用 Masked 或 Opaque。保留 `Creator Cut` 系列参数的母材质默认值，让游戏写入切口。不要把普通染色实例直接当裁剪实例。
3. 在 `CreatorGarmentDye.MaterialSlots` 的目标槽中，将 `DyeMaterial` 指向刚做的副本。用网格上的实际材质槽名。绣边、里衬和衣身要一起裁时，每个相关槽都需配置。只裁不染可以用 `bDyeable=false`，省略染色分区。保留已有染色配置即可同时染色和裁剪。
4. 将实例及其自制贴图一起打包，确认 JSON 引用的实例已烹饪。把自制实例和贴图放在本 Mod 目录，打包时选择 Cook。SDK 自带母材质沿用原路径，无需把官方资源复制到 Mod 目录。
5. `Parent=Translucent` 的染色槽不参与长度裁剪，保持 `DyeMaterial` 为空。混合衣件可以只裁布料槽。不要把整件半透明薄纱直接改成 Masked 来套用示例。

## 3. 注册示例

假设 Mod 名为 `MyMod`，上衣的稳定 ID 为 `MyMod_Robe_W`。替换示例网格、材质实例和槽名，位置数值根据实际模型测量。男、女使用不同网格时各登记一组。每个网格在染色表只登记一次，原行名发布后请保持不变。

**使用 SDK 导出**时，在 Mod 目录创建行结构为 `CreatorGarmentLengthRow` 的数据表，使用染色表的行名。把表加入 `DA_ModDataAsset.DataTables`，选择 `CreatorGarmentLengths`，关闭 `bOverrideData`。需要新游戏捏人读取时，启用 `NewGameLoad`。生成的配置和下面手写 JSON 二选一，避免重复登记。

**手写 JSON** 时，把以下条目合并进 `ModInfo.json`，保留其他元数据与表。已有染色表条目时只添加长度表条目。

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

**Config/CreatorGarmentDye.json** 登记网格和可裁的槽。这里整槽可染，只设 R 区。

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

**Config/CreatorGarmentLengths.json** 只写需要定制的衣件。表名为复数，行结构名为单数。键就是 `GarmentId`，行内不再填 ID。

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

同一个 Mod 内先处理染色登记，长度表排在前面也可以。跨 Mod 引用衣件需声明依赖。长度表只新增行，行名不区分大小写，不能通过 `bOverrideData=true` 覆盖官方或先加载的行。无效行会跳过，其他有效行继续处理。同一份 JSON 的 `Rows` 中，每个 ID 只写一次，大小写不同也算重复。JSON 解析时重复键可能只保留最后一项，游戏合并表之前就会丢失前一项。

## 4. 基础字段与测量

坐标以**骨骼网格参考姿态**为准，距离和高度单位为厘米。不要使用场景世界坐标。普通模式下四个切口数值省略或不大于零时自动计算。只填需要调整的字段即可。

| 字段 | 类型与默认值 | 说明 |
| --- | --- | --- |
| `Kind` | 枚举，`Auto` | `Auto` 按骨骼、网格范围和排除词判定，`Hem` 只开下摆，`Sleeve` 只开袖长，`HemAndSleeve` 两者都开，`None` 关闭这件衣服的长度档。 |
| `HemCalfZ` | 数值，0 | 七分档 `Calf` 的绝对 Z 高度。自动时从腰线向下保留约 70% 的衣摆。 |
| `HemKneeZ` | 数值，0 | 五分档 `Knee` 的绝对 Z 高度。自动时保留约 50%。两个高度都手填时，五分必须更高。两档切口均不能高于大腿中点。 |
| `SleeveMidDist` | 数值，0 | 中袖 `Mid`。普通模式为从身体中线到袖口的水平距离，自动位置在肘向腕约 20% 处。 |
| `SleeveShortDist` | 数值，0 | 短袖 `Short`。自动位置在肩向肘约 45% 处。普通模式两个距离都手填时，短袖必须更小。 |
| `MaterialSlots` | 名称数组，`[]` | 这里填染色表里的 `MaterialSlotName` 字符串，两个方向共用。空数组允许所有已登记且具备裁剪材质的槽参与。显式列出的每个槽都须已登记并配好裁剪实例。 |
| `EdgeDarken` | 数值，−1 | 切边加深，0～1，负数使用游戏默认值。 |
| `EdgeWidth` | 数值，−1 | 边缘过渡宽度，负数使用游戏默认值。 |
| `bSleeveBaked` | 布尔，`false` | 普通袖长使用竖直切面和手腕高度限制。设为 `true` 后按下一节数据逐档裁切。 |

## 5. 定制斜袖或宽袖

`bSleeveBaked=true` 时，用参考姿态网格空间中 **X 为正的一侧** 测量肩、肘、腕。坐标和法线使用向量，例如 `{"X": 1, "Y": 0, "Z": 0}`。先选切面经过的点 P，再计算单位法线 N 与 P 的点积作为 Dist。建议在袖口截面观察是否切到躯干或留下悬空布片。

| 字段 | 值和作用 |
| --- | --- |
| `SleeveArmS`、`SleeveArmE`、`SleeveArmW` | 依次为肩、肘、腕位置，分别对应 upperarm、lowerarm、hand。每段要有长度。 |
| `SleeveMidDir`、`SleeveShortDir` | 中袖和短袖切面法线。中袖沿肘到腕，短袖沿肩到肘。零向量关闭对应档，默认均为零。 |
| `SleeveMidDist`、`SleeveShortDist` | 分别沿对应单位法线的有符号切面距离，允许零或负数，此模式不会自动推算。 |
| `SleeveMidRadius`、`SleeveShortRadius` | 到手臂骨段的允许半径。超过半径的布料保留，默认 0，不大于零时不限。 |
| `SleeveMidMinZ`、`SleeveShortMinZ` | 只裁该高度以上的布料，默认 −100000 表示不限。 |

## 6. Lua 和验收

在 Mod 脚本里传入已穿上此衣件的角色。先按轴和档位查询，再设置可用项。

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

中袖用 `A.Sleeve` 和 `"Mid"`。查询当前值用 `L.GetCharacterGarmentLength(Character, id, A.Hem)`。恢复原长用 `L.SetCharacterGarmentLength(Character, id, A.Hem, "")`。同一件衣服的下摆和袖长分别设置。

| 现象 | 排查顺序 |
| --- | --- |
| 找不到衣件或选项为空 | 检查穿着的实际网格、染色行名、装备槽和 `Kind`。只登记半透明染色槽时没有长度档。 |
| 只有原长，没有某个缩短档 | 检查参考姿态、网格上下沿、腿和手臂骨骼、大腿中点限制，以及定制袖长法线。 |
| 能列出缩短档但不可用 | 搜索日志中的衣件 ID、`长度档`、`不可裁`、`DyeMaterial`。核对实际槽名、实例路径、打包结果、材质参数与混合模式。 |
| 长度行没有生效 | 在 Mod 日志中搜索 `CreatorGarmentLengths` 和行名。核对同名登记、冲突、槽列表与数值。游戏日志出现 `Unknown ConfigType` 时更新游戏。 |
| 档位可选但没裁到，或只裁了一层 | 确认裁剪实例为 Masked、切面穿过布料，且每层的材质槽均已配置。检查自动计算与手填值的差异。 |

发布前依次检查原长、两个衣摆档、两个袖长档及组合，确认裁剪和染色可同时生效。再检查恢复原长、换装换回、宗门时装预览和弟子实际穿着。
