-- 仅向当前世界的宗门上衣列表登记。穿戴和部件选择由玩家在游戏内操作。
local Mod = {}
function Mod:OnModLoaded()
    local gm = UE.UGameplayStatics.GetGameMode(self.ModInfo)
    local config = gm and gm:GetGamePlayConfigurationAsset()
    if not config then return end
    local lists = config.ForceApparels
    local slot = UE.EArmorType.Armor
    local entry = lists:Find(slot) or UE.FNameIDArray()
    entry.IDs:AddUnique("QLP_Armor")
    lists:Add(slot, entry)
    config.ForceApparels = lists
end
return Mod
