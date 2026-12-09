# 高跟鞋 Mod 常见翻车点与避坑清单

以下 11 条均来自真实导出、质检与游戏内 PIE 实测教训，编写与修改脚本或手动导出时务必逐条回避：

1. **直接导入 `.glb` 到 UE 做骨骼网格 -> 88 根骨转 90 度扭曲**
   - `.glb` / `.glTF` 进 UE 无法与 `SK_Mannequin` 的 X-forward/UE 轴向契合，表现为穿进游戏后鞋面整体拧麻花。
   - **做法**：在 Blender `1:1 cm` 场景中重组 89 骨并按 `axis_forward='-Z', axis_up='Y', primary_bone_axis='Y', secondary_bone_axis='X'` 导出 FBX。

2. **Blender 默认米制（`scale_length = 1.0`）导出 -> 进游戏缩成 2.5 毫米**
   - 若直接用 `root` 作为顶层 `Armature` 对象导出、或在米制下缩放 `100` 倍，UE 会给 `root` 留下 `0.01` 局部缩放；在 `SetLeaderPoseComponent` 同步骨架变换时鞋模被压小 100 倍（或反过来放大 100 倍）。
   - **做法**：场景固定 `scale_length = 0.01`，容器对象名为 `Armature`（导出 `armature_nodetype='NULL'`，UE 自动剥壳），`root` 为第一个 `LimbNode` 骨骼，FBX `UnitScaleFactor = 1.0` 且 89 骨全为 `(1, 1, 1)`。

3. **用 `DATA_TRANSFER(POLYINTERP_NEAREST)` 从素体拷贝权重 -> 脚踝撕裂 + 鞋跟弯折**
   - 素体 `ball_l` / `calf_twist` 权重邻域搜索会溅射到刚性鞋跟与后帮，导致踮脚时跟骨前折；同时跨断层邻近插值会在走路弯曲时把边缘扯烂（实测可达 `3x ~ 10x`）。
   - **做法**：统一使用 `shoe_fit.py` 的解析线性斜坡分区权重 `assign_analytic_weights`。

4. **`FootRotation` 极端取值（`>= 60°` 或高跟 `<= 35°`）**
   - `FootRotation >= 60°` 会把女体后跟顶出鞋后帮；高跟鞋用 `<= 35°` 则脚长被拉太扁太长，只能强行放大整双鞋造成“穿小丑鞋”观感。
   - **做法**：保持在 `38° ~ 49°` 甜点区间，配合 `B = F - 6°`。

5. **小腿过渡使用 `smoothstep` 或过渡带过窄 -> 行走测试拉伸超 `1.35x`**
   - `smoothstep` 在中段的斜率高达 `1.5 / 带宽`，小腿前后半径差异较大时，脚踝弯曲 `±25°` 会轻易拉破鞋面或靴筒。
   - **做法**：启用 `calf_linear: true`（线性斜坡斜率仅为 `1 / 带宽`），把 `calf_z1 - calf_z0` 放宽到 `11.5 ~ 16.5 cm` 并配合 `calf_y_tilt`。

6. **形变后未清理自定义法线，或做空间镜像时双翻面片绕序**
   - 从游戏引擎拆包出来的模型常带烘焙好的自定义法线（Custom Split Normals），经过缩放/推挤变形后会发黑错面；另若在做右手/左手坐标系变换时额外手写翻转多边形绕序，会使全鞋法线朝内。
   - **做法**：形变后调用 `rebuild_normals_and_uvs` 清除旧自定义法线并强制平滑着色，依靠 `check_export.py` 的 `mean_outer_nx > 0.30` 检查外侧法线朝向。

7. **`export` 与 `final` 流程未同步清理材质节点**
   - 只在渲染分支做贴图连线而在导出分支漏掉，会导致导出后的 FBX 找不到固有色贴图、残留点乘顶点色遮黑，或误把 RGBA PNG 的 Alpha 连成整双鞋半透明消失。
   - **做法**：`shoe_fit.py` 在构造骨架前统一执行 `clean_shoe_material`（仅在需要真实半透明时显式开启 `preserve_alpha: true`）。

8. **UE 导入勾选了 `Update Skeleton Reference Pose`**
   - 会用鞋模自带的骨架姿态篡改共享的 `SK_Mannequin` 资产，引发全项目/全 Mod 角色动作错乱。
   - **做法**：无论是 `ue_sdk_import.py` 还是编辑器面板，**始终关闭 `update_skeleton_reference_pose`**。

9. **把 `BP_CDA_Apparel_Feet.RootOffset` 留为 `0`**
   - 因为导出时高跟鞋鞋底已经在 `Z = 0` 上，UE 的自动高度回算函数看到鞋底 `minZ = 0` 会返回 `0`，角色穿上后脚掌与鞋跟直接扎进地底。
   - **做法**：把 `params.json` 里的 `H_cm` 原封不动填进 `RootOffset`。

10. **敞口单面鞋模在游戏内看内壁呈空洞**
    - 许多外部高跟鞋/凉鞋为了省面数只有外层壳体而没有内衬厚度，在开启背面剔除的材质下从斜上方看会穿透看到地面。
    - **做法**：在 UE 材质实例里开启 **Two Sided（双面）**，或在建模软件做内壁加厚。

11. **直接用基类 `BP_CDA_Apparel` 创建外观数据资产**
    - 游戏按外观资产的类名分槽位脱穿衣物，基类资产无法顶替鞋槽，换鞋时会脱不下来或两双叠加。
    - **做法**：必须基于 `BP_CDA_Apparel_Feet` 新建资产，并用 `-ModConsole` 下的 `Mod.CheckApparel <ModId>` 验证。
