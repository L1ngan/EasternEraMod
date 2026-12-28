# 身体纹身 · Mod 作者指南

适用于已包含 `CreatorBodyTattoos` 的游戏和 SDK。更新后请关闭并重新启动编辑器。每个角色可设置一层 Mod 身体纹身，覆盖在原皮肤效果上。登记 JSON 只会提供图案，应用到角色需要由 Mod 的 Lua 调用写接口。

| 目标 | 用法 |
| --- | --- |
| 为角色应用自制身体图案 | 登记 `CreatorBodyTattoos`，再调用 `SetCharacterBodyTattoo` |
| 改皮肤原有纹身的颜色 | 继续用 `SetCharacterColorParam(ch, "TattooTint", color)` |
| 设置额头花钿或面靥 | 继续用面部贴花接口 `SetCharacterDecal`，槽名为 `Huadian` 或 `Mianye` |

## 1. 准备贴图和材质

1. 在 SDK 的 `/Game/Mods/MyInk/` 放自己的图案遮罩和可选法线贴图。遮罩用红通道，黑色保留皮肤，白色完全着色，灰度控制局部浓度。建议导入时关闭 sRGB，压缩选 Masks。法线用切线空间，压缩选 Normalmap。不需要凹凸时省略 `NormalTexture`。两张图都用普通 2D 纹理，关闭虚拟纹理流送。图案边缘留一圈黑边，寻址用 Clamp。
2. 游戏的标准成年男女身体（AG04）和 `/Game/CharacterEditor/Base/Materials/M_Skin` 已接入纹身层，沿用这些皮肤时只需提供图案。**自制皮肤**可直接调用 SDK 的 `/Game/CharacterEditor/Base/Materials/MaterialFunctions/MF_CreatorBodyTattoo`，把原底色和切线法线连到 `SkinColor` 和 `SkinNormal`，将 `BaseColor` 和 `Normal` 输出接回对应通道。保留原有衣物遮挡、透明遮罩、粗糙度和静态开关。只在身体皮肤槽接入。已使用新版 `MF_Tattoo` 的皮肤已包含这一层，避免重复接线。
3. 游戏只向身体组件的兼容材质槽写入 `Creator Tattoo` 参数。函数中的 `Mask`、`Normal` 是纹理，`Tint`、`Offset`、`Scale` 是向量，`Opacity`、`Angle`、`Use Normal` 是标量，名称都带 `Creator Tattoo ` 前缀。保留默认值，尤其是默认关闭的 `Creator Tattoo Opacity = 0`。仅有旧版 `Tattoo Tint` 的材质不支持新层。
4. 使用身体网格的 **UV0** 定位。默认图案居中，宽高各占整张 UV 的 1 倍。正 X 向右，正 Y 向下，正角度顺时针。先缩放，再绕图案中心旋转，中心位置为 `(0.5, 0.5) + OffsetUV`。超出图案矩形的部分保留皮肤。UV 岛有接缝、重叠或镜像时请按模型展开图绘制。要精确贴合整条手臂，可制作全身 UV 遮罩，偏移与旋转归零，宽高设为 1。

## 2. 登记图案

SDK 中可复制空表 `/Game/Configs/CharacterCreator/Ext/DT_CreatorBodyTattoos` 到 Mod 目录并改名，在副本填行。将该表加入 `DA_ModDataAsset.DataTables`，选择 `CreatorBodyTattoos`，关闭覆盖。也可以只手写下面两段 JSON。使用一种登记方式即可。

**ModInfo.json** 中将以下内容合入已有配置，保留其他元数据和表。需要在新游戏阶段加载配置时开启 `NewGameLoad`。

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

**Config/CreatorBodyTattoos.json** 的行名就是稳定图案 ID。以下示例需要换成实际资产路径和适用体型。没有法线图请删除示例中的法线字段。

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

表只接受新增行，不能用 `bOverrideData` 改已有图案。行名长度上限 128，只用字母、数字、下划线和短横线，避免 `None`，建议加 Mod 前缀。名称不区分大小写，同一 JSON 里每个 ID 只写一次。发布后保持 ID 稳定，存档按 ID 找图案。

| JSON 字段 | 默认值和限制 | 对应 Lua 状态字段 |
| --- | --- | --- |
| `Mask` | 必填，遮罩贴图对象路径 | 通过 `PatternId` 选用 |
| `NormalTexture` | 可选，法线贴图对象路径 | 随图案切换 |
| `BodyTypeIds` | 空数组允许所有兼容体型。填 `GetCharacterBodyTypeId(ch)` 返回的体型档案 ID，逐项精确匹配 | 在列举和应用时筛选 |
| `DefaultColor` | 默认黑色，线性 RGB 各为 0～1，A 忽略 | `Color` |
| `DefaultOpacity` | 默认 1，范围 0～1，0 保留记录但不可见 | `Opacity` |
| `DefaultOffsetUV` | 默认 (0, 0)，每轴 −1～1 | `OffsetUV` |
| `DefaultScaleUV` | 默认 (1, 1)，每轴 0.001～4 | `ScaleUV` |
| `DefaultRotationDegrees` | 默认 0 度，自动规整到 [−180, 180) | `RotationDegrees` |

## 3. 用 Lua 应用、读取和清除

在 Mod 的 Lua 回调中对已加载的角色调用 `ApplyCrane(ch)`。先从列表取得 `FModBodyTattooState` 就能沿用登记的默认值。示例演示全部可调参数，只改部分参数时删掉其余赋值行即可。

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

| `UE.UModLuaLibrary` 函数 | 结果 |
| --- | --- |
| `IsBodyTattooSupported(ch)` | 身体网格和材质准备好并支持新层时返回 true |
| `GetBodyTattooPatterns(ch)` | 返回当前体型可选图案的默认状态数组，按 ID 排序。列举时不加载全部贴图 |
| `GetCharacterBodyTattoo(ch)` | 返回当前已启用的 Mod 扩展外观记录。未设置时 `tostring(state.PatternId)` 为 `"None"` |
| `SetCharacterBodyTattoo(ch, state)` | 接收完整状态，成功返回 true。手建 `UE.FModBodyTattooState()` 使用结构体默认值，若要沿用表中参数请取列表项 |
| `ClearCharacterBodyTattoo(ch)` | 只撤掉身体纹身覆盖，保留原皮肤、面部和衣件设置。图案丢失或体型暂时不匹配也能清除 |

状态按角色保存在现有 Mod 扩展外观记录中。多个 Mod 共用这一份扩展外观，最后改动内容的 Mod 署名。署名 Mod 停用时整份扩展外观暂停生效。临时角色不支持写入，使用掌门外观的替身应修改掌门。换装或读档时游戏按已存参数重放。体型暂不匹配或表内缺少该图案时不绘制，记录仍保留。写接口返回成功表示记录已更新，画面会在外观刷新后生效。

## 4. 发布前检查

- 打包时选择 Cook，确认自制遮罩、法线和自定义身体材质已进入包。使用 SDK 的公共材质函数时保留原路径。
- 支持查询返回 false 时，先确认读取时机、身体组件和材质函数。列表为空时再核对配置类型、行结构和体型 ID。写入失败时在 Mod 日志搜索 `CreatorBodyTattoos`、`SetCharacterBodyTattoo` 和图案 ID。资源路径、纹理类型或数值有误时，原设置保持不变。
- 记录存在却看不见时，检查衣物遮挡、UV 岛位置、遮罩红通道、浓度及当前体型。分别测试带法线和不带法线的图案、换装、存读档、清除和原皮肤效果。
