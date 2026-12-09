# Mod SDK 导入、材质规范与外观数据资产配置

本指南与 EasternEra Mod SDK 仓库资产及文档体系直接对应：
- 骨架资产：`/Game/Art/Animations/Characters/Mannequins/Meshes/SK_Mannequin`
- 槽位外观类：`Content/CharacterEditor/Base/Blueprints/DataAssets/BP_CDA_Apparel_*`
- 参考规范：`Docs/zh-CN/模型导入与骨骼匹配说明.md`、`BlueprintAPI_ModAuthors/Examples/SectApparelModGuide_CN.md`

---

## 1. FBX 骨架契约（导入 SDK 前必检）

1. **单位与层级**：FBX 必须为 `1:1 cm`（`UnitScaleFactor = 1.0`）。容器为名为 `Armature` 的 `Null` 节点，其下唯一根骨为 `root`（`LimbNode`，`Lcl Translation = (0, 0, RootOffset_cm)`），`88` 根人体骨骼全部严格挂在 `root` 层级之下。
2. **缩放全为 1**：全部 `89` 根骨骼的 `Lcl Scaling` 均为 `(1, 1, 1)`。若 `root` 带 `0.01` 或 `100` 缩放，游戏运行时 `SetLeaderPoseComponent` 会把鞋子缩到几毫米或放大百倍。
3. **仅用 FBX 导骨骼网格**：不要用 `.glb` / `.glTF` 直接导入 UE 作为 SkeletalMesh（会把大量骨骼局部轴向扭转 `90°`）。

---

## 2. 导入到 Mod SDK 的两种方式

### 方式 A：命令行批量导入（推荐）

使用内置脚本 `scripts/ue_sdk_import.py` 与 `scripts/import_manifest.template.json`：

1. 复制 `scripts/import_manifest.template.json` 为本轮的 `manifest.json`，填写：
   - `fbx_path`：已通过 `check_export.py` 的 FBX 绝对路径
   - `dest_dir`：Mod 目录，如 `/Game/Mods/<ModId>/Meshes/<ShoeName>`
   - `cda_path`：外观资产路径，如 `/Game/Mods/<ModId>/CDA_<ShoeName>_W`
   - `RootOffset`、`FootRotation`、`BallRotation`：与 `params.json` 中的 `H_cm`、`F`、`B` 保持精确一致
   - `material_slots`（可选）：复用已有材质实例的 `{SlotName: "/Game/..."}` 映射
2. 运行 SDK 命令行编辑器（确保先关闭同一工程的交互式编辑器）：
   ```powershell
   $env:ERW_SHOE_IMPORT_MANIFEST = "C:\path\to\manifest.json"
   & "<UE5.6>\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "<SDK>\EasternEra.uproject" `
     -run=pythonscript -script="<SKILL_DIR>\scripts\ue_sdk_import.py" `
     -EnablePlugins=PythonScriptPlugin -unattended -nop4
   ```
3. 查看生成的 `report_path`（JSON），若其中 `anatomies_status` 提示 `manual_required`，请在编辑器内补全 `Anatomies` 下拉列表。

### 方式 B：UE 5.6 编辑器手动导入

1. 内容浏览器进入 `/Game/Mods/<ModId>/...` 右键导入 FBX。
2. 在 Interchange / FBX 导入面板中：
   - 勾选导入 **Skeletal Mesh**，取消静态网格与动画导入。
   - **Skeleton**：指定 `/Game/Art/Animations/Characters/Mannequins/Meshes/SK_Mannequin`。
   - **必须关闭 `Update Skeleton Reference Pose`**（严禁用鞋子 FBX 覆盖官方参考姿势）。
   - 关闭 `Use T0 As Ref Pose`，保持 **Import Meshes in Bone Hierarchy** 开启。
3. 导入后打开骨骼网格编辑器，打开 **显示骨骼轴向**（Show Bone Axes），抽检 `foot_l/r`、`ball_l/r`、`calf_twist_01_l/r` 是否与 `SK_Mannequin` 完全重合。

---

## 3. 贴图与材质检查清单

