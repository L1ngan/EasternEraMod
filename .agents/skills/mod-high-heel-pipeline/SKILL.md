---
name: mod-high-heel-pipeline
description: End-to-end pipeline for fitting external high-heel and footwear meshes (.glb/.fbx/.obj) onto the EasternEra Mod SDK female skeleton (SK_Mannequin), computing analytic linear-ramp skin weights, exporting 1:1 cm 89-bone FBX files, running automated geometry/rig/walk-flex QA gates and 6-view Cycles renders, and importing into Unreal Engine 5.6 Mod SDK as BP_CDA_Apparel_Feet assets. Use whenever creating, adapting, re-rigging, fixing clipping/scaling/twisting issues, or importing high heels, boots, sandals, or footwear Mod assets inside the EasternEra Mod SDK.
---

# 高跟鞋 Mod 适配与导出全流程（Mod SDK）

把外部鞋模（`.glb` / `.gltf` / `.fbx` / `.obj`）适配到官方女体骨架 `SK_Mannequin` 上，完成对位、防穿模、解析分区蒙皮、1:1 厘米 89 骨 FBX 导出、硬门槛质检、6 视图（含步态屈伸）渲染验收，并导入 UE 5.6 Mod SDK 生成 `BP_CDA_Apparel_Feet` 外观资产。

> 运行时引擎会先通过 `UEastRimWorldAnimInstance` 按 `RootOffset`、`FootRotation`、`BallRotation` 摆正角色脚踝与脚趾，再用 `SetLeaderPoseComponent` 驱动鞋模。因此**鞋模的绑定姿势必须与同一组 `(H_cm, F, B)` 参数下摆好姿的女体完全对齐**，且骨骼缩放必须严格等于 `(1, 1, 1)`。

---

## 一、目录结构与交付物

本技能目录记为 `<SKILL_DIR>`（`.agents/skills/mod-high-heel-pipeline`）：

- `assets/woman_body2.fbx`：内置参考女体素体（89 骨、1:1 cm、左/右对称）。
- `scripts/shoe_fit.py`：无头 Blender 一体化脚本（对位 / 防穿模 / 材质清理 / 解析蒙皮 / FBX 导出 / 草图与精渲）。
- `scripts/check_export.py`：FBX 硬门槛自动质检脚本（任意指标不合格即非零退出）。
- `scripts/compose_sheets.py`：3×2 六宫格与多鞋总览图合成脚本。
- `scripts/ue_sdk_import.py`：UE 5.6 Mod SDK 自动化导入与 `BP_CDA_Apparel_Feet` 配置脚本。
- `scripts/params.template.json` / `scripts/import_manifest.template.json`：4 类鞋型模板与导入清单模板。

最终交付物：
1. 导出目录：`SK_<Name>_Shoes_W.fbx` + `textures/*.png`
2. 质检报告：`check_export.py` 退出码 `0`（`CHECK_RESULT <name>: PASS`）
3. 视觉验收图：`sheet_<name>.png`（6 视图含 `walk` 步态）与 `overview.png`
4. SDK 资产：`USkeletalMesh`（骨架指向 `SK_Mannequin`）+ `BP_CDA_Apparel_Feet` 数据资产（填写 `RootOffset`、`FootRotation`、`BallRotation`）

---

## 二、前置环境检查

执行脚本前先确认以下环境（不要在脚本或配置中写死本机私有路径）：

