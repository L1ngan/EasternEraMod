#pragma once

// SDK 精简版：只保留 Mod 往游戏表里加行要用的类型（ModInfo.json 的 ConfigType = CreatorGarmentDye / CreatorGarmentParts / CreatorGarmentLengths / CreatorBodyTattoos / CreatorFacePatterns / CreatorFaceAnchors），
// 让 StructName "/Script/EastRimWorld.CreatorGarmentDyeRow" 等在 SDK 里能解析（打包校验、在编辑器里建表）。字段与游戏版逐一对应。

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "CreatorExtTables.generated.h"

class USkeletalMesh;
class UTexture2D;
class UMaterialInterface;

// 染色母材质家族：BuLiao = M_BuLiao（棉布），Build = M_Build（麻），Cloth = M_Cloth_Char（丝）
// 身体纹身。行名就是 PatternId。Mask 取红通道，NormalTexture 是可选切线空间法线。
// 体型 ID 取 GetCharacterBodyTypeId，空数组不限制体型，仍要求身体材质支持纹身。
USTRUCT(BlueprintType)
struct EASTRIMWORLD_API FCreatorBodyTattooRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly) TSoftObjectPtr<UTexture2D> Mask;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) TSoftObjectPtr<UTexture2D> NormalTexture;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) TArray<FName> BodyTypeIds;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FLinearColor DefaultColor = FLinearColor::Black;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta = (ClampMin = "0", ClampMax = "1")) float DefaultOpacity = 1.f;
	// UV0 的中心偏移、宽高占比、顺时针角度。默认覆盖整张 UV。
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FVector2D DefaultOffsetUV = FVector2D::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FVector2D DefaultScaleUV = FVector2D(1.0, 1.0);
	UPROPERTY(EditAnywhere, BlueprintReadOnly) float DefaultRotationDegrees = 0.f;
};

UENUM(BlueprintType)
enum class ECEDyeParent : uint8 { BuLiao, Build, Cloth, Translucent };

// 网格上一个可染色的材质槽：遮罩红、绿、蓝三个通道各一个可染区（不给遮罩、只填 R 区 = 整槽一个区）
USTRUCT(BlueprintType)
struct EASTRIMWORLD_API FCreatorGarmentMaterialSlot
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FName MaterialSlotName;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) bool bDyeable = false;
	// Translucent 直接给槽上带染色参数的半透明实例调色，DyeMaterial 留空，不参与拉扯和长度裁剪。
	UPROPERTY(EditAnywhere, BlueprintReadOnly) ECEDyeParent Parent = ECEDyeParent::BuLiao;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) TSoftObjectPtr<UTexture2D> Mask;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FName SlotIdR;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FName SlotIdG;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FName SlotIdB;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FName DisplayNameKeyR;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FName DisplayNameKeyG;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FName DisplayNameKeyB;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) float RefLumR = 0.5f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) float RefLumG = 0.5f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) float RefLumB = 0.5f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FLinearColor DefaultR = FLinearColor::White;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FLinearColor DefaultG = FLinearColor::White;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FLinearColor DefaultB = FLinearColor::White;
	// 门派制式色：玩家不能改这一区
	UPROPERTY(EditAnywhere, BlueprintReadOnly) bool bSectLockedR = false;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) bool bSectLockedG = false;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) bool bSectLockedB = false;
	// 需要裁剪时填本槽基于 M_CreatorDye_* 制作的材质实例；只染色可留空。
	UPROPERTY(EditAnywhere, BlueprintReadOnly) TSoftObjectPtr<UMaterialInterface> DyeMaterial;
};

// 服饰染色登记表的一行：行名 = 衣件 ID（存档里记它，发布后不要改）；一个网格只登记一行
USTRUCT(BlueprintType)
struct EASTRIMWORLD_API FCreatorGarmentDyeRow : public FTableRowBase
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly) TSoftObjectPtr<USkeletalMesh> SkeletalMesh;
	// 部位：Top / Bottom / Feet / Head
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FName EquipSlotId;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FText DisplayName;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) TArray<FCreatorGarmentMaterialSlot> MaterialSlots;
};

UENUM(BlueprintType)
enum class ECEGarmentLengthKind : uint8 { Auto, None, Hem, Sleeve, HemAndSleeve };

