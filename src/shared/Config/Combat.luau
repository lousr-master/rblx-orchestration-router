--!strict
--[[
FILE: src/shared/Config/Combat.luau
OWNER TASK: config
KIND: values
PURPOSE: Defines combat-related values including starting weapons.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the STARTING_WEAPONS list to change which weapons players receive on spawn.
HOW TO ADD: Add new weapon entry IDs to the STARTING_WEAPONS list.
]]
-- EDIT: List of weapon entry IDs given to players on spawn
local STARTING_WEAPONS: { string } = { "Sword", "Whirl" } -- Weapon entry IDs that players start with
return {
	STARTING_WEAPONS = STARTING_WEAPONS,
}
