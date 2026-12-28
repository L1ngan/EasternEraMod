# 服饰部件显隐指南 · 袖子、腰带与高跟鞋

**Mod 作者指南 · 正式版 · 2026-12-28**

> 适用于支持 `CreatorGarmentParts` 的游戏和 Mod SDK。新建配置时，先检查 SDK 的配置类型列表中能否选到 `CreatorGarmentParts`。只改已有开关的状态可直接用第 5 节的 Lua 接口。
>
> **高跟鞋和丝袜共用一个模型**时，见第 4.2 节。请将游戏和 SDK 都更新到支持 `bControlsShoePose` 的版本。更新后重新打开 SDK，检查部件表里能否找到该字段。

本文假设你的上衣已经能在游戏里穿上。完成下面的配置后，玩家可以在「当前穿搭」选中它，进入「染色·裁剪 → 裁剪 → 部件」，单独开关左袖、右袖和腰带。**只给玩家提供开关，无需写 Lua。** 想让某个角色穿上特定款式，再用第 5 节的脚本。

## 除了袖子，还能控制什么

只要某部分属于这件衣服的骨骼网格，并且有独立的材质槽，就可以做成开关。例如裙摆、披肩、兜帽、流苏、腰饰、绑腿和鞋上的装饰。下面是当前游戏已有的配置，可以直接用第 5 节的 Lua 接口查询。最后一列是可复用的文字键。

| 部位 | 官方衣件 `GarmentId` | 部件 `PartId` | 显示名称 | `DisplayNameKey` |
| --- | --- | --- | --- | --- |
| 上衣 | `M_Bupi_Shangyi_C_08` | `Sec1` | 护腕 | `CE_Part_M_Bupi_Shangyi_C_08_1` |
| 上衣 | `M_Bupi_Shangyi_C_08` | `Sec2` | 飘带 | `CE_Part_M_Bupi_Shangyi_C_08_2` |
| 上衣 | `M_Man_Clothese01` | `Sec1` | 下裙 | `CE_Part_M_Man_Clothese01_1` |
| 上衣 | `JiangHu_ShangYi` | `Sec1` | 腰带 | `CE_Part_JiangHu_ShangYi_1` |
| 裤裙 | `W_Bupi_Kuzi_C_09` | `Sec2` | 腰饰 | `CE_Part_W_Bupi_Kuzi_C_09_2` |
| 帽子 | `F_Bupi_Hat_D_01` | `Sec0` | 垂帘 | `CE_Part_F_Bupi_Hat_D_01_0` |
| 鞋靴 | `Lengwuqing_Xie_01` | `Sec0` | 靴带 | `CE_Part_Lengwuqing_Xie_01_0` |

例如同一个 `Sec1` 在不同衣服上分别代表护腕、下裙或腰带。**请按衣件查询，不要照搬其他模型的编号。** 官方上衣 `M_Bupi_Shangyi_C_9` 把护肩和护腕合成了一个「护肩护腕」开关。想分开控制，模型也要能分开显示。

一个开关只能控制同一衣件内的区段。披肩若是上衣网格的一部分，可以随上衣登记。若是单独穿戴的披风，整件穿脱请用对应的服饰槽，披风自己的局部开关则登记在披风自己的衣件 ID 下。此表不控制角色的皮肤、四肢、头发或武器。

## 1. 先检查模型能否分开显示

一件上衣可以只用一个骨骼网格。想独立控制的部位需要占用独立的材质槽。左右袖可以用相同的材质实例和贴图，槽位要分开。只把贴图画成不同颜色、划分 UV 或给骨骼起不同名字，都无法把同一材质段切开。

在 UE 骨骼网格编辑器中切到 **LOD 0**，展开 **Sections（区段）**，逐段高亮或隔离，记录选中的实际部位和区段编号。再检查远景 LOD 中保留下来的袖子是否仍映射到各自的材质槽。