1. **Blender 4.x / 5.x**（推荐 Blender 5.2 LTS）：
   - 优先检查环境变量 `BLENDER_EXE` 或系统 `PATH` 中的 `blender`；若未找到，请向用户询问本机 `blender.exe` 路径后再执行。
   - PowerShell 解析示例：
     ```powershell
     $BLENDER = if ($env:BLENDER_EXE) { $env:BLENDER_EXE } elseif (Get-Command blender -ErrorAction SilentlyContinue) { (Get-Command blender).Source } else { throw "请先设置 `$env:BLENDER_EXE 或将 blender 加入 PATH" }
     ```
2. **Python 3 + Pillow**（仅 `compose_sheets.py` 需要）：`pip install pillow`。
3. **参考素体**：默认使用内置 `assets/woman_body2.fbx`；若制作其他体型，可通过 `--body <fbx>` 覆盖。
4. **UE 5.6 Mod SDK 工程**：包含 `EasternEra.uproject`、`SK_Mannequin` 与 `BP_CDA_Apparel_Feet`。

---

## 三、标准六步流程

### 第 1 步：选定鞋型模板与工作目录

在临时工作目录（如 `Work/<ModName>/`）创建 `params.json`，从 `scripts/params.template.json` 复制最接近的四类原型之一并改名为自己的鞋名键（如 `my_heel`）：

- `example_high_boot`：长筒靴 / 过踝高跟靴（`use_calf: true`，含小腿上段 `calf_twist_02` 过渡）。
- `example_ankle_strap_sandal`：踝带高跟凉鞋（脚背主鞋体保留 `foot/ball`，通过 `col_exclude_comp_zmax` 与 `excl_calf_comp_zmax` 仅让踝带以上随小腿过渡，锁定脚踝扣件刚性）。
- `example_strappy_wedge`：无独立细跟/坡跟绑带高跟鞋（脚后部到小腿平滑绑带）。
- `example_low_pump`：浅口低帮高跟鞋（鞋口完全在脚踝下方，`use_calf: false` + `ball_linear: true`，`0%` 小腿权重避免 `U` 形鞋口在屈伸时折角）。

**角度甜点区间**：`FootRotation (F)` 建议 `38°~49°`，`BallRotation (B)` 建议 `32°~44°`（通常 `F - B ≈ 6°`）。绝对避免 `F >= 60°`（会把脚跟甩到小腿后方）或高跟鞋配 `F <= 35°`（会导致整鞋被迫放大成“小丑鞋”）。

---

### 第 2 步：快速探测与 X 光草图迭代对位

1. **只打分不渲染**（秒级检查脚底贴合、`toe_over`、`heel_gap`、`pen` 穿模数）：
   ```powershell
   & $BLENDER --background --factory-startup --python "<SKILL_DIR>/scripts/shoe_fit.py" -- `
     --input "<源鞋模型路径>" --params "params.json" --name "<鞋名>" `
     --out "work/<鞋名>" --mode probe
   ```
2. **Workbench X 光草图**（4 视角快速看贴合与鞋口）：
   ```powershell
   & $BLENDER --background --factory-startup --python "<SKILL_DIR>/scripts/shoe_fit.py" -- `
     --input "<源鞋模型路径>" --params "params.json" --name "<鞋名>" `
     --out "draft/<鞋名>" --mode draft
   ```
3. 对照控制台 `METRIC` 行与 `<鞋名>_draft_*.png` 调参（具体参数含义与调法见 `references/heel-math-and-skinning.md`）：
   - `body_foot_minZ` 应 `>= 0.15 cm`（不可低于地面，否则脚趾穿地）。
   - `shoe_minZ` 左右脚均应在 `[-0.05, 0.10] cm` 区间。
   - 保持 `s` 紧凑（一般 `1.05 ~ 1.15`）、用 `sy` 与 `pitch` 微调前掌长度和俯仰角，用 `col_*` 让靴筒/踝带平滑对正小腿轴线而不挤压主鞋身。

---

### 第 3 步：导出 1:1 厘米 89 骨 UE FBX

确认草图对位无误后执行导出（`export` 模式会同时执行 `BVHTree` 净空外推、骨骼中线射线防面片顶穿、清除陈旧自定义法线、材质/贴图清理、解析线性斜坡权重赋权，以及 1:1 cm FBX 导出）：

```powershell
& $BLENDER --background --factory-startup --python "<SKILL_DIR>/scripts/shoe_fit.py" -- `
  --input "<源鞋模型路径>" --params "params.json" --name "<鞋名>" `
  --out "fbx/SK_<鞋名>_Shoes_W" --mode export
