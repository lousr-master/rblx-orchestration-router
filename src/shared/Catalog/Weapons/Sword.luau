--!strict
--[[
FILE: src/shared/Catalog/Weapons/Sword.luau
OWNER TASK: catalog-weapons
KIND: catalog
PURPOSE: Weapons catalog for Wave Survival template - provides loader that automatically discovers weapon entries and two entries (Sword with FrontArc variant, Whirl with Spin variant).
USES: none
VALUES USED: none
HOW TO CHANGE: Edit -- EDIT: values (damage, range, cooldown) in each weapon entry file (Sword.luau, Whirl.luau). To add new weapons, create new ModuleScript files in src/shared/Catalog/Weapons/ following the same entry format.
HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Weapons/ with an entry table containing id, toolName, variant, damage, range, and cooldown fields. The loader will automatically include it on next load.
]]
-- EDIT: Damage dealt per hit
local DAMAGE: number = 25 -- Damage per hit
-- EDIT: Range in studs for targeting enemies
local RANGE: number = 8 -- Maximum range to target enemies
-- EDIT: Cooldown between hits in seconds
local COOLDOWN: number = 0.5 -- Cooldown between attacks
return {
	id = "Sword",
	toolName = "Sword",
	variant = "FrontArc",
	damage = DAMAGE,
	range = RANGE,
	cooldown = COOLDOWN,
}