| 示例区段编号 | 高亮后看到的部位 | 材质槽示意 | 想要的效果 |
| --- | --- | --- | --- |
| 0 | 衣身 | `Body` | 一直显示，不写部件行 |
| 1 | 左袖，含左袖口 | `Sleeve_L` | 默认显示，单独开关 |
| 2 | 右袖，含右袖口 | `Sleeve_R` | 默认显示，单独开关 |
| 3 | 腰带 | `Belt` | 默认隐藏，玩家可以打开 |

**`MaterialSections` 填 LOD 0 的区段编号，从 0 开始。** 材质槽列表的序号可能和它不同。若高亮左袖时衣身也被选中，或两个区段最终映射到同一个材质槽，先拆分再登记。隐藏袖子后还要检查手臂是否完整、肩部有没有破洞、袖口有没有悬空。隐藏区段不会补出缺失的手臂或内衬。

## 2. 登记衣件和部件

**衣件已登记**时，直接使用 `CreatorGarmentDye` 中现有的行名，只添加部件表。如果衣件来自另一个 Mod，请在 `Dependencies` 中声明对它的依赖。一个网格只登记一次。

**用 SDK 编辑器建表**

1. 在自己的 Mod 目录下创建 Data Table。新衣件的行结构选择 `CreatorGarmentDyeRow`，部件表选择 `CreatorGarmentPartRow`。
2. 按下方示例填写，先保存两张表，再打开 `DA_ModDataAsset`，在 `DataTables` 中分别选择 `CreatorGarmentDye` 和 `CreatorGarmentParts` 并指定对应的表。部件表的 `bOverrideData` 保持关闭。
3. 保存 `DA_ModDataAsset`，检查导出的 `ModInfo.json` 和 `Config` 下的 JSON。SDK 导出的字段名可能以小写字母开头，例如 `materialSections`，游戏也能识别。

**手写 JSON** 时，把所需项合并进原有 `ModInfo.json` 的 `DataTableConfigs` 数组，保留装备等原有配置。

以下是 `ModInfo.json` 的相关片段。

```json
{
  "DataTableConfigs": [
    {
      "ConfigType": "CreatorGarmentDye",
      "JsonFile": "Config/CreatorGarmentDye.json",
      "StructName": "/Script/EastRimWorld.CreatorGarmentDyeRow",
      "bOverrideData": false
    },
    {
      "ConfigType": "CreatorGarmentParts",
      "JsonFile": "Config/CreatorGarmentParts.json",
      "StructName": "/Script/EastRimWorld.CreatorGarmentPartRow",
      "bOverrideData": false
    }
  ]
}
```

注意配置类型末尾是 **Parts**，行结构末尾是 **PartRow**。一个类型用一张表，所有衣服的部件都放在同一张部件表里。若还要在新游戏捏人时加载，检查 `ModInfo.json` 的 `NewGameLoad` 是否设为 `true`，并确保该衣服本身可以在该界面穿上。部件登记不会自动上架或解锁衣服。

### 衣件表 `Config/CreatorGarmentDye.json`

这张表把衣件 ID 指向角色实际穿着的骨骼网格。示例只需要开关，所以 `MaterialSlots` 可以留空。留空时部件开关仍能使用，依赖染色材质的袖长和下摆选项可能显示为灰色。已有染色配置请保留全部染色槽，直接沿用原行名。

```json
{
  "StructName": "/Script/EastRimWorld.CreatorGarmentDyeRow",
  "Rows": {
    "QingLan_Robe_F": {
      "SkeletalMesh": "/Game/Mods/QingLan/Meshes/SK_Robe_F.SK_Robe_F",
      "EquipSlotId": "Top",
      "MaterialSlots": []
    }
  }
}
```

把路径换成自己的骨骼网格对象路径。一个网格只登记一次。男女款用不同网格时各登记一行，例如 `QingLan_Robe_F` 和 `QingLan_Robe_M`，分别核对区段。若目标网格已有登记，直接用它的衣件 ID。

### 部件表 `Config/CreatorGarmentParts.json`

每个开关写一行。三行里的 `GarmentId` 都指向上面同一件衣服。