```

输出文件：`fbx/SK_<鞋名>_Shoes_W.fbx` 以及同级 `fbx/textures/*.png`。

---

### 第 4 步：硬门槛自动质检（必须 100% 通过）

在提交给渲染或导入 UE 之前，必须跑通 `check_export.py` 并确认退出码为 `0`：

```powershell
& $BLENDER --background --factory-startup --python "<SKILL_DIR>/scripts/check_export.py" -- `
  --fbx "fbx/SK_<鞋名>_Shoes_W.fbx" --params "params.json" --name "<鞋名>"
```

10 项强制红线（任意一项不达标即 `FAIL` 并返回退出码 `1`）：
- FBX 原生 `UnitScaleFactor == 1.0`；容器为 `Armature(Null)`，子骨为 `root(LimbNode, Lcl Translation = (0, 0, H_cm))`。
- 89 根骨骼数量、父子层级精确匹配，`Lcl Scaling` 逐骨为 `(1, 1, 1)`，位置误差 `<= 0.02 cm`，旋转误差 `<= 0.05°`。
- 摆姿女体脚底 `minZ >= 0.15 cm`，左右鞋底 `minZ` 均在 `[-0.05, 0.10] cm`。
- `BVHTree` 顶点穿模数 `pen == 0`（`Z >= 2.5 cm`），骨骼中线射线面片顶穿 `face_poke == 0`。
- 外侧壁法线朝外 `mean_outer_nx > 0.30`（防止双翻负法线），UV 仅 `UVMap`、无多余顶点色。
- 全部材质 `Base Color`（及 `Normal`，除非显式设 `check.require_normal: false`）均正确连到落盘存在的贴图文件。
- 权重无未赋权顶点、归一化误差 `<= 0.02`、零跨侧污染（左脚不沾右骨）。
- 动态屈伸 1：`ball_l +30°` 时鞋跟区位移 `<= 0.05 cm`（硬鞋跟不弯折）。
- 动态屈伸 2：`foot_l ±25°` 时全鞋最大边拉伸 `<= 1.35x`（无小腿权重低帮鞋 `<= 1.05x`）。

---

### 第 5 步：6 视图精渲与步态视觉验收

1. 生成 Cycles 6 视图（`q34`、`side`、`back`、`heel`、`legs`、`walk`）：
   ```powershell
   & $BLENDER --background --factory-startup --python "<SKILL_DIR>/scripts/shoe_fit.py" -- `
     --input "<源鞋模型路径>" --params "params.json" --name "<鞋名>" `
     --out "renders/<鞋名>" --mode final
   ```
2. 合成 3×2 质检长图与总览图：
   ```powershell
   python "<SKILL_DIR>/scripts/compose_sheets.py" `
     --renders-dir "renders" --params "params.json" --out-dir "sheets"
   ```
3. **人工 / AI 目视检查 `sheets/sheet_<鞋名>.png`**：
   - **前侧/侧面/背面**：鞋底踩地无缝悬浮、脚背与脚趾无穿出、鞋口与小腿环形贴合。
   - **后跟特写**：后脚跟不顶出后帮、鞋跟垂直到地无后倾错位。
   - **腰下全景**：左右对称、比例协调、材质纹理与自发光/无误透明正常。
   - **行走屈伸（walk）**：脚踝上抬 `-15°` + 脚趾上折 `+20°` 时，脚背不刺出、低帮鞋口无折角、搭扣等五金件不畸变。

---

### 第 6 步：导入 Mod SDK 与配置外观资产

两种导入方式二选一（详见 `references/sdk-ue-import-and-cda.md`）：

- **方式 A（自动化命令行）**：根据 `scripts/import_manifest.template.json` 填写清单（`fbx_path`、`dest_dir`、`cda_path`、`RootOffset`、`FootRotation`、`BallRotation`），运行 SDK 编辑器无界面 Python：
  ```powershell
  & "<UE5.6>/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "<SDK>/EasternEra.uproject" `
    -run=pythonscript -script="<SKILL_DIR>/scripts/ue_sdk_import.py" `
    -EnablePlugins=PythonScriptPlugin -unattended -nop4
  ```
  （执行前设置 `$env:ERW_SHOE_IMPORT_MANIFEST = "<manifest.json>"`）
- **方式 B（编辑器手动）**：拖入 FBX → Skeleton 选 `/Game/Art/Animations/Characters/Mannequins/Meshes/SK_Mannequin` → **关闭 `Update Skeleton Reference Pose`** → 建 `BP_CDA_Apparel_Feet` 资产 → 填 `SkeletalMesh`、`RootOffset`、`FootRotation`、`BallRotation` 及 `Anatomies`（`ERWFemaleAdult`、`NPCFemale01`~`NPCFemale06`）。

导入后在 Mod 编辑器或游戏内试穿验收，单面开放式鞋壳如内壁显空，需把对应材质实例设为双面渲染（Two-Sided）。

---

## 四、延伸参考文档

- 高跟摆姿精确数学、女体骨骼基准与解析线性权重调参手册：`references/heel-math-and-skinning.md`
- Mod SDK 导入、材质（含双面/染色）与 `BP_CDA_Apparel_Feet` 配置清单：`references/sdk-ue-import-and-cda.md`
- 高频翻车点与硬规则避坑表：`references/pitfalls.md`
