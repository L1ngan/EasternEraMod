#include "ModConfigExporter.h"
#include "BaseDataStruct.h"
#include "Engine/DataTable.h"
#include "HAL/FileManager.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

#if WITH_EDITOR && WITH_DEV_AUTOMATION_TESTS

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FGarmentPartsExportTest, "EasternEra.ModSDK.GarmentParts.Export", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)

bool FGarmentPartsExportTest::RunTest(const FString& Parameters)
{
	// 用游戏实际查找的行结构名建临时表，避免插件反向依赖游戏模块。
	const FString StructPath = TEXT("/Script/EastRimWorld.CreatorGarmentPartRow");
	UScriptStruct* Row = FindObject<UScriptStruct>(nullptr, *StructPath);
	if (!TestNotNull(TEXT("SDK garment part row"), Row)) { return false; }
	UDataTable* Table = NewObject<UDataTable>();
	Table->RowStruct = Row;
	const FString Source = TEXT(R"([{"Name":"QingLan_Robe_F_LeftSleeve","GarmentId":"QingLan_Robe_F","PartId":"Sleeve_L","DisplayNameKey":"None","MaterialSections":[1],"LODIndex":0,"bDefaultEnabled":true,"Lengths":[]},{"Name":"QingLan_Robe_F_RightSleeve","GarmentId":"QingLan_Robe_F","PartId":"Sleeve_R","DisplayNameKey":"None","MaterialSections":[2],"LODIndex":0,"bDefaultEnabled":true,"Lengths":[]},{"Name":"QingLan_Robe_F_Belt","GarmentId":"QingLan_Robe_F","PartId":"Belt","DisplayNameKey":"CE_Part_JiangHu_ShangYi_1","MaterialSections":[3],"LODIndex":0,"bDefaultEnabled":false,"Lengths":[]},{"Name":"QingLan_Stockings_Heels","GarmentId":"QingLan_Stockings","PartId":"HighHeels","DisplayNameKey":"None","MaterialSections":[1,2],"LODIndex":0,"bDefaultEnabled":false,"Lengths":[],"bControlsShoePose":true}])");
	for (const FString& Error : Table->CreateTableFromJSONString(Source)) { AddError(Error); }
	if (!TestEqual(TEXT("Part count"), Table->GetRowMap().Num(), 4)) { return false; }
	UModInformationAsset* Mod = NewObject<UModInformationAsset>();
	FModConfig& Config = Mod->DataTables.AddDefaulted_GetRef();
	Config.ModConfigType = EModConfigType::CreatorGarmentParts;
	Config.DataTable = Table;
	const FString Folder = FPaths::AutomationTransientDir() / TEXT("GarmentParts") / FGuid::NewGuid().ToString();
	FModConfigExportResult Result;
	const bool bExported = FModConfigExporter::ExportFromModInformationAsset(Mod, Folder, Result);
	if (TestTrue(TEXT("Exported parts"), bExported) && TestEqual(TEXT("One config"), Result.DataTableConfigs.Num(), 1))
	{
		const FModConfigJsonEntry& Entry = Result.DataTableConfigs[0];
		TestEqual(TEXT("ConfigType"), Entry.ConfigType, FString(TEXT("CreatorGarmentParts")));
		TestEqual(TEXT("StructName"), Entry.StructName, StructPath);
		TestEqual(TEXT("JsonFile"), Entry.JsonFile, FString(TEXT("Config/CreatorGarmentParts.json")));
		FString Contents;
		TSharedPtr<FJsonObject> Json;
		if (TestTrue(TEXT("Read exported table"), FFileHelper::LoadFileToString(Contents, *(Folder / Entry.JsonFile)) && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Contents), Json) && Json.IsValid()))
		{
			TestEqual(TEXT("Row path"), Json->GetStringField(TEXT("StructName")), StructPath);
			const TSharedPtr<FJsonObject>* Rows = nullptr;
			const TSharedPtr<FJsonObject>* Belt = nullptr;
			const TSharedPtr<FJsonObject>* Sleeve = nullptr;
			const TSharedPtr<FJsonObject>* Heels = nullptr;
			if (TestTrue(TEXT("Exported rows"), Json->TryGetObjectField(TEXT("Rows"), Rows) && (*Rows)->TryGetObjectField(TEXT("QingLan_Robe_F_Belt"), Belt) && (*Rows)->TryGetObjectField(TEXT("QingLan_Robe_F_LeftSleeve"), Sleeve) && (*Rows)->TryGetObjectField(TEXT("QingLan_Stockings_Heels"), Heels)))
			{
				bool bVisible = true;
				TestTrue(TEXT("Belt starts hidden"), (*Belt)->TryGetBoolField(TEXT("bDefaultEnabled"), bVisible) && !bVisible);
				TestTrue(TEXT("Sleeve starts visible"), (*Sleeve)->TryGetBoolField(TEXT("bDefaultEnabled"), bVisible) && bVisible);
				bool bControlsPose = false;
				TestTrue(TEXT("Heel part drives shoe pose"), (*Heels)->TryGetBoolField(TEXT("bControlsShoePose"), bControlsPose) && bControlsPose);
				TestTrue(TEXT("Old rows do not affect shoe pose"), (*Sleeve)->TryGetBoolField(TEXT("bControlsShoePose"), bControlsPose) && !bControlsPose);
				const TArray<TSharedPtr<FJsonValue>>* Sections = nullptr;
				TestTrue(TEXT("Both shoe sections"), (*Heels)->TryGetArrayField(TEXT("materialSections"), Sections) && Sections->Num() == 2 && (*Sections)[0]->AsNumber() == 1.0 && (*Sections)[1]->AsNumber() == 2.0);
				TestTrue(TEXT("Belt section"), (*Belt)->TryGetArrayField(TEXT("materialSections"), Sections) && Sections->Num() == 1 && (*Sections)[0]->AsNumber() == 3.0);
			}
		}
		TestTrue(TEXT("ModInfo.json"), FFileHelper::LoadFileToString(Contents, *(Folder / TEXT("ModInfo.json"))) && Contents.Contains(Entry.JsonFile) && Contents.Contains(StructPath));
	}
	IFileManager::Get().DeleteDirectory(*Folder, false, true);
	return !HasAnyErrors();
}

#endif