```json
{
  "StructName": "/Script/EastRimWorld.CreatorGarmentPartRow",
  "Rows": {
    "QingLan_Robe_F_LeftSleeve": {
      "GarmentId": "QingLan_Robe_F",
      "PartId": "Sleeve_L",
      "MaterialSections": [1],
      "bDefaultEnabled": true
    },
    "QingLan_Robe_F_RightSleeve": {
      "GarmentId": "QingLan_Robe_F",
      "PartId": "Sleeve_R",
      "MaterialSections": [2],
      "bDefaultEnabled": true
    },
    "QingLan_Robe_F_Belt": {
      "GarmentId": "QingLan_Robe_F",
      "PartId": "Belt",
      "DisplayNameKey": "CE_Part_JiangHu_ShangYi_1",
      "MaterialSections": [3],
      "bDefaultEnabled": false
    }
  }
}
```

## 3. 如何填字段

| 名称 | 填法 |
| --- | --- |
| `Rows` 下的行名 | 全表唯一，建议用 Mod 前缀、衣件名和部件名组合。不要与官方或其他 Mod 的行重名。 |
| `GarmentId` | 衣件表的行名。装备 ID、外观资产名和网格路径都不能代替它，除非名称恰好相同。 |
| `PartId` | 这件衣服内唯一的开关 ID，Lua 调用使用它。不同衣服可以复用 `Sleeve_L`。 |
| `DisplayNameKey` | 可选，引用游戏已有文字键。例如 `CE_Part_JiangHu_ShangYi_1` 显示「腰带」。留空时可用 `PartId` 区分部件，示例中是 `Sleeve_L`、`Sleeve_R`。不要直接填中文句子。 |
| `MaterialSections` | 至少一个非负整数。一个开关可以控制多段。同一件衣服的不同开关不能占用同一区段或同一实际材质槽。 |
| `bDefaultEnabled` | 未做过选择时的状态。省略或 `true` 为显示，`false` 为隐藏。玩家保存的选择和脚本明确设置的值优先。 |
| `bControlsShoePose` | 可选，默认 `false`，旧表无需补列。设为 `true` 时，该部件的开关同时控制鞋子的抬高和踮脚。仅限 `EquipSlotId` 为 `Feet` 的衣件，每件最多一行。 |

- 衣件 ID 和部件 ID 建议用英文字母、数字、下划线和短横线，最长 128 个字符。不要使用空值、`None` 或只靠大小写区分。每件衣服最多登记 32 个部件。
- 同一 Mod 内两张表可以任意排序。官方和先加载 Mod 已登记的行名、同衣件的部件 ID 和区段都受保护。同一网格已有部件时，请沿用最先登记部件的衣件 ID，换用其他 ID 添加的部件会被跳过。冲突时跳过后来的一整行，`bOverrideData` 也不能强行覆盖。
- 给现有衣件新增默认隐藏的部件会影响所有穿它且未单独设置该部件的角色。只想改某个角色时，保留默认显示并用 Lua 指定角色。
- 发布后保持 `GarmentId`、`EquipSlotId` 和 `PartId` 稳定。模型重导后如区段顺序变了，更新 `MaterialSections`，保留同一部位的 ID。
- 按默认值保留 `LODIndex = 0` 和空的 `Lengths`，手写 JSON 可省略两项。原长、中袖、短袖等长度档的制作方法见[衣摆与袖长裁剪指南](./GarmentLengthsModGuide_CN.md)。

## 4. 一个开关控制多个区段

### 4.1 两只袖子一起开关

如果只要一个「衣袖」开关，用下面这一行替换上面两行袖子配置，保留腰带行。不要把两种方案同时加入 `Rows`。

```json
{
  "QingLan_Robe_F_Sleeves": {
    "GarmentId": "QingLan_Robe_F",
    "PartId": "Sleeves",
    "DisplayNameKey": "CE_Part_M_Man_Clothese01_2",
    "MaterialSections": [1, 2],
    "bDefaultEnabled": true
  }
}
```