// 行名 = GarmentId（与 DT_CreatorGarmentDye 同名）。普通模式的高度和距离 <= 0 时按参考姿态自动算。
USTRUCT(BlueprintType)
struct EASTRIMWORLD_API FCreatorGarmentLengthRow : public FTableRowBase
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly) ECEGarmentLengthKind Kind = ECEGarmentLengthKind::Auto;
	// 下摆切口高度（参考姿态网格空间 Z，cm）：七分 / 五分。
	UPROPERTY(EditAnywhere, BlueprintReadOnly) float HemCalfZ = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) float HemKneeZ = 0.f;
	// 袖口切口（参考姿态网格空间，离身体竖轴的水平距离，cm）：中袖 / 短袖。
	// bSleeveBaked 时含义改为：切面沿该档法线（SleeveMidDir / SleeveShortDir）到原点的距离（可为负）。
	UPROPERTY(EditAnywhere, BlueprintReadOnly) float SleeveMidDist = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) float SleeveShortDist = 0.f;
	// < 0 用 RuntimeConfig 默认。
	UPROPERTY(EditAnywhere, BlueprintReadOnly) float EdgeDarken = -1.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) float EdgeWidth = -1.f;
	// 只切这些材质槽；空 = 该衣件 DT_CreatorGarmentDye 里登记的全部槽。
	UPROPERTY(EditAnywhere, BlueprintReadOnly) TArray<FName> MaterialSlots;
	// 袖长切口逐件定制（离线按该衣件顶点与手臂骨蒙皮权重计算）：
	// 切面垂直手臂骨段（中袖垂直小臂、短袖垂直上臂），只裁离手臂骨段不超过 Radius、且参考姿态高于 MinZ 的部分；核对过不误切衣身、不留碎块的档才给。
	// 坐标都是参考姿态网格空间，袖长轴（x）取正侧。false = 照旧按骨骼自动算（竖切 + 手腕高度限位）。
	UPROPERTY(EditAnywhere, BlueprintReadOnly) bool bSleeveBaked = false;
	// 手臂骨段：肩（upperarm）→ 肘（lowerarm）→ 腕（hand）。
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FVector SleeveArmS = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FVector SleeveArmE = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FVector SleeveArmW = FVector::ZeroVector;
	// 每档切面法线（单位向量；零向量 = 这档切不干净，不给）、袖子范围半径（cm，<= 0 = 不限）、最低高度（cm，-100000 = 不限）。
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FVector SleeveMidDir = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) float SleeveMidRadius = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) float SleeveMidMinZ = -100000.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FVector SleeveShortDir = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) float SleeveShortRadius = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) float SleeveShortMinZ = -100000.f;
};

// 服饰部件显隐（CreatorGarmentParts）：Lengths 只保留结构兼容，Mod 留空；LODIndex 固定 0。
USTRUCT(BlueprintType)
struct EASTRIMWORLD_API FCreatorPartLength
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FName LengthId;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FName DisplayNameKey;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FName MaterialSlotName;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) TSoftObjectPtr<UTexture2D> Mask;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FName MaskParameter;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FName ScalarParameter;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) float ScalarValue = 0.f;
	// 非负值表示切段模式；该段也须登记在本部件 MaterialSections 内，固定 LOD 0。
	UPROPERTY(EditAnywhere, BlueprintReadOnly) int32 MaterialSection = INDEX_NONE;
};

USTRUCT(BlueprintType)
struct EASTRIMWORLD_API FCreatorGarmentPartRow : public FTableRowBase
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FName GarmentId;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FName PartId;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FName DisplayNameKey;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) TArray<int32> MaterialSections;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) int32 LODIndex = 0;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) bool bDefaultEnabled = true;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) TArray<FCreatorPartLength> Lengths;
	// 只用于 Feet。鞋部件隐藏时同时取消根骨抬高、脚掌下压和脚趾上翘，丝袜等其他区段照常显示。
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta = (DataTableImportOptional)) bool bControlsShoePose = false;
	// 0 保留原来的区段显隐。1～32 为顶点色 R 字节编号，编号 0 的面始终保留。
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta = (DataTableImportOptional, ClampMin = "0", ClampMax = "32")) int32 VertexPartId = 0;
	// 该编号实际覆盖的材质槽，同一槽允许多个编号，顶点模式留空 MaterialSections。
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta = (DataTableImportOptional)) TArray<FName> VertexMaterialSlots;
};

// ---- 花钿 / 面靥（ConfigType = CreatorFacePatterns / CreatorFaceAnchors）----

// 面部锚点：额心 / 眉心 / 太阳穴 L R / 面靥 L R / 唇角 L R / 下巴（L / R 为角色自身左右）
UENUM(BlueprintType)
enum class ECEFaceAnchor : uint8 { Forehead, BrowCenter, TempleL, TempleR, DimpleL, DimpleR, LipCornerL, LipCornerR, Chin };

// 两个可同时存在的贴花槽：花钿（额 / 眉心类）与面靥（面靥、斜红等）
UENUM(BlueprintType)
enum class ECEFacePatternSlot : uint8 { Huadian, Mianye };

// 花钿质感：Paint = 朱砂 / 胭脂（哑光）；Jade = 玉；Gold = 金
UENUM(BlueprintType)
enum class ECEFacePatternMaterial : uint8 { Paint, Jade, Gold };

