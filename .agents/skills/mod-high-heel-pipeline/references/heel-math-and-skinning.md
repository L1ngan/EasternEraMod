# 高跟姿态数学、女体骨骼基准与解析权重调参手册

## 1. 运行时脚部变换精确数学

SDK 中 `UEastRimWorldAnimInstance`（`Source/EasternEra/Animation/EastRimWorldAnimInstance.h`）暴露了鞋子驱动接口 `SetShoeFootTransforms(InRootOffset, InFootRotation, InBallRotation)`，对应鞋外观资产（`BP_CDA_Apparel_Feet`）的 `Foot Transforms` 三个字段：

- **`RootOffset`（`H_cm`，单位：厘米）**：整副骨架沿组件 `+Z` 上移 `RootOffset * Root.Scale3D.Z`。
  - **高跟鞋必须手动填写此值**：当 `RootOffset = 0` 时，引擎按绑定姿势最低点自动估算抬高量（`max(0, -minZ)`）。对于已经按踮脚姿态导出、鞋底原本就落在 `Z = 0` 的高跟鞋，自动计算会得到 `0`，导致角色下沉穿地。
- **`FootRotation`（`F`，单位：度）**：以 `foot_l` / `foot_r` 为支点，绕脚的横轴做脚掌下压旋转（正值抬脚跟、脚尖朝下）：
  - 在 Blender 场景空间定义：
    - `d = normalize(水平投影(ball.head - foot.head))`（水平向前向量）
    - `axis = normalize((0, 0, 1) × d)`
    - `foot` 绕 `axis` 旋转 `+F` 度；`ball` 随后绕同一横轴旋转 `-B` 度使脚趾回折踩平。
- **`BallRotation`（`B`，单位：度）**：在 `foot` 旋转之后，以 `ball_l` / `ball_r` 为支点使脚趾往上折回，通常满足 `B ≈ F - 6°`。

---

## 2. 参考女体骨架关键基准（`woman_body2` / `SK_Mannequin`）

- 身高约 `160 cm`，共 `89` 根骨骼（`root` + `88` 根人体骨骼）。
- 静止参考姿势下，女体脚踝 pivot 本身较高：
  - `foot_l` 位于 `Z = 9.83 cm`，`Y_bl = +2.76 cm`
  - `ball_l` 位于 `Z = 1.00 cm`，`Y_bl = -9.03 cm`（前掌距脚踝天然下倾约 `36.8°`，跟骨力臂约 `10.6 cm`）
- **实测角度经验甜点**：
  - 高跟鞋稳定区间：`F = 38° ~ 49°`，`B = 32° ~ 44°`
  - `F >= 60°` 会使脚踝大角度反折并将跟骨直接顶出鞋后帮。
  - 细高跟强行用 `F <= 35°` 会导致脚背弧度不够、前掌过长，迫使整体缩放到 `1.2x` 以上变成失真大鞋。
- **小腿皮肤真实权重骨骼**：参考女体在小腿下端主要使用 `calf_twist_01_l/r`（向下延伸至 `Z ≈ 1.4 cm`）与 `calf_twist_02_l/r`（`Z >= 18.7 cm`），**几乎不使用 `calf_l/r` 本身**。

---

## 3. 解析线性斜坡分区蒙皮设计

禁止用 `DATA_TRANSFER(POLYINTERP_NEAREST)` 从素体向鞋模传权：会造成鞋跟被 `ball` 权重污染（行走踮脚时硬跟弯折），并在高曲率/小腿处引入高达 `3x~10x` 的边拉伸撕裂。

`shoe_fit.py` 使用解析分区权重，把整双鞋按物理功能拆成 4 类区域：

1. **脚跟 / 后帮 / 鞋身主体**：`100% foot_l/r` 刚性跟随，确保细跟/厚跟零形变（`ball +30°` 位移 `<= 0.05 cm`）。
2. **前掌脚趾区（`y < heel_y_cutoff` 且 `z < ball_z_hi`）**：平滑从 `foot` 过渡到 `ball`：
   - 厚底/防水台高跟鞋的鞋头往往高达 `Z = 6~8 cm`，需将 `ball_z_lo / ball_z_hi` 设为 `8.0 / 11.5 cm`（或低帮鞋 `9.5 / 13.5 cm`），否则鞋头硬壳无法随脚趾上折而顶破鞋面。
   - 低帮浅口鞋若 `U` 形鞋口在屈伸时起折角，设 `ball_linear: true` 并拉宽过渡带（约 `7.4 cm`）。
3. **小腿过渡区（靴筒 / 踝带）**：
   - 使用 **线性斜坡（`calf_linear: true`）** 替代 `smoothstep`（`smoothstep` 中段 `1.5x` 斜率易在 `±25°` 脚踝弯曲时让边缘拉伸超 `1.35x`）。
   - 推荐过渡带宽 `11.5 ~ 16.5 cm`，并配合 `calf_y_tilt`（`z_eff = z - calf_y_tilt * max(0, y - calf_y_pivot)`），让小腿后侧权重自然过渡。
   - 仅鞋口完全高于踝关节的靴/踝带启用 `use_calf: true`；鞋口全在脚踝下方时设 `use_calf: false`（`0%` 小腿权重），可把脚踝极限拉伸压到 `1.00x~1.05x`。
   - 对仅下部脚背属于鞋底、上部独立带环属于踝带的凉鞋，配置 `excl_calf_comp_zmax`，避免鞋体被小腿牵拉。
4. **焊点五金小配件保护（`hw_max_verts`）**：
   - `get_welded_components(weld_cm=0.05)` 自动识别搭扣、铆钉、毛球等顶点数 `<= hw_max_verts` 的独立连通件。
   - 在对位、防穿模外推和蒙皮时，对五金件统一按质心整体刚性平移与单一权重赋值，不拆散原造型。

---

## 4. `params.json` 调参速查表

- **脚底穿地（`body_foot_minZ < 0.15 cm`）**：增大 `H_cm`；若前掌翘太高或太低，微调 `F` 与 `B`。
- **脚趾顶出鞋头（`toe_over < 0` 或 `q34` 露脚趾）**：微调 `dy`（负值前移、正值后移）、略增 `sy` 或略调 `pitch`（正值抬头）。
- **后脚跟顶出后帮或后跟偏后**：调 `F`（减小可收前倾）、微调 `dy`（正值让鞋整体更靠后承托跟骨），用 `col_dy` 单独收正上部靴筒而不破坏鞋跟位置。
- **靴筒/踝带套在小腿偏前或偏宽**：保持 `col_exclude_comp_zmax` 锁住下鞋身，调节 `col_z0 / col_z1`、`col_dy` 和 `col_rad_scale`（`< 1.0` 收紧贴腿）。
- **低模表面个别皮肤三角顶穿（`face_poke > 0`）**：适当增大 `clr_lower / clr_upper`（`0.20~0.36 cm`）或调整 `z_floor_protect`（鞋头穿模常见原因是 `z_floor_protect` 设太高跳过了低区保护，压到 `0.6~1.0 cm`）。
- **行走测试 `max_stretch > 1.35x`**：拉大 `calf_z1 - calf_z0` 区间，开启 `calf_linear: true`，减小 `calf2_max`，或在低帮鞋上直接改用 `use_calf: false`。
- **行走测试 `heel_disp > 0.05 cm`**：确认 `heel_y_cutoff` 没有覆盖到鞋跟区（一般保持 `0.5~1.5 cm`）。