- **贴图属性**：
  - 漫反射 / 固有色贴图（`*_D`）：开启 **sRGB**。
  - 法线贴图（`*_N`）：Compression Settings 设为 **Normalmap**，关闭 sRGB。
  - ORM 复合贴图（`*_ORM`）：Compression Settings 设为 **Masks**（或 Default 关闭 sRGB）。
- **透明度（Alpha）**：不透明材质不要把漫反射 PNG 的 Alpha 通道误连到 `Opacity` / `Opacity Mask`，否则鞋子在角色预览或场景里会半透明镂空。
- **单面开放式鞋壳提示**：外部渲染或拆包来源的部分敞口高跟鞋（如凉鞋后内衬、敞口高跟鞋内腔）只有单层外表面网格，背面在默认单面材质下会显示为空洞。**解决方案**：在对应材质实例中勾选 **Two Sided（双面）**，或在 DCC 里补加内衬厚度后再导入。
- **如需玩家染色（「染色·裁剪」）**：
  - SDK 内置了可染母材质：`Content/Art/Meshes/Actor/F_Materials/M_BuLiao`（棉布）与 `Content/Art/Meshes/Actor/F_Materials/M_Build`（麻）。
  - 可染色槽位必须使用以官方母材质为父级的**材质实例**（不要修改静态开关、保持不透明混合模式），并在 `Config/CreatorGarmentDye.json` 中登记 `SkeletalMesh` 与 `MaterialSlotName`（详见 `BlueprintAPI_ModAuthors/Examples/SectApparelModGuide_CN.md` 第 6.5 节）。

---

## 4. 创建与配置外观数据资产（`BP_CDA_Apparel_Feet`）

右键内容浏览器 → **杂项（Miscellaneous）→ 数据资产（Data Asset）** → 类选 **`BP_CDA_Apparel_Feet`**（绝不要直接用基类 `BP_CDA_Apparel`）。

必填属性核对：
- **`SkeletalMesh`**：上一步导入并绑好 `SK_Mannequin` 的鞋骨骼网格。
- **`Foot Transforms`**：
  - `RootOffset`：`H_cm`（手动填入，不可留 `0`）
  - `FootRotation`：`F`（度）
  - `BallRotation`：`B`（度）
- **`Anatomies`**：女款鞋子一般勾选 `ERWFemaleAdult` 以及 `NPCFemale01` ~ `NPCFemale06`（按 Mod 需求增减）。
- **`DisplayName`** 与 **`Thumbnail`**：界面显示名及缩略图（UI 贴图组、关闭 Mip）。

### 附：SDK 全服饰槽位外观类对照（参考）
- 上衣：`BP_CDA_Apparel_UpperBody`
- 下装：`BP_CDA_Apparel_LowerBody`
- 鞋履：`BP_CDA_Apparel_Feet`
- 帽子：`BP_CDA_Apparel_Hat`
- 手套：`BP_CDA_Apparel_Hands`
- 眼镜：`BP_CDA_Apparel_Glasses`
- 袜子：`BP_CDA_Apparel_Socks`
- 披风/背饰：`BP_CDA_Apparel_Back`
- 配饰：`BP_CDA_Apparel_Accessory`
- 内衣（上/下）：`BP_CDA_Apparel_UpperUnderWear` / `BP_CDA_Apparel_Underwear`

---

## 5. Mod 配置表与进游戏验收

1. 在 `Config/EquipmentConfig.json` 中新增防具行，`TemplateID` 选同为 `Shoes` 槽位的官方时装（例如 `DaMo_Shoes_03`），写入 `ApparelFemaleDataAsset` 指向 `/Game/Mods/<ModId>/CDA_<ShoeName>_W.CDA_<ShoeName>_W`。
2. 若需加入宗门时装清单，在 `Main.lua` 的 `OnModLoaded()` 中将服饰 ID 加入 `Config.ForceApparels` 的 `Shoes` 槽，并配置解锁项（详见 `SectApparelModGuide_CN.md`）。
3. 打包后可用 `-ModConsole` 启动游戏并执行控制台命令 `Mod.CheckApparel <ModId>` 检查槽位与数据资产一致性，再进入捏人 / 宗门时装界面与大世界实景走动，确认站立贴地、后跟垂直及跑步时脚背无穿模。
