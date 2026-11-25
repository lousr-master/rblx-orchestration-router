--!strict
--[[
FILE: src/shared/Catalog/Weapons/Whirl.luau
OWNER TASK: catalog-weapons
KIND: values
PURPOSE: Whirl weapon entry data.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the -- EDIT: values below.
HOW TO ADD: N/A - add a new ModuleScript in the Weapons catalog folder.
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
