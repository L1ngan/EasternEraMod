# EastRimWorld Mod Development Guide (English)

> Companion sample: [ParagonSunWukong/](ParagonSunWukong/) (based on the real `Content/Mods/ParagonSunWukong` character mod)
> Type reference: `BlueprintAPI_ModAuthors/en/INDEX.md` at the project root (all enums / structs / Blueprint API, bilingual)

---

## 1. Mod folder layout

Each mod is a folder under `Content/Mods/` (or the Steam Workshop install directory):

```
MyMod/
├── ModInfo.json      # metadata (required)
├── Main.lua          # Lua entry (optional; config-only mods may omit it)
├── Config/           # DataTable/DataAsset override JSON (optional)
│   └── *.json
├── MyMod.png         # icon (optional)
├── MyModGameplayTags.ini  # custom GameplayTags (optional)
└── *.pak             # cooked assets (produced by the packaging tool)
```

## 2. ModInfo.json fields

| Field | Type | Description |
|---|---|---|
| `ModId` | string | **Required.** Unique identifier (ASCII, no spaces) |
| `ModName` | string | Display name |
| `Version` | string | Version like "1.0.0" (used by save-compatibility checks) |
| `Author` / `Description` | string | Author / description |
| `Icon` | string | Icon file relative to the mod root (extension may be omitted) |
| `MainLuaFile` | string | Lua entry, defaults to `Main.lua` |
| `LogLevel` | string | Lowest level written to this mod's log file: `Log` / `Warning` / `Error` / `None`; defaults to `Warning` (see [7.2](#72-per-mod-log-file)) |
| `NewGameLoad` | bool | true = also loaded early when the player clicks "New Game", so its configs already apply in the new-game setup screens; it is loaded as usual when entering the game world (new game or loaded save alike). See [3](#3-lifecycle) |
| `MinGameVersion` | string | Minimum required game version |
| `ModToolVersion` | string | Packaging tool version (written automatically; used for compatibility checks) |
| `Dependencies` | array | `[{"ModId":"OtherMod","MinVersion":"1.0","Required":true}]` — loaded in dependency order |
| `IncludeGameplayTags` | bool | Whether the mod ships a custom GameplayTags ini |
| `GameplayTagsIniFile` | string | Tag ini file name (defaults to `{ModId}GameplayTags.ini`) |
| `DataTableConfigs` | array | DataTable overrides `[{"ConfigType":"CommonBuff","JsonFile":"Config/xx.json","StructName":"/Script/EastRimWorld.CommonBuff","bOverrideData":false}]` |
| `DataAssetConfigs` | array | DataAsset overrides `[{"AssetType":"NewGameConfiguration","JsonFile":"...","bOverrideData":false}]` |
| `PublishedFileId` | string | Steam Workshop id (filled automatically after upload) |
| `LocalOverride` | bool | true = test an uploaded mod locally: when the copy under `Content/Mods` has the same `ModId` as a subscribed Workshop item, the local copy wins and the Workshop copy is not loaded; `Mod.Status` shows `Source=Local(Override)` and the skipped Workshop folder. Only applies to local copies. The launch option `-ModLocalOverride` does the same without editing the JSON (new in 2026-11, see [8](#8-packaging--publishing)) |
| `Settings` | array | Declared settings that players and the mod can change; values persist across saves (new in 2026-11, see [4.14](#414-mod-settings)) |

Valid `ConfigType` values: see the `EModConfigType` type page; `AssetType`: see `EModDataAssetType`.

## 3. Lifecycle

```
Discovery (scans Content/Mods + the Workshop directory)
→ player enables the mod → LoadMod:
   ① mount .pak assets
   ② register the GameplayTags ini (idempotent)
   ③ apply DataTableConfigs / DataAssetConfigs JSON overrides
   ④ run Main.lua (isolated sandbox) → call Mod:OnModLoaded()
→ runtime: event / timer / command callbacks
→ unload: Mod:OnModUnloaded() → the engine auto-cleans every timer/command/event
  listener owned by this mod → unmount .pak
```

**When mods are loaded and unloaded** (game versions from November 2026):

- **Entering the game world** (new game, loading a save, including loading a save in-game): every mod enabled in the mod manager is loaded.
- **Mods with `NewGameLoad=true`** are also loaded early when the player clicks "New Game", so their configs already apply in the new-game setup screens; they are loaded as usual when entering the game world.
- **Before leaving the current game world** (new game, loading a save, loading a save in-game, returning to the main menu): `Mod:OnModUnloaded()` is called first, and the mod's timers, commands, event listeners, button bindings and pushed widgets are cleaned up. In the new world, Main.lua and `Mod:OnModLoaded()` run again.
  - Why: config tables and UI belong to the current world and are recreated in the new one, so the mod's changes must be applied again.
  - The .pak stays mounted.
- **Changing places** (entering a city, a battlefield, etc.) does **not** run Main.lua again.
- **Returning to the main menu** unloads every mod.

So: initialize in `OnModLoaded` (change config tables, register events), only clean up in `OnModUnloaded`, and do not assume Main.lua runs only once per game session. Do not call `DiscoverMods`, `LoadMod` or `UnloadMod` of `ModSubsystem` from Lua; the game manages mod loading.

**Save compatibility:** each save records the enabled mods and their versions. On load, missing / disabled / version-mismatched mods are reported to the player through the UI.

## 4. Lua API reference

Mod Lua runs in an isolated sandbox; engine exports are reachable through the `UE` namespace.

### 4.1 Basics

| API | Description |
|---|---|
| `UE.UModLuaLibrary.ModLog(ModId, Message, Level)` | Logging; Level = "Log"/"Warning"/"Error". Entries at or above the ModInfo.json `LogLevel` are also written to this mod's log file (see [7.2](#72-per-mod-log-file)) |
| `UE.UModLuaLibrary.IsModLoaded(nil, ModId)` | Whether another mod is loaded |
| `UE.UModLuaLibrary.GetModInfo(nil, ModId)` | Mod runtime info (version/state/path) |
| `UE.UModLuaLibrary.LoadAndApplyModConfigFromJson(nil, ModId, false)` | Re-apply this mod's JSON configs manually (already applied on load) |

### 4.2 Game event subscription (the recommended gameplay hook)

```lua
local id = UE.UModEventBus.RegisterModEvent("OnDayChanged", function(EventName, Payload, Params)
    -- Payload: related UObject (may be nil); Params: string key/value table
end)
UE.UModEventBus.UnregisterModEvent(id) -- optional; auto-cleaned on unload
```

| Event | Fires when | Payload | Params |
|---|---|---|---|
| `OnNewGameStarted` | New-game world finished initializing | SaveGameDataActor | — |
| `OnLoadGameComplete` | Loaded-game world finished initializing | SaveGameDataActor | — |
| `OnDayChanged` | Every in-game day | WorldDirector | GameDay, GameYear |
| `OnSeasonChanged` | Season change | WorldDirector | Season(int), GameYear |
| `OnWeatherChanged` | Weather effect takes effect | WorldDirector | Weather(int) |
| `OnEnterPlace` | Entering a place (sub-level loaded) | AWorldPlace | PlaceID, LevelName |
| `OnExitPlace` | Leaving a place | AWorldPlace | PlaceID, LevelName |
| `OnEnterPlaceComplete` | **All** initialization done after entering a place (incl. videos/sequences) | AWorldPlace | PlaceID |
| `OnBuildingComplete` | A building finished construction | — | ConfigId, BuildGuid |
| `OnCharacterDeath` | Character death (unified death point) | character actor | DeathOrgan |
| `OnBreakThroughCompleted` | Realm breakthrough succeeded | character actor | CharacterGuid, RealmLevel |
| `OnEmergentEventSpawned` | An emergent event landed | EmergenceDirector | EventID, InstanceGuid |
| `OnBuildMenuOpened` | The build menu expanded a category | build menu widget | CategoryId |
| `OnBuildMenuClosed` | The build menu collapsed its category | build menu widget | CategoryId (the one just collapsed) |
| `OnBuildCategoryChanged` | The expanded category changed (incl. expand / collapse) | — | CategoryId (empty when collapsed) |
| `OnBuildTabChanged` | The shown sub-tab changed (not fired for the reset to "All" when a category expands) | — | TabId (empty for "All"), CategoryId |
| `OnBuildMenuModWidgetCreated` | The build menu created one of your widgets (see [4.6](#46-build-menu-api)) | your widget | RegisterId, Slot |
| `OnBuildPlaceStarted` | Building placement started (a cursor-following preview appeared; moving an existing building counts too) | — | BuildId |
| `OnBuildPlaceEnded` | Placement ended (placed, cancelled, or switched to another building) | — | BuildId |
| `OnGameSaving` | Before the whole save is written (**synchronous**: save data written in the callback goes into this save) | — | — |
| `OnGameSaved` | Saving finished | — | Success (true/false), SlotID |
| `OnBuildingPlaced` | The player places a building (a construction site appears; includes presets, roofs, auto pillars) | building | ConfigId, BuildGuid, BatchId, IsTransfer |
| `OnBuildingRemoved` | A building is removed (demolished, lost support, destroyed, construction cancelled, wall replaced) | — (already destroyed) | ConfigId, BuildGuid, Reason (Demolished / Collapsed / Destroyed / Cancelled / Replaced / Removed), BatchId |
| `OnItemCrafted` | A production building outputs items | building | BuildGuid, FormulaId, ItemId, Count, Quality, CrafterGuid |
| `OnDiscipleJoined` | A human joins the player sect | — | CharacterGuid, Reason (Visitor / PostStation / Recruited / Orphan / Returned / Unspecified), FromForceGuid |
| `OnDiscipleLeft` | A formal disciple leaves the player sect | — | CharacterGuid, Reason (Death / Expelled / leave reason enum name) |
| `OnContainerItemAdded` / `OnContainerItemRemoved` | Items added to or removed from a warehouse, special storage or trade area (see [4.15](#415-storage)) | the container building (nil if demolished) | ItemId, Count, Total, Reason, BuildGuid, ContainerType |
| `OnCharacterTrapped` | A disciple is judged trapped (stuck at one spot repeatedly, or a whole floor cannot reach the ground) | character | CharacterGuid, Storey, IsPlayerDisciple |
| `OnModSettingChanged` | A mod setting value changed (**synchronous**) | — | ModId, Key, Value |

The 7 build events are all broadcast **on the next tick**; callbacks read the latest state.

The events added in 2026-11 (except `OnGameSaving` and `OnModSettingChanged`) are also sent on the **next frame**; building and storage changes during loading or place changes send no events. When `OnLoadGameComplete` fires, characters and buildings are not spawned yet; wait for the following `OnEnterPlaceComplete` to work with them. Demolishing an area sends one event per building in the same frame with the same `BatchId`. Deaths outside the home base (battles, secret realms, cities) do not go through the sect roster leave flow and send no `OnDiscipleLeft`; listen to `OnCharacterDeath` as well.

### 4.3 Timers

```lua
local timerId = UE.UModLuaLibrary.RegisterModRepeatingTimer(nil, 5.0, true, fn) -- interval s, looping
UE.UModLuaLibrary.UnregisterModRepeatingTimer(timerId)
UE.UModLuaLibrary.RegisterModNextTick(nil, fn)  -- one-shot next tick (retry while world not ready)

-- Real-time timer (added Nov 2026): no WorldContext parameter
local rtId = UE.UModLuaLibrary.RegisterModRealTimeTimer(1.0, true, fn) -- interval s, looping
UE.UModLuaLibrary.UnregisterModRealTimeTimer(rtId)
```

- `RegisterModRepeatingTimer` runs on game time: it practically stops while the game is paused (speed 0, e.g. while the character editor map is open, see [4.8](#48-character-editor-map-with-a-mod-ui)), is suspended while switching places, and resumes after entering the new place.
- `RegisterModRealTimeTimer` runs on real time: it ignores pause, game speed and sub-level loading; it is skipped while switching places; it unregisters itself after 3 consecutive callback errors and is cleaned up when the mod unloads. Returns a timer id, or 0 on failure. Requires a game version that includes this API.

### 4.4 Console commands

```lua
UE.UModLuaLibrary.RegisterModConsoleCommand("mymod.dosomething", "description", function(Args)
    -- Args: array of argument strings (split on spaces)
end)
UE.UModLuaLibrary.UnregisterModConsoleCommand("mymod.dosomething")
```

Commands are entered in the console. Release builds have no console by default; see [7.1](#71-using-the-console-in-release-builds) to enable it.

### 4.5 Replacing DataTable rows at runtime (advanced)

```lua
UE.UModLuaLibrary.ReplaceDataTableRow(DataTable, "RowName", RowStruct)
```
RowStruct must match the table's row struct. For everyday tweaks prefer the
**DataTableConfigs JSON route** (toggles with the mod, validated by packaging).

### 4.6 Build menu API

> Added in November 2026; requires a game version that includes it. All functions live under `UE.UModBuildLibrary`; the first argument is the world context — pass `nil`. Functions with output parameters return them in Lua after the return value (`ret, out1, ...`).

**Build menu data** (four tables; the table name is the `ConfigType`):

```
BuildListCategorizeConfig  top-level categories (icon row at the bottom of the menu)  fields: DisplayName, Sort, Icon[normal/hovered/pressed]
   ▲ BuildTabConfig.Category = category ID
BuildTabConfig             sub-tabs (text tabs above the icon row; the leading "All" tab is not a row)  fields: TabName, Sort, Category
   ▲ BuildingUI.Category = sub-tab ID
BuildingUI                 how a building shows in the menu; row ID = building ID  fields: Category, DisplayName, Icon, Desc
BuildConfig                the buildings themselves; list order follows this table's row order (BuildingUI.Sort is not used)
```

- A building appears in the menu when it has a `BuildConfig` row, a `BuildingUI` row whose `Category` is an existing sub-tab, and it is unlocked.
- A sub-tab (and a category) only gets a button when it contains **at least one unlocked building**; otherwise it is hidden (not greyed out).
- **`Sort` must be unique within a level**: if two sub-tabs of the same category, or two categories, share a `Sort`, the menu keeps only one of the buttons.
- Adding a sub-tab only needs data, no blueprint change: add a `BuildTabConfig` row, then set the buildings' `BuildingUI.Category` to it. The sub-tab row does not scroll; one or two extra tabs per category are fine, many more will overflow the panel.
- **Do not move vanilla buildings to another sub-tab**: rooms, combinations and prison facilities recognize a building by its sub-tab, so moved buildings stop counting for them. The runtime API refuses such changes; JSON overrides do not, at your own risk.

**Queries**

| API | Description |
|---|---|
| `GetAllBuildCategoryIds(nil)` | All category IDs, sorted by Sort |
| `GetAllBuildTabIds(nil, CategoryId)` | Sub-tab IDs sorted by Sort; pass `nil` for all categories |
| `GetBuildCategoryConfig(nil, CategoryId)` | → `ok, Row` (`FModBuildListCategorizeStruct`) |
| `GetBuildTabConfig(nil, TabId)` | → `ok, Row` (`FModBuildTabStruct`) |
| `GetBuildUIData(nil, BuildId)` | → `ok, Row` (`FModBuildUIData`) |
| `GetBuildTabIdByBuildId(nil, BuildId)` / `GetBuildCategoryIdByTabId(nil, TabId)` | Sub-tab of a building / category of a sub-tab; None if not found |
| `GetBuildIdsByTab(nil, TabId, bOnlyUnlocked)` | Buildings in a sub-tab, in menu order |
| `CanBuild(nil, BuildId)` | → `ok, Reason` (`EBuildUnavailableReason`) |
| `CanUseBuildTab(nil, TabId)` | → `ok, Reason`; unusable when it has no unlocked building |

`EBuildUnavailableReason`: `None`, `ConfigMissing` (no building / sub-tab config), `NoMenuConfig` (no menu row, or it points to a missing sub-tab), `NotUnlocked`, `NoUnlockedBuildingInTab`, `UpperStoreyClosed` (stairs leading up while the upper storey is not open yet; the menu hides them too). Only the enum is returned — write your own message text. During the tutorial the menu only shows tutorial-unlocked buildings; these functions do not account for that.

**Runtime registration** (changes the in-memory tables only)

```lua
local tab = UE.FModBuildTabStruct()
tab.TabName = "My Tab"
tab.Sort = 75                     -- must not clash with other sub-tabs of the same category
tab.Category = "BaseBuilding"     -- must be an existing category
UE.UModBuildLibrary.RegisterBuildTab(nil, "MyMod_Tab", tab, true)

-- menu row for your own new building (its BuildConfig row must already exist); existing rows cannot change sub-tab
local ui = UE.FModBuildUIData()
ui.Category = "MyMod_Tab"
ui.DisplayName = "My Building"
ui.Icon = UE.UObject.Load("/Game/Mods/MyMod/UI/T_MyBuilding.T_MyBuilding")
UE.UModBuildLibrary.RegisterBuildUIData(nil, "MyMod_Building", ui, true)

UE.UModBuildLibrary.RefreshBuildMenu(nil)  -- make the menu rebuild from the tables now

-- change one field of an existing row: read the whole row, modify, write it back
local ok, cat = UE.UModBuildLibrary.GetBuildCategoryConfig(nil, "BaseBuilding")
cat.DisplayName = "Housing"
UE.UModBuildLibrary.RegisterBuildCategory(nil, "BaseBuilding", cat, true)
```

- `RegisterBuildCategory` / `RegisterBuildTab` / `RegisterBuildUIData` **write the whole set of listed fields**; to change one field, `Get…` the row first, modify it, then register it back. With the last argument `bOverrideExisting = false`, an existing row makes the call return false.
- Rejected (returns false and writes a ModLog): empty ID; a sub-tab whose `Category` is not an existing category; a menu row whose `Category` is not an existing sub-tab, or whose building has no `BuildConfig` row; changing the `Category` of an existing menu row; a `Sort` that clashes within its level.
- Registrations live in memory only and are not saved: register again after loading a save or starting a new game (in `OnLoadGameComplete` / `OnNewGameStarted`); nothing is rolled back when the mod unloads. Call `RefreshBuildMenu` after registering, otherwise changes show up only after the next place change (switching categories does not refresh the sub-tabs).
- A category's `Icon` is an array of soft references (normal / hovered / pressed). Prefer setting icons for new categories in JSON (section 5); at runtime you can `GetBuildCategoryConfig` an existing category as a template and keep its icons.

**Driving the menu** ("menu open" means a category is expanded, so the sub-tab row and the list are visible)

| API | Description |
|---|---|
| `IsBuildMenuOpen(nil)` | Whether a category is expanded |
| `OpenBuildMenu(nil, CategoryId)` | Open the build tab of the bottom bar; also expand that category when it is not `nil` |
| `SelectBuildCategory(nil, CategoryId)` | Expand a category, same as clicking its icon |
| `SelectBuildTab(nil, TabId)` | Switch to a sub-tab (expands its category first if needed); `nil` means "All" of the current category |
| `CloseBuildMenu(nil)` | Collapse the category |
| `ShowBuildItems(nil, BuildIds)` | Show only these buildings in the vanilla list (a category must be expanded); an empty array restores it, so does switching tabs or collapsing |
| `GetCurrentBuildCategoryId(nil)` / `GetCurrentBuildTabId(nil)` | Expanded category / shown sub-tab (None for "All" or when collapsed) |
| `GetBuildMenuWidget(nil)` | The build menu widget (read-only use, e.g. measuring vanilla widgets with `UE.UModLuaLibrary.GetWidgetByName`, see [4.7](#47-ui-widgets-and-buttons)) |

Categories and sub-tabs without unlocked buildings have no button; `Select…` on them returns false.

**Placing buildings**

| API | Description |
|---|---|
| `BeginPlaceBuilding(nil, BuildId)` | Enter placement preview for the building, same as clicking it in the build list; placing, line drag and box drag then work as vanilla |
| `SelectBuildItem(nil, BuildId)` | Switch the menu to the building's sub-tab, then `BeginPlaceBuilding` |
| `CancelPlaceBuilding(nil)` | Cancel the current placement, same as right-clicking while placing; does nothing otherwise |
| `IsPlacingBuilding(nil)` | → `placing, BuildId` |
| `GetSelectedBuildId(nil)` | The menu has no separate selection; returns the building being placed |
| `CanPlaceCurrentBuilding(nil)` | → `ok, TipsType` (`EPlaceBuildingTipsType`: why the current spot is invalid); false and `Normal` when not placing |

`BeginPlaceBuilding` requires: the building is unlocked, the player is controlling the pawn in their base (not on the world map, a city visit, etc.), and the mouse is over the scene (over UI no preview is created and it returns false). There is no "confirm placement" API — the player still clicks in the scene to place.

**Adding your own widget to the menu**

```lua
local cls = UE.UClass.Load("/Game/Mods/MyMod/UI/WBP_MyTabBar.WBP_MyTabBar_C")
local regId = UE.UModBuildLibrary.RegisterBuildMenuWidget(nil, UE.EBuildMenuModSlot.BelowSubTabs, cls, 0)
UE.UModEventBus.RegisterModEvent("OnBuildMenuModWidgetCreated", function(EventName, Widget, Params)
    if tonumber(Params.RegisterId) ~= regId then return end
    -- the menu is rebuilt on every place change / load, creating a new instance and firing this event again: bind buttons here
    local btn = UE.UModLuaLibrary.GetWidgetByName(Widget, "Btn_Variant1")
    UE.UModLuaLibrary.BindWidgetClicked(btn, function()
        local ids = UE.TArray(UE.FName)
        ids:Add("MyMod_Building_A")
        ids:Add("MyMod_Building_B")
        UE.UModBuildLibrary.ShowBuildItems(nil, ids)
    end)
end)
```

- The only slot for now is `BelowSubTabs`, right under the sub-tab row. It is shown only while a category is expanded and the slot holds at least one widget; the vanilla list moves down to make room. Several widgets in the slot are ordered by Order, ascending.
- Do not add widgets directly to the vanilla category rows or list — they are cleared whenever the menu refreshes.
- `UnregisterBuildMenuWidget(nil, regId)` unregisters and removes the instance; `GetBuildMenuModWidget(nil, regId)` returns the current instance (nil when the menu does not exist). Everything is unregistered automatically when the mod unloads.
- Typical use: draw your own row of "third-level" buttons that filter the vanilla list with `ShowBuildItems`, or start placement directly with `BeginPlaceBuilding`.

**Building variants (different sizes / styles of one building)**

> Added in November 2026; requires a game version that includes this API. Another variant of a building (different size, mesh or cost) is **a separate row** in the building config table that points back to the base building through `VariantOf`. A placed variant is that row: footprint, cost, workload and save/load all follow its own config.

Config (both tables are needed; use override mode `bOverrideData=true` for the building config table, see section 5 for why):

| Table | Field | What to fill in |
|---|---|---|
| `BuildConfig` | row name, `ID` | the variant ID, identical |
| | `TemplateID`, `VariantOf` | both the base building ID, and they must be identical. The base row must already be in the table when the variant row is merged: a vanilla building, or a mod / an earlier table of the same mod that loads earlier |
| | `Size`, `StaticMeshes`, `BuildResource`, `Workload`, etc. | the variant's own values; write arrays and maps in full |
| | every bool field | set explicitly to the base row's values (top-level bools are always written when merging; a missing one overwrites the base value with the default) |
| `BuildingUI` | `Category` | **the base building's sub-tab** (rooms, combinations and prison cells recognise facilities by sub-tab) |
| | `DisplayName`, `Icon` | the variant's name and icon |

- Do **not** put variant rows into any unlock table. Once the base building is unlocked the variants can be built; the vanilla build list and the new-building badge never list variant rows on their own.
- When merging, a variant row whose `TemplateID` differs from `VariantOf`, or whose template row is not in the table yet, is rejected; the reason goes to the log.
- In game, a variant row that fails any of the following is invalid: it does not join the family, the variant API and `CanBuild` refuse to build it, and the log says why.
  - The row name equals `ID`.
  - The base row exists and is not a variant row itself.
  - `EnvironType`, `BuildingType`, `BuildNum` and `BuildNumGroup` equal the base row's.
  - Both rows have menu rows, with the same sub-tab, and that sub-tab exists.
- A variant counts as its base building for: "own building X" quests, room and combination facility requirements, build limits, raid strength, tech point conversion and the first-build reputation reward. Where a specific variant ID is required, only that variant counts. Crafting station numbering and the initial score on completion use each row's own ID; after one station is demolished, stations of the same crafting type are re-scored together, base and variants included.

| Function | Notes |
|---|---|
| `GetBuildVariants(nil, BuildId)` | → `TArray<FModBuildVariantInfo>`: the base building first, then variants in building config row order; `BuildId` may be the base or any variant. Without variants it returns 1 entry (the base); for a missing building or an invalid variant row it returns an empty array |
| `SetBuildVariant(nil, BuildId, VariantId)` | → `ok, Reason`: remembers which variant `BeginPlaceBuilding` / `SelectBuildItem` will place for this base building. In memory only, not saved, and **does not touch the current preview**; passing the base ID restores the default; on failure it returns false and keeps the remembered choice: first, missing ID → `ConfigMissing`, another family or an invalid variant → `NotInVariantFamily`; after that the chosen row goes through `CanBuild` and its reason is returned as is: no menu row or sub-tab → `NoMenuConfig`, base building not unlocked → `NotUnlocked`, stairs leading up while the upper storey is not open → `UpperStoreyClosed` |
| `GetBuildVariant(nil)` | → `ok, BuildId, VariantId`: while placing, the base building and the row being placed; false when not placing |
| `GetSelectedBuildVariant(nil, BuildId)` | the remembered variant (the base itself if none), for drawing the selected state |

`FModBuildVariantInfo` fields:

- `VariantId`, `BuildId` (the base), `DisplayName`, `Icon`, `Size` (before rotation), `bIsDefault`;
- `bAvailable`: passes the config and unlock checks, same as `CanBuild`; it does not cover materials (nothing is deducted on placement, workers haul materials during construction), placement spot or build limit;
- `UnavailableReason`: why `bAvailable` is false;
- an empty `Icon` does not fall back to the base building's icon; use the first entry's (the base) `Icon` yourself.

```lua
-- Variant button: list the variants; when the player picks one, remember it and switch the preview right away
local list = UE.UModBuildLibrary.GetBuildVariants(nil, "LuohanBed")
for i = 1, list:Num() do
    local v = list[i]
    print(v.VariantId, v.DisplayName, v.Size.X, v.Size.Y, v.bAvailable)
end
local ok, reason = UE.UModBuildLibrary.SetBuildVariant(nil, "LuohanBed", "MyMod_LuohanLong")
if ok then
    -- remembered; this may still fail (not in the base, mouse not over the scene)
    local placing = UE.UModBuildLibrary.BeginPlaceBuilding(nil, "LuohanBed")  -- places the remembered variant
    if not placing then
        -- placement did not start: just update the selected state; the next placement uses the remembered variant
    end
end
```

- Clicking the base building's icon in the vanilla build list still places the base and ignores the remembered choice. To make your own icon use the remembered variant, call `BeginPlaceBuilding` in your click callback.
- The building ID in placement-start, placed and demolished events is the variant row ID (`Params.BuildId` for placement start, `Params.ConfigId` for placed and demolished); to filter by base building, map it with `GetBuildVariants` first. The placement-start event is sent one frame later, so use the ID in the event rather than calling `GetBuildVariant` for the current state.
- Not supported:
  - changing the variant of a building that is already placed;
  - re-parenting a published variant to another base building (per-family results such as the first-build reputation reward are not recomputed);
  - variants of graveyard buildings.
- Variants are best suited to single-placement facilities (tables, chairs, beds, facilities, decorations).
- If the base building has supporting grids (`SupportingGrids`), extra footprint info, a rebuild chain, warehouse grid offsets or a navigation collision mesh, the SDK cannot change those fields, so the variant row keeps the base building's small-size values; the log warns about it.

### 4.7 UI widgets and buttons

> Added in November 2026; requires a game version that includes this API.

| API | Notes |
|---|---|
| `UE.UModLuaLibrary.GetWidgetByName(Widget, "Btn_Save")` | Finds a child widget by its designer name; nil if not found. The widget does not need Is Variable checked |
| `UE.UModLuaLibrary.GetAllChildWidgets(Widget)` | All child widgets (nested ones included), as an array |
| `UE.UModLuaLibrary.BindWidgetClicked(Button, fn)` | Binds a click; returns a bind id (0 on failure). Supports `Button` and `CommonButtonBase`; the callback receives the button |
| `UE.UModLuaLibrary.UnbindWidgetClicked(BindId)` | Unbinds; returns bool |
| `UE.UModLuaLibrary.PushModWidgetToLayer(nil, LayerName, WidgetClass)` | Pushes a widget onto the game's UI layer stack and returns the instance (nil on failure). `LayerName` accepts only `"Menu"` (menus, full-screen panels) and `"Modal"` (modal popups) |

```lua
local cls = UE.UClass.Load("/Game/Mods/MyMod/UI/WBP_MyPanel.WBP_MyPanel_C")
local panel = UE.UModLuaLibrary.PushModWidgetToLayer(nil, "Menu", cls)
if panel then
    local btn = UE.UModLuaLibrary.GetWidgetByName(panel, "Btn_Close")
    UE.UModLuaLibrary.BindWidgetClicked(btn, function(Button)
        panel:DeactivateWidget()  -- close the panel
    end)
end
```

- The engine's `GetWidgetFromName`, `GetRootWidget` and `WidgetTree`'s `GetAllWidgets` are not Blueprint-callable, so Lua cannot call them (they always come back empty). Use the functions above instead.
- Click bindings belong to the current mod: timers and events registered inside the callback belong to it too, callback errors go to ModLog, and bindings are removed when the mod unloads.
- Widgets pushed onto the layer stack:
  - the widget class must derive from `CommonActivatableWidget`;
  - to show the mouse cursor, implement "Get Desired Input Config" in the widget Blueprint and return Menu mode;
  - to close it with Esc, check `Is Back Handler` in the class defaults; close it from code with `DeactivateWidget()`;
  - widgets a mod pushed are removed automatically when the mod unloads.
- The `Game` layer is not available: the game treats the widget on that layer as its main HUD and calls the main-HUD interface on it, which a mod widget does not implement, and the game crashes. Passing `"Game"` returns nil and writes a ModLog error.
- Do not use `AddToViewport` for interactive widgets: they are not on the layer stack, so the mouse cursor and Esc are controlled by whatever widget is active there.

### 4.8 Character editor map with a mod UI

> Added in November 2026; requires a game version that includes this API.

```lua
local mgr = UE.AWorldMapManage.GetWorldMapManage()
local cls = UE.UClass.Load("/Game/Mods/MyMod/UI/WBP_MyEditor.WBP_MyEditor_C")
if mgr:OpenCharacterEditorMapEx(cls, TargetGuid) then  -- pass UE.FGuid() when there is no target disciple
    -- the character editor map starts loading; WBP_MyEditor is pushed once it has loaded
end
```

| API (`AWorldMapManage` instance methods) | Notes |
|---|---|
| `OpenCharacterEditorMapEx(WidgetClass, TargetCharacterGuid)` | Loads the character editor map and shows the mod widget instead of the sect apparel UI; returns whether loading started |
| `GetCharacterEditorTargetGuid()` | The target disciple Guid passed this time |
| `GetCharacterEditorTargetCharacter()` | The target disciple; nil when not present |
| `GetCharacterEditorPreviewCharacter()` | The preview character (stand-in) in the studio; nil when not in studio mode |
| `RefreshCharacterEditorPreview()` | Copies the target disciple's look onto the stand-in again on the next frame; returns false when not in studio mode |
| `SetCharacterEditorCameraOrbit(Yaw, Pitch)` | Orbits the studio camera around the stand-in to a yaw and pitch relative to the default shot (degrees; positive Pitch raises the camera to look down; total pitch is limited to ±89°); returns bool |
| `SetCharacterEditorCameraDistance(Distance)` | Camera distance to the stand-in (cm; negative values count as 0); returns bool |
| `SetCharacterEditorCameraHeight(Height)` | Camera height offset from the default shot (cm); returns bool |
| `ResetCharacterEditorCamera()` | Returns the camera to the default shot from when the map opened; returns bool |
| `GetCharacterEditorCameraDefaultDistance()` | The default distance, for scaling the zoom; 0 when unavailable |
| `GetCharacterEditorCamera()` | → `ok, distance, height, yaw, pitch`: the current camera, in the same terms as the Set functions above (distance in cm; height is the offset from the default position; yaw and pitch are relative to the default angle). It reads the actual camera state, so changes made by other UIs or mods are included; `ok` is false outside the studio. New in 2026-12 (in testing) |
| `GetCharacterEditorCameraPitchRange()` | → `ok, minPitch, maxPitch`: the `Pitch` range `SetCharacterEditorCameraOrbit` can actually reach (the ±89° total pitch limit converted to the default angle). Distance is only limited to ≥ 0 and height is not limited; there are no other hidden limits. New in 2026-12 (in testing) |
| `GetCharacterEditorExpressions()` | → expression IDs (rows of the expression table; currently `Smile`, `Shy`, `Angry`, `Sad`, `Surprise`, `CloseEyes`); empty outside the studio. New in 2026-12 (in testing) |
| `CanPlayCharacterEditorExpressions()` | Whether the stand-in's current head can show expressions. The head needs blink and expression morphs; currently only the `woman_head2` head has them, so it is false for all other heads (grey out the buttons). `GetCharacterHeadId` tells you which head a character uses |
| `PlayCharacterEditorExpression(ExpressionId)` | Plays an expression on the stand-in with the blend-in / hold / blend-out from the expression table, then returns to neutral; false when the expression does not exist or the head does not support it |
| `StopCharacterEditorExpression()` | Blends the stand-in's expression back to neutral; returns bool |

- The widget class must derive from `CommonActivatableWidget`; set up mouse and Esc as in [4.7](#47-ui-widgets-and-buttons). The original `OpenCharacterEditorMap()` is unchanged, and the sect apparel button still opens the original UI.
- Returns false when: the widget class is empty; the map is in use (the sect apparel UI is open, or the previous session has not finished closing); you are not in a normal place (a place switch is in progress, or the player is controlling another pawn, e.g. city visits or sparring); a Guid was passed but it is not a human disciple of the player's force who is currently present.
- While it is open:
  - the mod widget is on the Menu layer; the main HUD is removed, so its hotkeys do not work; the game is paused once the loading screen closes;
  - once the map loads, the preview character takes over player control and keeps animating while the game is paused; the view stays on a level camera in the map (outside the studio it may not face the stage). To use your own camera, call `SetViewTargetWithBlend(Camera, 0)`: the blend time must be 0 (blending runs on game time and stalls while paused), and move the camera every frame from a real-time timer. Do not enable the plugin's studio camera `CameraStudio` in the map; its interpolation stalls while the game is paused;
  - open sub-pages with `PushModWidgetToLayer(nil, "Menu" or "Modal", Class)` — this does not close the map; close your sub-pages yourself before closing the main widget;
  - game-time timers practically stop while the game is paused; use `RegisterModRealTimeTimer` (see [4.3](#43-timers)).
- Closing: press Esc or call `DeactivateWidget()`. Once the widget leaves the layer stack, the map closes automatically and the place HUD returns. Game speed is back at 1 afterwards (every loading screen resets it to 1, same as the original apparel UI).
- The target disciple is only checked when opening; if it later leaves or dies, `GetCharacterEditorTargetCharacter()` returns nil, so check before use.

**Studio (when a target disciple is passed)**

> Added in November 2026; requires a game version that includes this API.

- With a valid Guid, the preview character in the map takes on the target disciple's current look (body, face, hair, apparel, colors) and acts as a display-only stand-in. The disciple stays where they are and is never moved.
- After a successful call on **the target disciple** to `SetCharacterApparel`, `ClearCharacterApparel`, `RemoveCharacterPersonalApparel`, `ResetCharacterApparels` or `SetCharacterCustomizationId` from [4.9](#49-character-appearance-and-personal-apparel), the stand-in refreshes on the next frame. Changes go straight into the disciple's save data, so nothing needs to be written back when the map closes.
- The stand-in also shows the target disciple's extended appearance (makeup, huadian / mianye, brows and lashes, irises; see "Extended appearance" in [4.10](#410-customization-body-face-hair-colors)). After an extended-appearance write function is called on the target disciple, the stand-in follows; on the first visit, while textures load, it may show up a second or two later.
- To support "cancel", record the personal apparel and current preset with `GetCharacterPersonalApparels` and `GetCharacterCustomizationIds` when entering, and write them back on cancel.
- The stand-in appears already standing on the stage, with no entrance animation, and then plays its idle animation while the game is paused.
- View: a level camera in the map, placed at the default front shot of the stand-in (the framing designed by the plugin) when the studio opens.
- Camera controls: use the studio camera functions in the table above (orbit, distance, height, reset). They change the shot parameters and immediately move that level camera into place, even while the game is paused. How buttons, dragging or the mouse wheel map onto them is up to the mod.
- There are two ways to build a turntable:
  - Orbit the camera: call `SetCharacterEditorCameraOrbit` every frame from a real-time timer. The lights stay fixed relative to the stand-in, so the lit side changes as the camera moves.
  - Rotate the stand-in: the camera and lights stay still, like a real turntable. Get the stand-in with `GetCharacterEditorPreviewCharacter()` and call `K2_SetActorRotation(UE.FRotator(0, yaw, 0), false)` every frame from a real-time timer. The camera functions still work while the stand-in is turned: shots are always computed from the stand-in's facing when the studio opened, so the camera does not jump to the stand-in's current front. `ResetCharacterEditorCamera` does not reset the stand-in's facing; to restore it, record `K2_GetActorRotation()` when the studio opens and write it back.
- Lighting matches the sect apparel editor: opening the studio disables every enabled post-process volume in the scene (the map's own volume darkens the image and adds a heavy vignette), and closing the map restores them. If you add your own post-process volume, add it after the studio opens.
- These camera functions only work in the studio; once you switch to your own camera (`SetViewTargetWithBlend`) they no longer affect the view.
- Saving and restoring named camera presets ("full body", "face", ...) is up to the mod: read the four values with `GetCharacterEditorCamera`, store them with `SetModData` (see [4.12](#412-a-mods-own-data-shared-across-saves)), and restore them with the distance, height and orbit Set functions. `MinCameraDistance` / `MaxCameraDistance` of the plugin's own `CameraStudio` are offsets of its own spring arm and are not in the same units as the distance here.
- Expressions only affect the stand-in; they do not change the disciple and are not saved. They play while the game is paused. With the expression component attached, the stand-in also blinks naturally.
- If the target disciple leaves while the map is loading, or the preview character cannot be found, the map opens in plain override mode (`GetCharacterEditorPreviewCharacter()` returns nil).

```lua
local mgr = UE.AWorldMapManage.GetWorldMapManage()
if mgr:OpenCharacterEditorMapEx(cls, TargetGuid) then  -- TargetGuid: the target disciple's Guid
    -- after the widget is activated: automatic turntable, looking slightly down and a bit closer
    local yaw = 0
    UE.UModLuaLibrary.RegisterModRealTimeTimer(0.02, true, function()
        yaw = yaw + 0.5
        mgr:SetCharacterEditorCameraOrbit(yaw, 10)
    end)
    mgr:SetCharacterEditorCameraDistance(mgr:GetCharacterEditorCameraDefaultDistance() * 0.8)
end
```

You can also edit a disciple without the map: point the camera at the disciple in the current scene, push your UI as in 4.7, and write the result back with 4.9.

### 4.9 Character appearance and personal apparel

> Added in November 2026; requires a game version that includes this API.

| API (`UE.UModLuaLibrary`) | Notes |
|---|---|
| `SetCharacterApparel(Character, Slot, ApparelId)` | Sets the apparel for one slot and refreshes the look immediately; returns bool |
| `ClearCharacterApparel(Character, Slot)` | Makes one slot show nothing; returns bool |
| `ResetCharacterApparels(Character)` | Removes apparel set by mods: disciples of the player's sect go back to the sect apparel rules, other characters go back to showing their equipped gear; returns bool |
| `RemoveCharacterPersonalApparel(Character, Slot)` | Drops one slot from the personal apparel so it follows the sect apparel again (only for disciples of the player's sect); returns bool |
| `GetCharacterPersonalApparels(Character)` | The personal apparel as a "slot → apparel ID" map; a None value means the slot is left empty |
| `GetCharacterApparel(Character)` | What the character currently shows, as a "slot → apparel ID" map (the layered result when sect uniform or personal apparel is in use, otherwise the equipped gear; empty slots are left out). Works for visitors too. Added 2026-11 (in testing) |
| `SetCharacterCustomizationId(Character, ProfileId)` | Switches the customization preset (body, face, hair); apparel already set is kept; returns bool. Since November 2026 the chosen preset is stored in the mod data area (see [4.10](#410-customization-body-face-hair-colors)) instead of changing the character's own preset, so the character goes back to its own preset when the mod that wrote it is disabled. Switching the preset also clears this character's customization edits from 4.10 |
| `GetCharacterCustomizationIds(Character)` | → `ids, currentId`: every preset ID with the character's gender that `SetCharacterCustomizationId` accepts (rows added through JSON included, in table order), plus the character's current preset. Added November 2026. |
| `GetCustomizationPresetInfo(nil, ProfileId)` | → `ok, name, avatar`: the preset's name and thumbnail (`Texture2D`, may be nil, loaded synchronously). Added November 2026. |

```lua
local ok = UE.UModLuaLibrary.SetCharacterApparel(Character, UE.EArmorType.Armor, "MyMod_Robe")
local ids, currentId = UE.UModLuaLibrary.GetCharacterCustomizationIds(Character)
```

- `Character` must be a fully initialized human disciple (`AEastRimWorldCharacter_Human`).
- `Slot` accepts `UE.EArmorType.Helmet`, `Armor`, `Pants`, `Shoes`; since 2026-11 also `Accessory`, `Hairpin`, `Underwear` (lower underwear), `UpperUnderwear`, `Socks` (socks, stockings, leg wraps) and `Back` (capes, shoulder pieces, back items) (in testing). The equipment panel does not show the new slots yet; mods dress them with the functions in this section. Different slots show at the same time, so underwear, stockings and trousers can be layered; see "Layered apparel" below.
- `ApparelId` must be a row of the equipment table (`EquipmentConfig`) whose slot matches `Slot`, and the appearance asset (CDA) for the character's gender must be of the appearance class of that slot (table below); otherwise the call returns false and writes to the mod log.
- `ProfileId` must be a row of the customization preset table (`CharacterAppearancePreset`) with the same gender as the character's current preset. The sect leader and characters that use the protagonist's appearance are rejected. New bodies, faces and hairstyles can be added as rows of `CharacterAppearancePreset` and `CharacterAnatomyProfiles` through JSON (see the ParagonSunWukong example).
- In game versions before November 2026, the gender check in `SetCharacterCustomizationId` read the wrong field of the preset table, so it returned false even for presets of the same gender. Versions that include `GetCharacterCustomizationIds` have the fix.
- Apparel changes are stored in the character's save data and the chosen preset in the mod data area; both survive save/load and leaving and returning to a place. Customization presets are not affected by sect apparel.

**Personal apparel** (disciples of the player's sect who hold a post, the sect leader included):

- `SetCharacterApparel` and `ClearCharacterApparel` write the disciple's personal apparel. What the disciple shows is layered slot by slot as "equipped gear → branch uniform → personal apparel": slots set personally use the personal apparel, the other slots follow the sect apparel, or the equipped gear when the branch uniform is off.
- Toggling or saving a branch uniform, and transferring the disciple to another post, keep the personally set slots and update the rest as usual.
- If the mod that wrote the personal apparel is disabled, the personal apparel stops applying and the disciple returns to the sect apparel rules at the next sect apparel refresh (toggling a uniform, a transfer, and so on). Once the mod is enabled again, the next refresh layers it back on.
- `NewGameLoad=true` in ModInfo.json only makes a mod load early during new-game setup; it is still loaded when a save is loaded, so it has no effect on personal apparel. Earlier versions of this guide said such mods are not loaded when loading a save; that was wrong.
- Characters outside the player's sect (visitors and so on) are not managed by sect apparel; these functions change their look directly, and the first switch from "show equipped gear" to custom apparel fills the other slots with what the character currently wears.
- The sect apparel UI does not show which disciples use personal apparel.

**Layered apparel** (added 2026-11, in testing):

The character customizer layers apparel by the **class** of the appearance asset: every garment is its own mesh following the body pose, one garment per class, and different classes show together; the classes listed in a garment's `HiddenCDA_Classes` are hidden while it is worn. Each slot maps to one class:

| Slot `EArmorType` | Appearance class | Hidden by official clothes? |
|---|---|---|
| `Helmet` | `BP_CDA_Apparel_Hat` | — |
| `Hairpin` | `BP_CDA_Apparel_Glasses` | not by hats |
| `Armor` | `BP_CDA_Apparel_UpperBody` | — |
| `UpperUnderwear` | `BP_CDA_Apparel_UpperUnderWear` | by official tops |
| `Accessory` | `BP_CDA_Apparel_Accessory` | **by every official top**; use it for bracers and the like |
| `Back` | `BP_CDA_Apparel_Back` (new class, 2026-11) | no; use it for capes and back items |
| `Pants` | `BP_CDA_Apparel_LowerBody` | — |
| `Underwear` | `BP_CDA_Apparel_Underwear` | by official trousers |
| `Socks` | `BP_CDA_Apparel_Socks` | by official trousers |
| `Shoes` | `BP_CDA_Apparel_Feet` | — |

- Whether an outer layer hides an inner one is decided by the outer asset's `HiddenCDA_Classes`: leave `BP_CDA_Apparel_Socks_C` out of your skirt and the stockings show through.
- Clearing either underwear slot brings the default underwear back.
- Layers are separate meshes; avoid z-fighting in the model by making outer layers slightly larger. There is no render-order switch.
- One garment per layer (two pairs of stockings cannot be stacked).
- If an asset's class does not match its slot, the garment cannot be taken off again. With `-ModConsole`, run `Mod.CheckApparel [ModId]` to check the apparel rows of your mod's JSON: rows whose class does not match, rows missing a male/female asset, assets that fail to load.
- Since 2026-11 the `ArmorType` written in a mod apparel row takes effect (it used to be dropped and inherited from `TemplateID`); leave it out to keep the template's slot. When the slot differs from the template's, the male/female appearance assets are not inherited from the template: only the ones you write are used (female-only items show nothing on male characters in that layer).
- Layer selection in the sect apparel UI comes later; until then dress layers with the functions in this section.

**Garment dyeing** (added 2026-11-20). To let players use **Dye & Trim** in the character creator or sect apparel screen, register one row per mesh. In JSON, set `ConfigType` to `CreatorGarmentDye` and `StructName` to `/Script/EastRimWorld.CreatorGarmentDyeRow`. List the dyeable slots in `MaterialSlots` and assign a dye zone to each mask channel you use. To dye a whole slot one color, define only the R zone and omit `Mask`.

- Existing garments need no changes. For a material instance of `M_BuLiao` or `M_Build`, set `Parent` to `BuLiao` or `Build`, respectively. Leave `DyeMaterial` empty for dyeing alone. Keep the default `Masked` blend mode. `Opaque` also works.
- **Translucent dyeing** requires both a game build and an SDK that support `Parent = Translucent`. Create an instance of `Content/Configs/CharacterCreator/Ext/Materials/M_GarmentDye_Translucent` in your mod and assign it to the sheer fabric slot. Set `BaseColorTexture` to your fabric texture. Its alpha multiplied by `Opacity` (default 0.5) controls opacity. Dyeing changes only RGB. Changing the blend mode of an ordinary material alone cannot enable dyeing. For older game builds, keep the original materials and configuration so your mod has no dependency on the new parent material.
- For multiple zones, specify the mask texture in the slot's `Mask` field. RGB defines the zones. Mask alpha controls dye strength. Use white in the alpha channel for full strength.
- Add the example below to the mesh's `MaterialSlots`, replace the slot name, and leave `DyeMaterial` empty. Translucent dye slots support a single color or separate RGB mask zones. They skip length trimming and pulling. Unlisted slots and other material families keep their existing behavior.
- Custom stockings follow the same rules. To preserve pulling and tearing effects, the game skips the entire mesh when the stocking interaction component manages it.

```json
{ "MaterialSlotName": "Sheer_Lace", "bDyeable": true, "Parent": "Translucent", "SlotIdR": "Trim", "DisplayNameKeyR": "CE_Dye_Trim", "RefLumR": 0.35 }
```

See [section 6.5 of the Sect Apparel Mod Guide](./SectApparelModGuide_CN.md) (Chinese) for fields, masks, and JSON examples.

**Hem and sleeve lengths**. Assign a compatible `DyeMaterial` to each slot to use automatic tiers. Register `CreatorGarmentLengths` with `/Script/EastRimWorld.CreatorGarmentLengthRow` to customize cuts. See the [trimming guide](./GarmentLengthsModGuide_EN.md).

**Garment parts** (2026-12-28). Register the mesh in `CreatorGarmentDye`, then add `CreatorGarmentParts` rows using `/Script/EastRimWorld.CreatorGarmentPartRow`. Each toggle controls one or more LOD 0 sections. You can leave `MaterialSlots` empty for visibility alone. See the [garment parts guide](./GarmentPartsModGuide_CN.md) (Chinese) for JSON and Lua examples.

### 4.10 Customization: body, face, hair, colors

> Added in November 2026; requires a game version that includes this API.

| API (`UE.UModLuaLibrary`) | Notes |
|---|---|
| `GetCharacterShapeParams(Character)` | → array of the adjustable body and face sliders; each item has `ID`, `DisplayName`, `Category`, `Value` (current value), `MinValue`, `MaxValue`, `DefaultValue` |
| `SetCharacterShapeParam(Character, ParamId, Value)` | Sets one slider; the value is clamped to the slider range; returns bool |
| `GetCharacterColorParams(Character)` | → array of the adjustable colors; each item has `ID`, `DisplayName`, `Color` (`FLinearColor`), `bHasValue` (whether the character's profile has this color; `Color` is white when it does not) |
| `SetCharacterColorParam(Character, ParamId, Color)` | Sets one color; returns bool |
| `GetCharacterColorParamHDR(Character, ParamId)` | → `ok, hdr`: the color picker's HDR value stored for this color (`FModHDRColor`: `H` hue, `S` saturation, `V` value, `A` alpha, `Intensity`, matching the plugin's `F_HDR_Color` field by field), without converting through a linear color. New in 2026-12 (in testing, same below) |
| `SetCharacterColorParamHDR(Character, ParamId, Hdr)` | Writes the HDR value directly, bit-identical to what the official color picker writes; returns bool |
| `HDRColorToLinearColor(WorldContext, Hdr)` / `LinearColorToHDRColor(WorldContext, Color)` | Converts between HDR values and linear colors with the plugin's own functions (same as the official swatches). Pass `self.ModInfo` as `WorldContext` |
| `GetHairstyleSlots(WorldContext)` | → array of hairstyle slots with `ID`, `DisplayName`, `bAllowEmpty`; currently `Head` (hair) and `Beard` (may be empty). Pass `self.ModInfo` as `WorldContext` |
| `GetCharacterHairstyles(Character, SlotId)` | → `options, currentId`: hairstyles of this slot that fit the character's current anatomy (each with `HairstyleId`, `DisplayName`, `Icon`), plus the character's current hairstyle ID |
| `SetCharacterHairstyle(Character, SlotId, HairstyleId)` | Switches the hairstyle; `HairstyleId` comes from `GetCharacterHairstyles`; pass an empty string to remove the hairstyle of a slot that may be empty; returns bool |
| `ResetCharacterCustomization(Character)` | Undoes every customization change a mod made to this character (body, face, hair, colors, the switched body type, body parts and the chosen preset) and returns to the game's own look; also deletes the extended appearance (see "Extended appearance" below), whichever mod wrote it; returns bool |

```lua
local params = UE.UModLuaLibrary.GetCharacterShapeParams(Character)
for i = 1, params:Num() do
    local p = params[i]
    self:Log(string.format("%s %.3f [%.3f, %.3f]", tostring(p.ID), p.Value, p.MinValue, p.MaxValue))
end
UE.UModLuaLibrary.SetCharacterShapeParam(Character, "Body_Size", 0.8)
UE.UModLuaLibrary.SetCharacterColorParam(Character, "SkinTint", UE.FLinearColor(0.8, 0.6, 0.5, 1))
local options, currentId = UE.UModLuaLibrary.GetCharacterHairstyles(Character, "Head")
UE.UModLuaLibrary.SetCharacterHairstyle(Character, "Head", options[1].HairstyleId)
```

- The sliders and colors follow the official sect apparel UI, with the same ranges (see the table below). `Body_Size` (height) drives an animation blend parameter; `Body_Age` changes an animation blend parameter, a morph target and a skin parameter together, exactly like the official UI. Parameters that are not in the table are rejected.
- The sect leader and every character registered in the world can be edited. Stand-ins and other characters that use the sect leader's appearance follow the sect leader, so edit the sect leader instead. Temporary characters created for arenas, sparring or tests are rejected.
- The write functions (the Set functions) can only be called from a mod's Lua, because the game records which mod made the change.
- Changes apply to the character immediately, and the stand-in in the character editor map follows on the next frame. They are saved with the game and survive save/load, leaving and returning to a place, and sect battles.
- **Mod data is stored separately and never changes the game's own data**: a mod's changes are kept per character in a separate part of the save. When the mod that wrote them is disabled or removed, the character shows the game's own look and the mod's changes are kept unchanged; they come back after the mod is enabled again and the save is loaded. Players without your mod can load the save normally.
- Temporary copies of a character (arena fighters, prison break copies and so on) show the character's own look.
- You may call the setters every frame while a slider is dragged. "Cancel" is up to the mod: record the original values with the Get functions when your UI opens and write them back on cancel, or call `ResetCharacterCustomization` (it also deletes the extended appearance, including makeup and decals written by other mods).
- If a setter returns false, the character's look is restored to what it was before the call.

Slider `ParamId`s:

| ID | Name | Range | Notes |
|---|---|---|---|
| `Body_Size` | Height | 0.470 to 1.0 | animation blend parameter `size` |
| `Body_Age` | Age | 0 to 0.346 | animation blend `Age`, morph target `body_age` and skin parameter `Age` together |
| `Eyes_MorphTarget_Size` | Eye size | -1 to 1 | morph target `Eye_01` |
| `Eyes_MorphTarget_Depth` | Eye depth | -1 to 1 | morph target `Eye_02` |
| `Ear_MorphTarget_Morph01` | Ear length | -1 to 1 | morph target `Ear_01` |
| `Jaw_MorphTarget_Height` | Jaw height | -1 to 1 | morph target `Jaw_01` |
| `Mouth_MorphTarget_Depth` | Mouth depth | -1 to 1 | morph target `Mouth_01` |
| `Nose_MorphTarget_Height` | Nose height | -1 to 1 | morph target `Nose_01` |
| `Face_CheekBone` | Cheekbone | -1 to 1 | morph target `Sculpt_CheekBone` (from the new game character editor) |
| `Face_LipLower` | Lower lip | -1 to 1 | morph target `Sculpt_LipLower` (same) |
| `Face_NoseBridge` | Nose bridge | -1 to 1 | morph target `Sculpt_NoseBridge` (same) |
| `Face_BrowHeight`, `Face_BrowRidge`, `Face_EyeDistance`, `Face_EyeCant`, `Face_EyeLid`, `Face_CheekFull`, `Face_ChinDepth`, `Face_ChinLength`, `Face_JawAngle`, `Face_JawWidth`, `Face_LipUpper`, `Face_MouthWidth`, `Face_NoseTipHeight`, `Face_NoseTipDepth`, `Face_NoseWidth` | the other 15 face sliders of the new-game character creator | -1 to 1 | morph targets `Sculpt_<name>` (added 2026-11, in testing) |
| `EyeRoughness` | Eye shadow roughness | 0 to 1 | skin material parameter `Eye Roughness` |
| `LipsRoughness` | Lip gloss | 1.5 to 0.35 | skin material parameter `Lips Roughness` (the official slider runs from high to low) |

Color `ParamId`s: `SkinTint` (skin), `LipsTint` (lips), `TattooTint` (tattoo), `Eyes_IrisHueColor` (iris), `HDR_ColorPicker_Hair_Root` (hair, material parameter `TipColor`).

- The profile already stores colors as color picker HDR values. `SetCharacterColorParam` takes a linear color and converts it once, so it can differ slightly from the official swatches; use `Get/SetCharacterColorParamHDR` when your own color picker has to match the official one exactly.

**Hairstyles in a mod package** (new in 2026-12, in testing):

Mod packages are mounted at runtime, so their assets are not in the game's own asset registry and `GetCharacterHairstyles` cannot find your hairstyle data assets by class. Add a row to the hairstyle registration table with JSON and it is listed together with the official hairstyles (filtered by the character's current body type the same way; the name and icon come from the asset's own `DisplayName` and `Thumbnail`):

```json
{
  "StructName": "/Script/EastRimWorld.ModHairstyleRegistration",
  "Rows": {
    "MyMod_Hair_MyStyle": { "ID": "MyMod_Hair_MyStyle", "SlotId": "Head", "Hairstyle": "/Game/Mods/MyMod/Hair/CDA_Hair_MyStyle.CDA_Hair_MyStyle" }
  }
}
```

- In `DataTableConfigs` of `ModInfo.json`, set `ConfigType` to `CharacterHairstyles`. The row name is free (unique within your mod); `SlotId` is the hairstyle slot (`Head` or `Beard`); `Hairstyle` is your hairstyle data asset, whose class must be the slot's hairstyle class or a subclass. Rows that do not match or fail to load are skipped with a warning in the game log.
- After registering, pass the `HairstyleId` from the list (the full asset path) to `SetCharacterHairstyle`; you do not need to load the asset first.
- `SetCharacterHairstyle` only accepts hairstyles in the list. "Load the asset by path, then set it" used to work only because hairstyles loaded into memory are enumerated too; once nothing references the asset it is garbage-collected and disappears from the list again, so do not rely on it.

`Category` values are `Body`, `Ear`, `Eyes`, `Jaw`, `Mouth`, `Nose`, `Face`, `Skin`. The display names of `Jaw_MorphTarget_Height` and `Nose_MorphTarget_Height` are just "height" and need the category next to them; `EyeRoughness`, `LipsRoughness`, `LipsTint` and `TattooTint` have no proper names in the official UI either. Match on `ID`.

#### Body types and body parts (ears, tails, ...)

> Added 2026-11, in testing.

| API (`UE.UModLuaLibrary`) | Notes |
|---|---|
| `GetCharacterBodyTypeId(Character)` | → the character's body type (a `CharacterAnatomyProfiles` row name such as `ERWFemaleAdult`) |
| `GetCharacterBodyTypes(Character)` | → switchable body types (`ID`, `DisplayName`, `Icon`, `bCurrent`): rows of the `CharacterBodyTypes` table with the character's gender and race |
| `SetCharacterBodyType(Character, BodyTypeId)` | Switches only the body type; slider values, hair, colors and apparel stay; returns bool |
| `GetCharacterBodyPartSlots(Character)` | → body part slots for the current body type (`ID`, `DisplayName`, `bAllowEmpty`) |
| `GetCharacterBodyPartOptions(Character, SlotId)` | → parts of a slot (`PartId`, `DisplayName`, `Icon`), filtered by the asset's body types |
| `GetCharacterBodyPart(Character, SlotId)` | → `worn, partId`; false when nothing is worn; `partId` is None when the worn asset is not in the table |
| `SetCharacterBodyPart(Character, SlotId, PartId)` | Changes the part; an empty string removes it (only for slots that allow empty); returns bool |

- The customizer's own "set anatomy" replaces the whole profile with that body's default (all face edits gone); this API only changes the body type in the profile. The head is matched by mesh in the target body type (the first head otherwise). Same gender and race only. Works for the sect master too.
- Add the body type itself to `CharacterAnatomyProfiles` as before (registered as human, using the game's humanoid skeleton), then register it in `CharacterBodyTypes` (`/Script/EastRimWorld.ModBodyTypeConfig`): row name = body type ID, `BaseAnatomy` = the official body type to match when listing hairstyles and parts (official hairstyles never list your body type), `DisplayName`, `Icon`. The official human body types are already registered. If the body type row disappears (the mod that added it is disabled), the character shows its original look.
- A body part slot is an appearance class: create a subclass of `BP_CDA_Apparel` in your own pak (e.g. `BP_CDA_Apparel_YaoEar`); each ear or tail is an asset of that class skinned to the game skeleton, with `Anatomies` listing the body types (empty = any). Equipment never touches these classes, so ears do not replace hats and tails do not replace trousers. The class must not be one used by any equipment slot.
- Slot table `CharacterBodyPartSlots` (`/Script/EastRimWorld.ModBodyPartSlotConfig`): `DisplayName`, `CDAClass` (full class path ending in `_C`), `bAllowEmpty`, `BodyTypeIds` (empty = all, official human body types included), `HiddenWhenApparel` (apparel slots that hide this part, see the next section; added 2026-11). Part table `CharacterBodyParts` (`/Script/EastRimWorld.ModBodyPartConfig`): `SlotId`, `CDA`, `DisplayName`, `Icon`.
- Parts follow the body pose; bones the body skeleton does not have (tail bones) stay in the bind pose.
- Body types and parts are stored in the mod data area like other customization edits: saved with the game, hidden while the mod is disabled, restored when it is enabled again, undone by `ResetCharacterCustomization`. Write functions must be called from a mod's Lua.

#### Body part colors, hiding under apparel, bone names, gender, head ID

> Added 2026-11, in testing.

| API (`UE.UModLuaLibrary`) | Notes |
|---|---|
| `SetCharacterBodyPartColor(Character, SlotId, ParamName, Color)` | Sets a color parameter on the part the slot holds: `ParamName` is a vector parameter of the part's material, applied to every material slot of the part; false when the slot holds nothing |
| `GetCharacterBodyPartColor(Character, SlotId, ParamName)` | → `ok, color`; `ok` is false when the slot holds nothing or the parameter was never set (the material's own default cannot be read) |
| `GetCharacterBoneNames(Character)` | → every bone name of the character's body mesh (for skinning and attaching parts) |
| `GetCharacterGender(Character)` | → `0` male, `1` female, `-1` for an invalid or not yet initialized character. Read only |
| `GetCharacterHeadId(Character)` | → the character's head ID (the head mesh asset name, e.g. `Woman_MX_head01+`), the key of the face point mapping below; None when it cannot be read |

```lua
local L = UE.UModLuaLibrary
L.SetCharacterBodyPart(Character, "Nail_Hand", "MyMod_Nail_Almond")
L.SetCharacterBodyPartColor(Character, "Nail_Hand", "NailColor", UE.FLinearColor(0.60, 0.05, 0.04, 1))
local ok, color = L.GetCharacterBodyPartColor(Character, "Nail_Hand", "NailColor")
if L.GetCharacterGender(Character) == 1 then
    -- list the female-only styles
end
```

- **Part colors** are kept in the customizer's per-item apparel profile and re-applied whenever it rebuilds the look. Like other customization edits they go to the mod data area, are saved with the game, are undone by `ResetCharacterCustomization`, and have no effect while the mod is disabled.
- Changing the part (another part in the same slot) carries the colors over; they work if the new part's material has parameters of the same names. Removing the part and wearing it again does not keep them.
- Body part slots only. Recolor official clothes through the garment dye registration `CreatorGarmentDye` (Sect Apparel Mod Guide 6.5); skin and hair through `SetCharacterColorParam`.
- No per-material-slot targeting and no scalar parameters: the customizer applies parameters to the whole item. Use different parameter names in different materials to color them separately; for a scalar (gloss, say), read one channel of a color parameter in the material.
- Material requirements: the part uses material instances, and the color is a Vector Parameter named exactly `ParamName`.
- **Hiding under apparel**: list apparel slots in `HiddenWhenApparel` of the slot table (JSON: `["Shoes"]`). While any of them shows an item with a mesh, the part is hidden — toenails would list `Shoes`.
  - Judged from what the character actually wears: sect uniforms and personal fashion layered on top count; a "barefoot" shoes entry without a mesh does not.
  - Re-judged automatically (within 0.2 s) after dressing, undressing, job changes and uniform changes, so you do not need to track the dressing order yourself. Only the part's own meshes are hidden.
  - Parts are recognized by mesh asset: give each part its own mesh asset, not one shared with another part or with apparel.
  - Notes on which slots to list:
    - Official tops cover the `Accessory` slot (see 4.9); a covered accessory still counts as worn.
    - Clearing `Underwear` or `UpperUnderwear` brings back the default underwear (which has a mesh; males have no default upper underwear), so a part listing these slots will usually stay hidden.
    - `Eyes` shows no apparel and never triggers. There is no wearable glove slot either; `EArmorType.Bracer` is obsolete, do not use it.
- **Bone names** come from the game's humanoid skeleton; skin and attach parts with these names. Do not hard-code the count.
- **Gender** is the same value apparel uses to pick male or female assets. It cannot be changed: clothes, body types, heads and hairstyles are all split by gender, so changing it would mean rebuilding the character.

#### Face point mapping data

> Added 2026-11. Data file: `BlueprintAPI_ModAuthors/Examples/FacePointMapping.json` (the folder of this guide).

The official "drag a point on the face" editor in the new-game character creator has no morphs of its own: it solves each drag into face slider values with coefficients measured per head, and the result lives in those slider values. `FacePointMapping.json` holds the same data; together with `SetCharacterShapeParam` you can build a point editor close to the official one.

- Keys of `Heads` are head IDs (the return value of `GetCharacterHeadId`): 11 heads with 18 points each. Use each head's own `Sliders` list: 10 heads have 23 sliders, `woman_head_AG04` has 18 (it lacks the 5 older eye, jaw, mouth and nose morphs); do not index by a fixed position. `ParamId` is the slider ID of `GetCharacterShapeParams`; every slider used is open to mods.
- A head ID that `GetCharacterHeadId` returns but `Heads` does not contain has no face point data: that head does not support point editing.
- Positions and offsets are in cm, head mesh component space, reference pose. `AxisLateral` is the character's left (H, left/right or width), `AxisUp` is up (V), `AxisForward` is where the face points (D, front/back).
- Point position = `RefPosition` + for each column `(slider value − Default) × offset`, with `DeltaPerUnitPos` when the value is ≥ `Default` and `DeltaPerUnitNeg` otherwise.
- World position of a point = current world transform of the head bone (`HeadBone`, i.e. `head`) × inverse of `HeadBoneRef` × point position. `HeadBoneRef` is that bone's reference-pose transform in component space (`Rotation` is a quaternion X, Y, Z, W); read the bone's current world transform by name from the character's skeletal mesh.
- Columns with `Solve` true are the sliders the official editor changes when the point is dragged; `Solve` false columns are only used to compute the point's current position (sliders of other regions also move it).
- `Axes` lists the directions the point can be dragged on this head. Keep slider values within `max(Min, SafeMin)` ~ `min(Max, SafeMax)`.
- Slider `Side`: 1 = affects the character's left side only, -1 = right only, 0 = both; slider `Mirror` is the slider of the other side. Point `Side`: 1 = point on the character's left, -1 = right, 0 = middle; point `Mirror` is the point on the other side.
- What the current data holds: every slider affects both sides (`Side` 0, no mirror slider) and every point has `SideIndependent` false, so there is no one-side editing; each column has the same coefficients in both directions; `SafeMin` / `SafeMax` equal the full slider range. The fields are kept for finer data later.
- The official solver works in screen space: each column is projected to the screen, the drag target is projected onto the axes this view allows, then all `Solve` columns are solved together with bounded damped least squares. Damping = 0.02 × the mean squared screen offset of the `Solve` columns; the regularization pulls sliders toward their values when the mouse was pressed. A simpler approach: move only the `Solve` slider with the largest offset along the drag direction, in proportion.

#### Body tattoos

Register patterns with `CreatorBodyTattoos`. Check the skin with `IsBodyTattooSupported` and list compatible defaults with `GetBodyTattooPatterns`. Manage one tattoo per character with `GetCharacterBodyTattoo`, `SetCharacterBodyTattoo` and `ClearCharacterBodyTattoo`. See the [body tattoo guide](./BodyTattooModGuide_EN.md) for texture setup, UV transforms and examples.

#### Extended appearance: makeup, huadian / mianye decals, brows and lashes, irises

> Added 2026-11, in testing. A complete example is in [`Examples/ExtLookExample`](ExtLookExample/README.md).

Every character can carry one mod-written "extended appearance override": skin makeup layers, huadian / mianye (forehead / cheek) decals, brows, lashes, eyes (irises), body tattoos and garments. It lives in the mod data area and is saved with the game.

Priority is **mod > sect-branch uniform look > the character's own look**:
- The uniform look is an official sect apparel feature; it applies once released.
- "The character's own look" is what the player made for the sect leader in the new-game character creator.

| API (`UE.UModLuaLibrary`) | Notes |
|---|---|
| `GetCharacterMakeupLayers(Character)` | → skin makeup layer IDs this head supports (`Lips`, `Eyeshadow`, `Blush`); empty when the head does not support makeup |
| `GetCharacterMakeupLayer(Character, LayerId)` | → `ok, color, opacity, source`: the effective color (linear), opacity (0 = no such layer) and source; `ok` is false when no source sets this layer |
| `SetCharacterMakeupLayer(Character, LayerId, Color, Opacity)` | Sets color and opacity 0~1; opacity 0 removes the layer (also removes makeup from the leader's own look or the uniform look); returns bool |
| `ClearCharacterMakeupLayer(Character, LayerId)` | Drops the mod's setting for this layer so it falls back to the lower-priority source; returns bool |
| `GetDecalSlots()` | → decal slots: `Huadian` (forehead ornament) and `Mianye` (cheek ornament) |
| `GetDecalPatterns(WorldContext, SlotId)` | → patterns of the slot, including rows added by mods; each has `PatternId`, `SlotId`, `DefaultAnchorId`, `DefaultColor` (linear), `DefaultSizeCm`, `DefaultGold`, `DefaultOpacity`, `DefaultRotationDegrees`, `MaterialOverride`, `bPairedLR`, `bFromMod`. Pass a character or `self.ModInfo` as `WorldContext`, not nil |
| `GetFaceAnchors()` | → the 9 anchor IDs: `Forehead`, `BrowCenter`, `TempleL`, `TempleR`, `DimpleL`, `DimpleR`, `LipCornerL`, `LipCornerR`, `Chin` (L / R = the character's own left / right) |
| `GetCharacterFaceAnchors(Character)` | → anchors that have a position on this character's head |
| `GetDecalParamRanges(WorldContext)` | → `SizeMinCm` / `SizeMaxCm` (0.2 / 20, what the game accepts), `SuggestedSizeMinCm` / `SuggestedSizeMaxCm` (0.6 / 4, the official UI's range), `OffsetRangeCm` (max offset, currently 2). Same `WorldContext` rule as above |
| `GetCharacterDecal(Character, SlotId)` | → `ok, state, source` (`FModDecalState`, fields below); when a mod removed the slot, `ok` is true and `PatternId` is None |
| `SetCharacterDecal(Character, SlotId, State)` | Sets the decal; `State.PatternId` = None removes the slot; returns bool |
| `ClearCharacterDecal(Character, SlotId)` | Drops the mod's setting for the slot; returns bool |
| `GetBrowLashStyles(Character, Kind)` | → brow (`Kind` = `"Brow"`) / lash (`"Lash"`) styles bound to this head |
| `GetCharacterBrowLash(Character, Kind)` | → `ok, state, source` (`FModBrowLashState`) |
| `SetCharacterBrowLash(Character, Kind, State)` | Sets brows / lashes; what `State.StyleId` = None means is below; returns bool |
| `ClearCharacterBrowLash(Character, Kind)` | Drops the mod's setting for brows / lashes; returns bool |
| `GetIrisPresets(Character)` | → iris style IDs; empty when the head does not support eye changes |
| `GetCharacterEyes(Character)` | → `ok, state, source` (`FModEyesState`) |
| `SetCharacterEyes(Character, State)` | Sets iris styles and iris tint; returns bool |
| `ClearCharacterEyes(Character)` | Drops the mod's setting for the eyes; returns bool |
| `ResetCharacterExtAppearance(Character)` | Deletes all of the character's mod extended appearance, whichever mod wrote it and whether or not that mod is enabled (`ResetCharacterCustomization` deletes it too); returns bool |

`source` (`EModExtSource`, a number in Lua): `0` none, `1` the character's own look, `2` uniform look, `3` mod.

| Struct | Fields |
|---|---|
| `FModDecalState` | `PatternId`; `AnchorId` (None = the pattern's default anchor); `bUseDefaultColor` (default true); `Color` (linear 0~1); `Opacity` (0~1, default 1); `SizeCm` (≤0 = the pattern's default size); `OffsetCm` (`FVector2D`, positive X toward the character's own left, positive Y up; the paired side is mirrored left/right); `AngleDegrees`; `Gold` (0~1, <0 = the pattern's default) |
| `FModBrowLashState` | `StyleId`; `ColorMode` (`EModHairColorMode`: `0` style default, `1` melanin / redness, `2` any color); `Color`; `Melanin`; `Redness`; `ShapeThickness` / `ShapeHeight` / `ShapeSpacing` / `ShapeTail` (brow shape -1~1, 0 = unchanged, brows only) |
| `FModEyesState` | `bIndependent` (false = both eyes use the left eye's settings); `LeftPresetId` (None = the head's original eye); `bLeftTint`; `LeftTint`; `RightPresetId`; `bRightTint`; `RightTint` |

```lua
local L = UE.UModLuaLibrary
-- lip color
if L.GetCharacterMakeupLayers(Character):Contains("Lips") then
    L.SetCharacterMakeupLayer(Character, "Lips", UE.FLinearColor(0.55, 0.05, 0.08, 1), 0.8)
end
-- huadian: pattern's default anchor and color; pass opacity and angle yourself
local pats = L.GetDecalPatterns(Character, "Huadian")
if pats:Num() > 0 then
    local p = pats[1]
    local s = UE.FModDecalState()
    s.PatternId = p.PatternId
    s.bUseDefaultColor = true
    s.Opacity = p.DefaultOpacity
    s.AngleDegrees = p.DefaultRotationDegrees
    L.SetCharacterDecal(Character, "Huadian", s)
end
-- read back: effective value and source
local ok, state, source = L.GetCharacterDecal(Character, "Huadian")
```

**Who can be changed, and where it shows**
- The same characters as the customization API: the sect leader and characters registered in the world. Stand-ins that use the leader's appearance follow the leader. Read functions run the same check and log an error for stand-ins and temporary characters.
- Write functions can only be called from a mod's Lua; `ResetCharacterExtAppearance` can be called from anywhere. Changes are saved with the game. When many characters change at once they are applied in batches, and textures and other assets load asynchronously, so changes usually show within a few frames to a second or two.
- Not shown:
  - on combat forms in battles such as sect wars;
  - on temporary copies (ordinary disciples' stand-ins, sect arena, prison breaks and the like), which show the character's own look.
- Which heads support what:
  - character-creator heads (the leader, and disciples using creator models) support everything;
  - most NPC heads only support decals;
  - writing an item the head does not support logs an error and returns false. Check with the list functions above first.
- Failure reasons go to your mod log. The same error is logged at most once per 5 seconds, so calling over a batch of characters will not flood the log. Filtering the characters yourself is still better; for example, only set makeup when `GetCharacterMakeupLayers` is not empty.

**Ownership**
- A character's mod extended appearance has a single owner: the mod that wrote it last. This is tracked separately from the owner of customization edits.
- When another mod writes to the same character, the whole override becomes that mod's. The `Clear` functions also count as writes and change the owner.
- Writing the same values again is not a write: it does not change the owner and still returns true.
- If the owning mod is disabled or removed, none of the character's mod extended appearance applies. It stays in the save and comes back when the mod is enabled again, except in these cases, where the old override is replaced or deleted for good:
  - another mod wrote to the character while the owner was disabled;
  - `ResetCharacterExtAppearance` or `ResetCharacterCustomization` was called.
- Enabling or disabling a mod mid-game refreshes the characters on the map right away.

**Values**
- Colors are linear, components 0~1; opacity 0~1. Values out of range are clamped. Non-finite numbers (NaN, infinity) are rejected.
- Decals:
  - size 0.2~20 cm;
  - offset at most `OffsetRangeCm` in each direction;
  - angle wrapped to [-180, 180);
  - gold 0~1, rendered as gold at ≥0.5.

**Decals**
- `AnchorId` must be one of `GetCharacterFaceAnchors`. Leave it empty to use the pattern's default anchor, which must also exist on the head, or the call is rejected.
- Material look: `MaterialOverride` = None means the row does not override it. Some official patterns then have a fixed jade or gold look, and the rest are decided by the gold amount. For patterns with a fixed look and patterns with an override, the material type does not change with the gold amount; leave their gold at the default.
- Paired patterns (`bPairedLR`, such as mianye and xiehong) placed on a left/right anchor are mirrored onto the other side automatically.
- Opacity and angle are not taken from the pattern defaults (`DefaultOpacity`, `DefaultRotationDegrees`) automatically; pass them yourself.
- Gold patterns: a color within 0.01 of the pattern's default counts as no color chosen and shows the uniform gold. When no color is chosen, the color read back is the pattern table's default color, not the gold shown on screen.
- Read-backs return effective values: size, gold and anchor are concrete even when the pattern defaults are in use. Writing a read-back state back unchanged counts as a write, changes the owner, and turns those values into explicit ones. It looks the same, but later changes to the pattern table's defaults no longer apply.

**Brows and lashes**
- For brows, `StyleId` = None removes them. On the sect leader that means no brows at all, like picking "none" in the creator; on disciples the brows painted on the skin show again.
- For lashes, `StyleId` = None restores the head's original lashes; the character is never left without lashes.
- Color modes:
  - `0` style default: the same setting as "follow hair color" in the creator; disciples have no hair color to follow, so they show the style's default color.
  - `1` uses `Melanin` / `Redness` (0~1).
  - `2` any color (`Color`; approximated with melanin / redness when the groom material has no tint channel).
- Lashes only support `0` style default; other modes are rejected, because a head's own lashes keep their color when the style changes and the creator has no lash color either.
- Brow shape: thickness and height work for every brow style; spacing and tail only work for brow styles with separate left and right halves and have no effect on the others.
- Setting only lashes keeps the brows painted on the skin.

**Eyes**
- The eye settings replace the eyes as a whole, and anything left empty does not inherit from lower-priority sources:
  - `LeftPresetId` / `RightPresetId` = None means the head's original eye, not the style the player chose for the leader in the creator;
  - without `bLeftTint` / `bRightTint` there is no tint, and the lower-priority tint is not kept either.
- To change only part of it, read it with `GetCharacterEyes`, edit, then write it back.
- `LeftTint` / `RightTint` multiply the iris texture.
- Iris size and pupil size are not exposed.

**Adding pattern and anchor rows** (`ConfigType`s in section 5)
- Both tables **only accept new rows**. These rows are skipped at merge time, with the reason written to your mod log:
  - rows named like an official row or another mod's row;
  - pattern rows with an invalid ID (letters, digits, `_` and `-` only, at most 128 characters) or no `Pattern` texture;
  - anchor rows with an empty `HeadMesh`, or for a head that is already registered.
- A wrong `StructName` skips the whole table.
- When your mod is enabled again in the same session, its own earlier rows get the same message; they are still there and work. Editing the JSON and re-enabling in the same session does not update the rows; reload a save.
- Pattern rows (`FCreatorFacePatternRow` in the SDK):
  - `Pattern` is required: transparent background, white pattern; the game tints it. Import it with default compression, sRGB on, with alpha.
  - **Do not name the texture asset `T_FaceDecal_<official pattern ID>`**, or it picks up that official pattern's material look and normal map.
  - `NormalTexture` is optional; import it as a normal map. It is flat when empty.
  - `bOverrideMaterial` + `MaterialOverride` are optional and choose the cinnabar / jade / gold look; set them when you need a specific look.
  - The game does not read `DisplayNameKey` or `Thumbnail`; show pattern names in your own UI with your own text.
- Mod patterns **do not appear in the official creator or the sect apparel UI**; they are only usable through the functions above. After the mod is disabled and a save is reloaded, decals that use its patterns quietly disappear, without errors.
- Anchor rows (`FCreatorFaceAnchorRow`):
  - The game already registers its 11 character-creator heads, so mods can only add rows for NPC heads or their own heads.
  - `HeadMesh` is required. `AttachBone` is the bone the decal follows (default `head`); use a bone that exists in the head's skeleton, otherwise the decal is attached to the head component and does not follow a bone.
  - Each `Anchors` item is `Anchor`, `Location`, `Normal`, in cm, in the head mesh's reference-pose component space. You may register only some anchors; the others are not available on that head. A row with an empty `Anchors` counts as not registered.
- Heads without a row get estimated anchors: from the eyeball bones; without eyeball bones, from a fixed offset to the `head` bone; without a `head` bone, decals are not supported. Estimated positions are approximate; register an anchor row for precise placement.

JSON for a pattern row and an anchor row:

```json
{
  "StructName": "/Script/EastRimWorld.CreatorFacePatternRow",
  "Rows": {
    "MyMod_LotusGold": {
      "Slot": "Huadian",
      "Pattern": "/Game/Mods/MyMod/Decals/T_MyMod_Lotus.T_MyMod_Lotus",
      "Anchor": "BrowCenter",
      "DefaultColor": { "R": 200, "G": 30, "B": 40, "A": 255 },
      "DefaultSizeCm": 1.2,
      "RotationDegrees": 0,
      "Gold": 0.8,
      "DefaultOpacity": 1,
      "bOverrideMaterial": true,
      "MaterialOverride": "Gold"
    }
  }
}
```

```json
{
  "StructName": "/Script/EastRimWorld.CreatorFaceAnchorRow",
  "Rows": {
    "MyMod_MyHead": {
      "HeadMesh": "/Game/Mods/MyMod/Heads/SK_MyHead.SK_MyHead",
      "AttachBone": "head",
      "Anchors": [
        { "Anchor": "Forehead", "Location": { "X": 0, "Y": 11.3, "Z": 173.0 }, "Normal": { "X": 0, "Y": 0.97, "Z": 0.25 } },
        { "Anchor": "BrowCenter", "Location": { "X": 0, "Y": 12.0, "Z": 170.2 }, "Normal": { "X": 0, "Y": 1, "Z": 0.08 } }
      ]
    }
  }
}
```

#### Garment dye, length and parts

> New in 2026-12, in testing.

The three things on the "Dye & Trim" page of the official character creator and sect apparel UI: the color of each dye zone, the hem / sleeve length tier, and part toggles. They are stored in the same place as the extended appearance above: per character in the mod data section, saved with the game, back to normal when the writing mod is disabled, and undone by `ResetCharacterExtAppearance` and `ResetCharacterCustomization`.

| API (`UE.UModLuaLibrary`) | Description |
|---|---|
| `GetCharacterGarments(Character)` | → garments the character is wearing that are registered in the dye table, each with `GarmentId` (= the row name of the dye table `CreatorGarmentDye`), `EquipSlotId` (the creator's equip slot), `DisplayName`, `bCanDye`, `bCanCut` |
| `GetGarmentDyeSlots(Character, GarmentId)` | → dye zones, each with `SlotId`, `DisplayName`, `DefaultColor`, `bLocked` (locked by the dye table, cannot be changed), `bAvailable` (worn and this zone can be recolored) |
| `GetCharacterGarmentDye(Character, GarmentId, SlotId)` | → `ok, color, source`: the effective color (linear) and its source; `ok` is false for the garment's original color |
| `SetCharacterGarmentDye(Character, GarmentId, SlotId, Color)` | Sets the color (linear 0–1; alpha is ignored); returns bool |
| `ClearCharacterGarmentDye(Character, GarmentId, SlotId)` | Removes the mod's change to this zone; returns bool |
| `GetGarmentLengthOptions(Character, GarmentId)` | → length tiers, each with `Axis` (`UE.ECEGarmentLengthAxis.Hem` / `Sleeve`), `TierId` (`None` original; hem `Calf` / `Knee`; sleeve `Mid` / `Short`), `DisplayName`, `bAvailable` (this tier can be cut on this garment; grey out the others). Empty when the garment is not worn |
| `GetCharacterGarmentLength(Character, GarmentId, Axis)` | → `ok, tierId, source`; `ok` is false when unchanged (original length) |
| `SetCharacterGarmentLength(Character, GarmentId, Axis, TierId)` | Sets the length tier, `""` for the original length; only tiers listed as `bAvailable`; returns bool |
| `GetGarmentParts(Character, GarmentId)` | → parts, each with `PartId`, `DisplayName`, `bDefaultEnabled` |
| `GetCharacterGarmentPart(Character, GarmentId, PartId)` | → `ok, enabled, source`; `ok` is false when unchanged (show `bDefaultEnabled`) |
| `SetCharacterGarmentPart(Character, GarmentId, PartId, bEnabled)` | Turns a part on or off; returns bool |
| `ClearCharacterGarment(Character, GarmentId)` | Removes all of the mod's changes to this garment (dye, length, parts); returns bool |

```lua
local L = UE.UModLuaLibrary
local garments = L.GetCharacterGarments(Character)
for i = 1, garments:Num() do
    local g = garments[i]
    if g.bCanDye then
        local slots = L.GetGarmentDyeSlots(Character, g.GarmentId)
        if slots:Num() > 0 and slots[1].bAvailable then
            L.SetCharacterGarmentDye(Character, g.GarmentId, slots[1].SlotId, UE.FLinearColor(0.6, 0.1, 0.1, 1))
        end
    end
end
L.SetCharacterGarmentLength(Character, garmentId, UE.ECEGarmentLengthAxis.Hem, "Knee")
```

- Changes are stored per garment, not per equip slot: they apply to "this garment", stay when it is taken off and put on again, and do not show while it is not worn.
- Only what you set is stored: zones, length axes and parts you did not set follow the lower layer (the dye and length set by the sect uniform). What you set on a garment takes priority over the sect uniform.
- Length can only be set while the garment is worn (tiers are measured from the mesh on the character); dye and parts can be set while it is not worn and apply when it is put on.
- Parts only expose the on/off toggle; the length that official parts carry is not exposed, and a lower layer's setting is kept. The official surface presets are not exposed.
- Register the garment in `CreatorGarmentDye` first (see “Garment dyeing” in 4.9). Check `bAvailable` for each tier. A garment can have `bCanCut=true` just because it has parts or original length options. Set `DyeMaterial` on each trimmable slot and optionally add a [CreatorGarmentLengths row](./GarmentLengthsModGuide_EN.md). Garments with only `Translucent` dye slots have no length tiers.
- `source` in the getters is the same as for the extended appearance: `Mod`, `Uniform` (sect uniform), `Self` (set by the protagonist), `None`.
- After calling these write functions on the studio's target disciple, the stand-in updates too.

#### Ground truth of the new-game character creator (reference)

- `GetCharacterShapeParams` currently returns 28 sliders in configuration order; more may be added later, so match on `ID`, not on position: `Body_Age`, `Body_Size`, `Ear_MorphTarget_Morph01`, `EyeRoughness`, `Eyes_MorphTarget_Depth`, `Eyes_MorphTarget_Size`, `Jaw_MorphTarget_Height`, `LipsRoughness`, `Mouth_MorphTarget_Depth`, `Nose_MorphTarget_Height`, `Face_CheekBone`, `Face_LipLower`, `Face_NoseBridge`, `Face_BrowHeight`, `Face_BrowRidge`, `Face_CheekFull`, `Face_ChinDepth`, `Face_ChinLength`, `Face_EyeCant`, `Face_EyeDistance`, `Face_EyeLid`, `Face_JawAngle`, `Face_JawWidth`, `Face_LipUpper`, `Face_MouthWidth`, `Face_NoseTipDepth`, `Face_NoseTipHeight`, `Face_NoseWidth`.
- Their Chinese `DisplayName`s in that order: 年龄 (age), 身高 (height), 长度 (length), Eye Shadow Roughness (English placeholder), 凹陷 (depth), 大小 (size), 高度 (height), Lip Gloss (English placeholder), 凹陷, 高度, 颧骨 (cheekbone), 下唇 (lower lip), 鼻梁 (nose bridge), 眉高 (brow height), 眉骨 (brow ridge), 饱满 (fullness), 前后 (front/back), 长短 (length), 眼角 (eye corner), 眼距 (eye distance), 眼皮 (eyelid), 颌角 (jaw angle), 腮宽 (jaw width), 上唇 (upper lip), 嘴宽 (mouth width), 鼻翘 (nose tip tilt), 鼻尖 (nose tip), 鼻翼 (nose wings). The short ones (length, depth, size, height, fullness, front/back, long/short) do not say where they apply; show them by `ID` with the names of the 4.10 slider table instead (e.g. `Face_CheekFull` cheek fullness, `Face_ChinDepth` chin front/back, `Face_ChinLength` chin length, `Eyes_MorphTarget_Depth` eye depth).
- The new-game creator has three skin makeup layers (since 2026-11 the makeup made for the sect leader is saved and shows in game), intensity 0~1 each: `Lips` (material parameters `Creator Makeup Lips Color` / `Creator Makeup Lips Intensity`, default intensity 0.6), `Eyeshadow` (`Creator Makeup Eyes Color` / `Creator Makeup Eyes Intensity`, 0.5) and `Blush` (`Creator Makeup Blush Color` / `Creator Makeup Blush Intensity`, 0.4). They are not the color picker's `LipsTint`; mods read and write them with the makeup functions of the "Extended appearance" section above.
- The huadian (forehead ornament) color is not `TattooTint`: huadian is a decal and its color lives on the decal's own material (mods use `SetCharacterDecal`).

### 4.11 Portraits

> Added in November 2026; requires a game version that includes this API.

| API (`UE.UModLuaLibrary`) | Notes |
|---|---|
| `GetCharacterAvatarConfigId(Character)` | → the portrait row in effect: the one a mod set first, otherwise the character's own portrait config; None when neither exists |
| `SetCharacterAvatarConfigId(Character, AvatarConfigId)` | Assigns a row of the portrait table (`CharacterAvatarConfig`) to the character; returns bool |
| `ResetCharacterAvatar(Character)` | Removes the portrait a mod assigned; returns bool |

- Add new portraits as rows of the portrait table through JSON: `ConfigType` is `CharacterAvatarConfig` and `StructName` is `/Script/EastRimWorld.CharacterAvatarConfig`. The five images of a row are soft references, so write full asset paths: `Avatar` (head icon), `HalfAvatar` (half-body portrait), `HalfUIAvatar` (half-body portrait for UI), `HalfTourAvatar` (tournament half-body portrait), `SmallTourAvatar` (tournament small image).
- The sect leader and every character registered in the world can be assigned a portrait, with the same rules as 4.10. The assigned portrait is stored in the mod data area and does not change the character's own portrait config; when the mod that wrote it is disabled the character shows its own portrait again, including in the graveyard.
- UIs that are already open show the new portrait after they are closed and reopened.

### 4.12 A mod's own data (shared across saves)

> Added in November 2026; requires a game version that includes this API.

| API (`UE.UModLuaLibrary`) | Notes |
|---|---|
| `SetModData(Key, Value)` | Stores one entry and writes it to disk right away; returns bool |
| `GetModData(Key)` | → `ok, value`; `ok` is false when the entry does not exist |
| `RemoveModData(Key)` | Removes one entry and writes the file right away; returns bool |
| `GetModDataKeys()` | → all keys |

```lua
UE.UModLuaLibrary.SetModData("outfits", '{"list":["white","teal"]}')
local ok, text = UE.UModLuaLibrary.GetModData("outfits")
```

- Each mod has one file under `Saved/SaveGames/ModData/`. The data is shared across saves: it stays when the player switches saves or restarts the game. A mod can only read and write its own data.
- Keys and values are strings; the value format is up to you (JSON text is fine). Keys are case-insensitive and 1 to 128 characters long. A value may hold up to 1M characters, and one mod up to 16M characters and 65,536 entries in total; beyond that the call returns false and writes to the mod log.
- These functions can only be called from a mod's Lua. Data that should follow a particular save belongs in the 4.10 and 4.11 APIs or in the game's own save data, not here.

### 4.13 Per-save data and playthrough ID

> New in 2026-11 (in testing); requires a game version that includes it.

| API (`UE.UModLuaLibrary`) | Description |
|---|---|
| `SetSaveData(Key, Value)` | Write one entry in memory; it goes into the save the next time the game saves. Returns bool |
| `GetSaveData(Key)` | → `ok, value` |
| `RemoveSaveData(Key)` | Remove one entry. Returns bool |
| `GetSaveDataKeys()` | → all keys of this mod in the current save |
| `IsSaveDataReady()` | Whether the current save's data is ready |
| `GetPlaythroughId()` | Playthrough ID (GUID string); empty when not ready |

- The data travels with the save (one copy per save), and a mod can only read and write its own. When the mod is disabled the data stays in the save and comes back when it is re-enabled.
- Available from `OnNewGameStarted` / `OnLoadGameComplete`. At the top level of `Main.lua` or in `OnModLoaded` the data has not been read yet: Get returns false and Set fails with a log entry.
- If you load without saving after a write, the value goes back to what was saved. To write right before saving, listen to the synchronous `OnGameSaving` event.
- Keys are 1-128 characters, a value is at most 64K characters, and one mod has at most 1M characters and 4096 entries in total.
- Playthrough ID: generated for a new game and kept by save-as and autosaves. Saves from before 2026-11 get a fixed value derived from the current sect leader the first time they are loaded, written on the next save. Sect and leader SGUIDs are the same in every playthrough; use this ID to tell playthroughs apart.

### 4.14 Mod settings

> New in 2026-11 (in testing). The settings panel UI is still being made; until then players change settings with the console commands `Mod.Settings` and `Mod.Set`.

Declare them in `ModInfo.json`:

```json
"Settings": [
  { "Key": "Enabled", "Type": "bool", "Default": true, "NameKey": "MyMod_Setting_Enabled" },
  { "Key": "Speed", "Type": "int", "Default": 3, "Min": 1, "Max": 10, "Step": 1 },
  { "Key": "Mode", "Type": "enum", "Default": "Normal", "Options": ["Easy", "Normal", "Hard"] }
]
```

| Field | Description |
|---|---|
| `Key` | 1-64 characters, must not start with `__` |
| `Type` | `bool` / `int` / `float` / `enum` / `string` |
| `Default` | Default value; when omitted: false for bool, 0 for numbers, the first option for enum, empty for string |
| `Min` / `Max` / `Step` | Numeric range and panel step; out-of-range values are clamped |
| `Options` | Allowed values for enum |
| `NameKey` / `DescKey` | String table keys for the display name and description (used by the settings panel) |

| API (`UE.UModLuaLibrary`) | Description |
|---|---|
| `GetModSetting(Key)` | → `ok, value`: the current value as text (`true`/`false` for bool); the default when never changed |
| `SetModSetting(Key, Value)` | Validate against the declaration and save; broadcasts `OnModSettingChanged` when the value changes. Returns bool |
| `GetModSettings()` | → current values of all settings (key → text) |

- Values are kept across saves in this mod's data file (same as [4.12](#412-a-mods-own-data-shared-across-saves)); `SetModData` cannot write the keys used by settings.
- Console: `Mod.Settings [ModId]` lists declarations and values; `Mod.Set <ModId> <Key> <Value>` changes one.
- Invalid declarations (wrong type, enum without options, Key starting with `__`) are skipped with a log entry.

### 4.15 Storage

> New in 2026-11 (in testing).

**Safe transfer** (`UE.UModStorageLibrary`):

| API | Description |
|---|---|
| `GetAcceptableItemCount(Container, ItemId)` | How many the warehouse can take right now (space reserved by disciples hauling there counts as taken; 0 when the storage filter rejects the item, or the warehouse is keep-clear, prohibited or being relocated) |
| `TransferItems(From, To, ItemId, Count)` | Move items and return the number actually moved; the source is reduced only after the target has taken them, anything that does not fit stays in the source |

- The first version supports warehouse → warehouse and ground item pile → warehouse.
- Only unused items are moved: amounts reserved by disciples, equipment and books assigned to a disciple, and food left for prisoners are kept; equipment and books move as whole items.
- Do not use the game's internal transfer functions (such as `InventoryItemInstanceTransferToOtherManager`) to move items into warehouses: they reduce the source first and ignore whether the target took the items, so overflow is lost.

**Item home building** (`UE.UModStorageLibrary`):

| API | Description |
|---|---|
| `SetItemHomeBuilding(Warehouse, ItemId, bExclusive)` | Make the warehouse a home for the item. Returns bool |
| `ClearItemHomeBuilding(Warehouse, ItemId)` | Remove that rule. Returns bool |
| `GetItemHomeBuildings(nil, ItemId)` | → home warehouses of the item (active rules only) |
| `GetBuildingHomeItems(Warehouse)` | → item IDs this warehouse is home for |

- Exclusive (`bExclusive=true`): no other warehouse takes the item. Preferred: other warehouses do not take it while a home warehouse can; when all home warehouses are full the normal rules apply.
- Rules are saved with the game and disappear with the building; while the mod that wrote a rule is disabled the rule is ignored but kept.
- Items already stored elsewhere are not moved to the home warehouse. With an exclusive rule, if the home warehouse is keep-clear or its filter rejects the item, the item has nowhere to go.
- To order warehouses use `SetStoragePriority`; per-item scoring callbacks are not supported (haul planning never calls Lua).

**Storage events**: `OnContainerItemAdded` / `OnContainerItemRemoved` (see [4.2](#42-game-event-subscription-the-recommended-gameplay-hook)). Sent on the next frame as the net change per (container, item). `Reason` is `Haul`, `Pickup`, `Consume`, `Spoil`, `Demolish` (dropped when demolishing), `Mod` (`TransferItems`), `Other`, or `Mixed` when one frame has several reasons; `Total` is the current count of the item in that container. Backpacks and ground item piles send no events.

**Storage setters** (existing, Blueprint-callable):

| Function | On | Description |
|---|---|---|
| `SetStoragePriority(Priority)` | warehouse building (`AGOAP_ActorBase`) | Storage priority; use this instead of writing the `StoragePriority` property (that does not refresh hauling) |
| `AddNotPutInItemTag` / `SetNotPutInItemTag` / `RemoveNotPutInItemTag` | the warehouse's `InventoryManagerComponent` | Storage filter (item tags not to store) |
| `SetCanUseGridNum` / `GetCanUseGridNum` | same | Usable grid count |
| `AllSelectStorageTag` / `CancelAllSelectStorageTag` | warehouse building (`ABuildingActorBase`) | Select all / none in the filter |
| `SetCommonButtonState(KeepClear / ProhibitionUse, bState)` | building common buttons | Keep clear, prohibit use |
| `IsWarehouseFull`, `GetWarehouseState`, `CanPlaceItemInWarehouseByItemData`, `GetRegisteredWarehouses` | `UWarehouseManagerSubsystem` | Read-only queries |

Reservation functions such as `TryReserveWarehouseFromTransportPlans` are internal; do not call them.

### 4.16 AI: work priority and stuck plans

> New in 2026-11 (in testing).

| API (`UE.UModAILibrary`) | Description |
|---|---|
| `SetCharacterWorkPriority(Character, GoalId, Priority, bCreateIfMissing)` | Set a disciple's priority for one work goal. Returns bool; the reason for a failure is logged |
| `GetCharacterWorkPriority(Character, GoalId)` | → `ok, priority` |
| `IsCustomWorkPriorityEnabled()` | Whether the save uses custom work priorities |
| `ResetCharacterPlan(Character, bForgetUnreachable)` | Abort the disciple's current plan (reservations and claims are released, carried items are put down), then the disciple looks for work as usual. Returns bool |

- Priorities follow the work priority panel: 0 = do not do this work, other values are the game's configured levels (the failure log lists the valid values). Only work goals the disciple has are accepted. Priorities only affect work assignment when custom work priorities are enabled.
- The existing `UpdateGoalPriority` is unchanged (it does nothing when the goal is not in the table); use `SetCharacterWorkPriority` instead.
- `ResetCharacterPlan` only works on disciples of the player sect. It returns false while a saved plan is being restored, before the world finishes initializing, or while the current action is already ending; try again later. `bForgetUnreachable=true` also clears the trapped state and the "temporarily unreachable" records. It does not teleport; in a narrow corridor the disciple may pick the same target again.
- Listen to `OnCharacterTrapped` to react when a disciple is judged trapped.

### 4.17 GameplayTag safety

> New in 2026-11 (in testing).

| API (`UE.UModLuaLibrary`) | Description |
|---|---|
| `RequestGameplayTag(Name)` | → `ok, tag`: get a registered tag by name; false when not found, no error; `tag` is a copy |
| `IsValidGameplayTag(Tag)` | Whether the tag is registered (a hand-filled `TagName` that is not registered returns false) |
| `GetGameplayTagName(Tag)` | The tag name |

- In Lua keep only tag name strings and call `RequestGameplayTag` when you need the tag. Do not keep references to `FGameplayTag` structs, or to the arrays and maps holding them, across callbacks: using them after the owner is freed or the array grows crashes the game.
- If you hit a crash, please send us the call stack.

## 5. DataTable JSON override mechanics

JSON file format:

```json
{
  "StructName": "/Script/EastRimWorld.CommonBuff",
  "Rows": {
    "RowName (usually the ID)": { "ID": "...", "Field": "Value" }
  }
}
```

- **Existing row name** → modifies that row; **new row name** → adds a row.
- `bOverrideData=false` (merge, recommended): only fields you **explicitly set to a non-default value** apply; arrays/maps are **merged** into the original.
- `bOverrideData=true` (override): arrays/maps are **replaced wholesale**; scalars still only apply when non-default.
- Field names match loosely (spaces/underscores/case ignored); a normalization collision inside one struct logs a warning — trust the documented field names.
- Asset references use full paths: soft refs `"/Game/Path/Asset.Asset"`; hard refs `"Class'/Game/Path/Asset.Asset'"` are preloaded automatically.
- **Most reliable template**: export via the CreateModPlugin packaging window in the editor — it produces correct JSON and StructName.

`StructName` of the four build menu tables (data relations and caveats in [4.6](#46-build-menu-api)):

| ConfigType | StructName |
|---|---|
| `BuildListCategorizeConfig` | `/Script/CreateModPlugin.ModBuildListCategorizeStruct` |
| `BuildTabConfig` | `/Script/CreateModPlugin.ModBuildTabStruct` |
| `BuildingUI` | `/Script/CreateModPlugin.ModBuildUIData` |
| `BuildConfig` | `/Script/CreateModPlugin.ModBuildData` |

- A category's `Icon` is an array of soft references: the paths of the normal / hovered / pressed images, in that order. In older SDKs this field was a hard reference, and the game **silently skipped the icons** when merging because the types differ (new categories had no icon) — use the updated SDK. JSON exported by the old SDK stores the icons as path strings, which the new game still reads.
- `Sort` must be unique among categories, and among the sub-tabs of one category; do not change `Category` when overriding a vanilla building's `BuildingUI` row (see 4.6).
- JSON changes are applied when the mod loads and the menu reads the tables when you enter a place, so they take effect from the next place you enter.
- How to write variant rows (non-empty `VariantOf`): see "Building variants" in [4.6](#46-build-menu-api).
- In override mode, a field equal to the SDK default is skipped and keeps the template's value, so you **cannot set a field back to its default** (e.g. `Workload = 0`, an empty soft reference, a `None` name); top-level bools are the exception and are always written.
- Since November 2026, fields that are arrays of structs, such as the entrance grids `EntranceGridPoses` and animal death outputs, merge into the game tables through the SDK; they used to be skipped entirely.
  - In override mode only a **non-empty** array replaces the whole field; `[]` equals the default and keeps the template's entrances; empty groups in the source are skipped; a group containing only cells with row and column -1 loses those cells and is left as an empty group, so do not write that.
  - Merge mode only appends entrance groups.
  - Buildings already placed in a save keep their entrances.

The three character-creator tables (usage in the "Extended appearance" part of [4.10](#410-customization-body-face-hair-colors)):

| ConfigType | StructName |
|---|---|
| `CreatorBodyTattoos` (body tattoos) | `/Script/EastRimWorld.CreatorBodyTattooRow` |
| `CreatorFacePatterns` (huadian / mianye patterns) | `/Script/EastRimWorld.CreatorFacePatternRow` |
| `CreatorFaceAnchors` (face anchors) | `/Script/EastRimWorld.CreatorFaceAnchorRow` |

- These three tables **only accept new rows**; "existing row name → modify" above does not apply. Skipped rows and the reasons are written to the mod log.
- Removing table rows at runtime is not supported: do not call row-removal functions on the game's tables (`DataTableFunctionLibrary`'s row removal crashes the game in the editor and does not exist in release builds).

The hairstyle registration table (usage in "Hairstyles in a mod package" of [4.10](#410-customization-body-face-hair-colors)): `ConfigType` is `CharacterHairstyles`, `StructName` is `/Script/EastRimWorld.ModHairstyleRegistration`. The official table is empty; rows follow "row name not found → new row" above.

## 6. Sandbox restrictions (what mods cannot do)

- `io` / `os` / `require` / `loadfile` / `dofile` / `debug` are **unavailable**; use `SetModData` from [4.12](#412-a-mods-own-data-shared-across-saves) to persist your own data;
- only the single Lua file named by `MainLuaFile` is loaded — inline everything;
- **no key-binding API is provided**; use buttons for UI actions ([4.7](#47-ui-widgets-and-buttons)) and CommonUI back handling for Esc (check `Is Back Handler` in the class defaults);
- switching to a mod's own level with `OpenLevel` during play is not supported: it destroys the current world, together with the mod's widgets and timers;
- ordering between mods is controlled by dependency declarations; probe other mods with `IsModLoaded`.

## 7. Debugging

- Console command **`Mod.Status`**: every mod's state / version / load cost / timer / command / event-listener counts / error message;
- log lines are prefixed with `[YourModId]`; JSON parse failures log the **line/column** and the offending row content;
- each mod can write its own log file, with the level set by `LogLevel` in ModInfo.json — see [7.2](#72-per-mod-log-file);
- the packaging window validates before packing: ModInfo.json shape, ModId, Lua syntax, JSON existence, StructName resolution, icon / tags ini presence.
- New built-in commands in 2026-11: `Mod.Settings [ModId]`, `Mod.Set <ModId> <Key> <Value>` (see [4.14](#414-mod-settings)) and `Mod.ExportUsmap` (see [7.3](#73-exporting-a-usmap-mappings-file)); `Mod.Status` now shows `Source` (Local / Local(Override) / Workshop) and the overridden Workshop folder.

### 7.1 Using the console in release builds

Release builds have no console by default. To enable it:

1. In your Steam library, right-click the game, open **Properties**, and add `-ModConsole` to **Launch Options**;
2. in game, press `~` to open the input line, then press it again for the full window. Command output only appears in the full window;
3. enter `Mod.Status`. If you see output, the console is enabled.

The console accepts only these two kinds of commands; anything else reports `Command not allowed`:

- built-in commands starting with `Mod.`, such as `Mod.Status`;
- commands registered through `RegisterModConsoleCommand`.

Logging and debugging in release builds:

- all `ModLog` levels and runtime Lua errors appear in the console;
- output from game startup, before the console is created, does not appear. If a mod fails to load during this stage, use `Mod.Status` to see the error;
- without the console, `%LOCALAPPDATA%\EasternEra\Saved\SaveGames\log.txt` only records `Error` messages. To keep `Log` and `Warning`, set `LogLevel` in ModInfo.json (see [7.2](#72-per-mod-log-file));
- Lua `print` output is not visible in release builds, so use `ModLog` for debug output;
- the console has no auto-complete and Chinese text may not display correctly, so keep debug output in English.

### 7.2 Per-mod log file

> Added in November 2026; requires a game version that includes this feature.

Add to ModInfo.json:

```json
"LogLevel": "Log"
```

- Values: `Log` / `Warning` / `Error` / `None`. Defaults to `Warning`; an invalid value is treated as `Warning` and reported once.
- `ModLog` entries at or above that level go to `%LOCALAPPDATA%\EasternEra\Saved\SaveGames\ModLogs\<ModId>.log` (in the editor: the project's `Saved/SaveGames/ModLogs/`).
- The first time the mod logs after each game start, the previous log is renamed to `<ModId>_backup.log` and kept.
- Existing output is unchanged: `Error` still goes to `log.txt`, and with the console enabled everything still shows in the console.
- The file is UTF-8 with a BOM and can be opened in Notepad or similar while the game is running.
- Pass the first argument of `ModLog` as a plain string (e.g. `self.ModInfo.Metadata.ModId`), not `UE.FName(...)`; entries with an empty ModId are not written to the file.
- Release builds of the game before 2026-11-11 have a bug: the log file is never created (the editor is fine). The fix ships in a later game update; until then, use `-ModConsole` to see the logs (see [7.1](#71-using-the-console-in-release-builds)).

### 7.3 Exporting a usmap mappings file

> New in 2026-11 (in testing).

Release builds store assets with unversioned properties, so tools like FModel need a mappings file to read them. After each game update, export one in the game:

1. Start the game with `-ModConsole` and load a save (so Blueprint types are loaded);
2. Type `Mod.ExportUsmap` in the console;
3. The file is written to `%LOCALAPPDATA%\EasternEra\Saved\ModTools\EasternEra_<time>.usmap`; the console shows the path and entry counts.

The format is usmap version 3 (LargeEnums, uncompressed, no engine version info), the same as **Tools → Modding → Export Usmap** in the SDK editor; FModel and UAssetGUI can read it. The in-game export only contains types loaded at export time; the SDK editor export only contains types present in the SDK project, so the two complement each other.

## 8. Packaging & publishing

1. Editor menu **Tools → Modding**: create mod / edit ModInfo / package mod;
2. packaging cooks assets, produces the .pak, exports config JSON and rewrites ModInfo.json; levels (`.umap`) under the mod folder (`Content/Mods/<ModId>/`) are added to the cook automatically, so they reach the pak even when no other asset references them (SDK from November 2026);
3. upload to Steam Workshop with the in-game/editor Workshop tools (title / description / preview / visibility / change notes);
   - Testing an uploaded mod locally: add `"LocalOverride": true` to the ModInfo.json of the copy under `Content/Mods` (or use the launch option `-ModLocalOverride`); with the same ModId the local copy wins and the subscribed Workshop copy is not loaded. Check `Source=Local(Override)` with `Mod.Status`. New in 2026-11 (in testing).
4. custom GameplayTags: `IncludeGameplayTags=true` + `{ModId}GameplayTags.ini` — registered at game startup, and immediately after an in-game Workshop download completes.