同理，左袖和左袖口若分别是区段 1 和 4，把左袖那行改为 `"MaterialSections": [1, 4]` 即可一起隐藏。想单独控制袖口，就给区段 4 另写一行，可使用文字键 `CE_Part_M_Man_Clothese01_5`。

### 4.2 高跟鞋和丝袜共用一个模型，脱鞋时恢复平脚

**只给高跟鞋做一个开关，丝袜始终保留。** 玩家在「当前穿搭」里切换这个部件即可，无需 Lua。关掉高跟鞋后，这件鞋袜仍占用鞋子槽。换下整件时，丝袜也会一起换下。

1. **分开材质槽。** 假设 LOD 0 的区段 0 是丝袜，1 是鞋面，2 是鞋底和鞋跟。丝袜要用独立的材质槽，脚部网格要完整，蒙皮要能跟随脚掌骨 `foot_l/foot_r` 和脚趾骨 `ball_l/ball_r`。先检查踮脚和平脚两种姿势。
2. **配置穿鞋姿势。** 防具表的 `ArmorType` 选 `Shoes`，外观资产用 `BP_CDA_Apparel_Feet`，指定鞋袜合在一起的骨骼网格。在 **Foot Transforms** 填抬高量 `RootOffset`（厘米）、脚掌下压角 `FootRotation`（度）和脚趾上翘角 `BallRotation`（度）。例如 `6`、`25`、`20`，实际值按模型的绑定姿势调整。高跟鞋在绑定姿势下鞋底已经贴地时，要手填抬高量。
3. **登记鞋袜。** 将下例合并到 `CreatorGarmentDye.json` 的 `Rows` 中，替换成自己的网格路径。已有登记时沿用原行名和染色配置。这里的 `EquipSlotId` 填 `Feet`。

```json
{
  "QingLan_Stockings": {
    "SkeletalMesh": "/Game/Mods/QingLan/Meshes/SK_Stockings.SK_Stockings",
    "EquipSlotId": "Feet",
    "MaterialSlots": []
  }
}
```

4. **登记高跟鞋开关。** 将下例合并到 `CreatorGarmentParts.json` 的 `Rows` 中。只填高跟鞋的区段，留出丝袜的区段 0。鞋子只有一个区段时，数组里只写这一个编号。

```json
{
  "QingLan_Stockings_Heels": {
    "GarmentId": "QingLan_Stockings",
    "PartId": "HighHeels",
    "MaterialSections": [1, 2],
    "bDefaultEnabled": true,
    "bControlsShoePose": true
  }
}
```

| 玩家选择 | 画面 | 姿势 |
| --- | --- | --- |
| 打开 `HighHeels` | 丝袜和高跟鞋都显示 | 使用鞋子外观资产的三项参数。`RootOffset` 为 0 时，按整个网格的绑定姿势自动计算抬高量。 |
| 关闭 `HighHeels` | 只显示丝袜 | 三项鞋姿偏移都归零，跳过鞋底自动抬高，双脚恢复正常姿势。 |

希望首次穿上时只显示丝袜，把 `bDefaultEnabled` 改为 `false`，保留 `"bControlsShoePose": true`。鞋花、蝴蝶结等独立装饰的开关可以另写一行，省略 `bControlsShoePose`。同一衣件重复指定姿势开关时，游戏保留先登记的有效行，跳过后续冲突的整行。非 `Feet` 衣件启用此字段也会被跳过。

## 5. 可选的 Lua 控制

以下例子使用第 2 节的左右袖分开方案。请在 Mod 的 Lua 回调中调用，`ch` 是可编辑的掌门或已登记的人类角色本体。先检查所穿衣件的 ID 和可用部件，再设置目标部件。

```lua
local L = UE.UModLuaLibrary
local id = "QingLan_Robe_F"

for _, g in pairs(L.GetCharacterGarments(ch)) do
    print(g.GarmentId, g.EquipSlotId)
end
for _, p in pairs(L.GetGarmentParts(ch, id)) do
    print(p.PartId, p.DisplayName, p.bDefaultEnabled)
end

local ok = L.SetCharacterGarmentPart(ch, id, "Sleeve_L", false)
if ok then
    local hasSetting, enabled, source = L.GetCharacterGarmentPart(ch, id, "Sleeve_L")
    print(hasSetting, enabled, source)
end
```

