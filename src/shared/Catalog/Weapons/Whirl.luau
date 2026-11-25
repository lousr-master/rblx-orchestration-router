--!strict
--[[
FILE: src/shared/Catalog/Weapons/Whirl.luau
OWNER TASK: catalog-weapons
KIND: catalog
PURPOSE: Weapons catalog for Wave Survival template - provides loader and two weapon entries (Sword with FrontArc variant, Whirl with Spin variant).
USES: none
VALUES USED: none
HOW TO CHANGE: Edit -- EDIT: values in each weapon entry file or add new ModuleScript files in src/shared/Catalog/Weapons/; the loader automatically picks them up. To modify validation rules, edit src/shared/Catalog/Weapons/init.luau.
HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Weapons/ with an entry table containing id, toolName, variant, damage, range, and cooldown fields. The loader will automatically include it.
]]
-- EDIT: Damage dealt per hit
local DAMAGE: number = 20 -- Damage per hit
-- EDIT: Range in studs for targeting enemies
local RANGE: number = 10 -- Maximum range to target enemies
-- EDIT: Cooldown between hits in seconds
local COOLDOWN: number = 1 -- Cooldown between attacks
return {
	id = "Whirl",
	toolName = "Whirl",
	variant = "Spin",
	damage = DAMAGE,
	range = RANGE,
	cooldown = COOLDOWN,
}
