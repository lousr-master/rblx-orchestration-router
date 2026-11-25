--!strict
--[[
FILE: src/shared/Catalog/Weapons/Sword.luau
OWNER TASK: catalog-weapons
KIND: values
PURPOSE: Sword weapon entry data.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the -- EDIT: values below.
HOW TO ADD: N/A - add a new ModuleScript in the Weapons catalog folder.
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
