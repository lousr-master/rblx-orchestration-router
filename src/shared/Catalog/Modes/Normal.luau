--!strict
--[[
FILE: src/shared/Catalog/Modes/Normal.luau
OWNER TASK: catalog-modes
KIND: catalog
PURPOSE: Provides a mode catalog with a loader/validator and a single Normal mode entry that references the existing wave entries.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the Normal.luau entry fields or add new mode ModuleScripts in src/shared/Catalog/Modes/ following the same format; the loader will validate ids and field types.
HOW TO ADD: Create a new ModuleScript under src/shared/Catalog/Modes/ with the required entry fields (id, displayName, healthMultiplier, speedMultiplier, damageMultiplier, coinMultiplier, waveIds, endless, endlessGrowth); the loader will automatically include it.
]]
return {
	id = "Normal",
	displayName = "Normal",
	healthMultiplier = 1,
	speedMultiplier = 1,
	damageMultiplier = 1,
	coinMultiplier = 1,
	waveIds = { "Wave1", "Wave2", "Wave3" },
	endless = false,
	endlessGrowth = 0,
}