// 图案表的一行：行名 = 图案 ID（只含字母、数字、_、-，不超过 128 个字符；存档里记它，发布后不要改）。只能加新行，不能和官方或别的 Mod 的行同名
USTRUCT(BlueprintType)
struct EASTRIMWORLD_API FCreatorFacePatternRow : public FTableRowBase
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly) ECEFacePatternSlot Slot = ECEFacePatternSlot::Huadian;
	// 图案贴图（必填；透明底，白色图案，颜色由游戏染）。导入设置用默认压缩、sRGB 开、带 alpha。
	// 资产名不要用 T_FaceDecal_<官方图案 ID>：游戏会按这个名字套官方的质感和法线图
	UPROPERTY(EditAnywhere, BlueprintReadOnly) TSoftObjectPtr<UTexture2D> Pattern;
	// 游戏不读（官方行用它查字符表）；Mod 在自己的界面里用自己的文字显示图案名
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FName DisplayNameKey;
	// 默认锚点（SetCharacterDecal 的 AnchorId 不填时用）
	UPROPERTY(EditAnywhere, BlueprintReadOnly) ECEFaceAnchor Anchor = ECEFaceAnchor::BrowCenter;
	// 默认颜色（sRGB 字节色；SetCharacterDecal 的 bUseDefaultColor 为 true 时用）
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FColor DefaultColor = FColor(196, 32, 44);
	// 默认大小（SetCharacterDecal 的 SizeCm ≤ 0 时用）
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta = (ClampMin = "0.2", ClampMax = "20")) float DefaultSizeCm = 1.6f;
	// 默认角度：SetCharacterDecal 不会自动套用，从 GetDecalPatterns 读出 DefaultRotationDegrees 自己传
	UPROPERTY(EditAnywhere, BlueprintReadOnly) float RotationDegrees = 0.f;
	// 金箔量 0~1（不勾质感覆盖时 ≥0.5 按金质感渲染）
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta = (ClampMin = "0", ClampMax = "1")) float Gold = 0.f;
	// 默认浓度：同上，SetCharacterDecal 不会自动套用，读出 DefaultOpacity 自己传
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta = (ClampMin = "0", ClampMax = "1")) float DefaultOpacity = 1.f;
	// 粗糙度（只对朱砂类质感生效）
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta = (ClampMin = "0", ClampMax = "1")) float Roughness = 0.45f;
	// 成对图案：放在分左右的锚点上时另一侧自动镜像贴一份
	UPROPERTY(EditAnywhere, BlueprintReadOnly) bool bPairedLR = false;
	// 游戏不读（官方界面的缩略图）
	UPROPERTY(EditAnywhere, BlueprintReadOnly) TSoftObjectPtr<UTexture2D> Thumbnail;
	// GetDecalPatterns 里的列举顺序
	UPROPERTY(EditAnywhere, BlueprintReadOnly) int32 SortOrder = 0;
	// 法线图（可选；按法线贴图导入。不填按平的，前提是 Pattern 的资产名没撞官方图案名）
	UPROPERTY(EditAnywhere, BlueprintReadOnly) TSoftObjectPtr<UTexture2D> NormalTexture;
	// 质感覆盖（可选；不勾按金箔量判，前提同上。要确定质感就勾上）
	UPROPERTY(EditAnywhere, BlueprintReadOnly) bool bOverrideMaterial = false;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta = (EditCondition = "bOverrideMaterial")) ECEFacePatternMaterial MaterialOverride = ECEFacePatternMaterial::Paint;
};

USTRUCT(BlueprintType)
struct EASTRIMWORLD_API FCreatorFaceAnchorPoint
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly) ECEFaceAnchor Anchor = ECEFaceAnchor::BrowCenter;
	// 头网格参考姿态组件空间（cm），贴花中心放在这里，沿 -Normal 投射
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FVector Location = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FVector Normal = FVector(0, 1, 0);
};

// 锚点表的一行：给一颗头网格登记锚点位置。HeadMesh 必填，只能给官方和别的 Mod 都没登记过的头加行。
// 没登记的头由游戏估算：按眼球骨骼；没有眼球骨骼时按 head 骨的固定偏移（可能不准）
USTRUCT(BlueprintType)
struct EASTRIMWORLD_API FCreatorFaceAnchorRow : public FTableRowBase
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly) TSoftObjectPtr<USkeletalMesh> HeadMesh;
	// 贴花跟随的骨骼名（默认 head）；建议填头网格骨架里有的骨骼，没有时贴花挂在头部组件上、不跟骨骼
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FName AttachBone = TEXT("head");
	UPROPERTY(EditAnywhere, BlueprintReadOnly) TArray<FCreatorFaceAnchorPoint> Anchors;
};