这段示例只隐藏左袖。要重新显示，在需要恢复时调用 `L.SetCharacterGarmentPart(ch, id, "Sleeve_L", true)`。若使用第 4.1 节的合并方案，传 `"Sleeves"`。

第 4.2 节的鞋袜也用同一个接口。调用 `L.SetCharacterGarmentPart(ch, "QingLan_Stockings", "HighHeels", false)` 隐藏鞋子并恢复平脚。把最后一个参数改为 `true` 即可穿上高跟鞋并踮脚。

部件列表能查到登记信息，实际穿上后游戏才会按模型校验区段。脚本返回成功后仍需检查穿着效果。

读接口的第一个返回值表示是否读到了明确设置。对有效角色和已登记部件，没有明确设置时看 `GetGarmentParts` 返回的 `bDefaultEnabled`。显式设置 `true` 会固定显示。**`ClearCharacterGarment(ch, id)` 会撤销这件衣服的全部 Mod 覆盖，包括染色、长度和其他部件。** 只想打开左袖时不要调用它。

## 6. 打包后怎么验收

1. 检查输出包的 `ModInfo.json`、两个 `Config/*.json` 和实际网格。手写 JSON 与 SDK 导出混用时，保存 `DA_ModDataAsset` 后复查配置列表，避免旧条目丢失。
2. 重新启动游戏，选一个没有改过这件衣服的角色。首次穿上应看到两只袖子，腰带隐藏。打开腰带、关掉左袖，衣身和右袖应保持显示。
3. 保存外观，退出编辑界面，拉远镜头、换下再穿回、保存游戏再读档。检查结果是否一致，并确认换到另一件上衣时没有残留隐藏。
4. 测试鞋袜时，来回开关高跟鞋，检查脱鞋后丝袜是否完整、脚跟是否落地，穿鞋后鞋底是否贴地。再换上普通鞋，确认没有残留的抬高或踮脚。

先查 `Saved/SaveGames/ModLogs/<ModId>.log` 和游戏日志，搜索 `CreatorGarmentParts`、衣件 ID 或行名。整组中只要有一段越界或与组外共用槽位，该组就不会执行。

| 遇到的情况 | 优先检查 |
| --- | --- |
| 日志出现 `Unknown ConfigType` | 游戏是否已支持 `CreatorGarmentParts`，配置类型有无拼错。 |
| 能穿但没有部件列表 | 从「当前穿搭」进入。只配显隐时可能没有「染」角标。对照实际网格、衣件表行名和 `GarmentId`，看导出包是否包含部件表。 |
| 只有一项没有出现 | 检查行名、`PartId`、区段冲突和日志中的拒收原因。同名已有部件请直接使用，重复登记不会覆盖它。 |
| 关左袖时衣身也消失，或远看袖子又出现 | 重新隔离 LOD 0 区段，检查各级 LOD 的实际材质槽映射，避免减面时合并左右袖或衣身。 |
| 鞋子隐藏了，角色仍踮脚 | 检查游戏版本和导出的部件行是否带有 `"bControlsShoePose": true`，并确认该行指向当前穿着的鞋袜网格。 |
| 打开鞋子后没有踮脚或鞋底悬空 | 检查鞋子外观资产的三项参数。自动计算只处理高度，脚掌和脚趾角度需要自己填写。 |
| 脱鞋后丝袜缺了一块或脚尖变形 | 检查丝袜有没有和鞋子共用材质槽、鞋内是否保留完整的丝袜网格，再检查平脚姿势下的蒙皮权重。 |
| 睡觉时看不到整件外衣 | 等角色重新穿上外衣再核对部件。部件开关不会强制显示整件外衣。 |
| 改默认值后旧角色没变 | 检查该角色的 Lua 覆盖和已保存的外观选择，先用没有设置过该部件的角色验证默认值。 |
