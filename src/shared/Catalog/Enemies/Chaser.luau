--!strict
--[[
FILE: src/shared/Catalog/Enemies/Chaser.luau
OWNER TASK: catalog-enemies
KIND: catalog
PURPOSE: Chaser enemy entry - walks to nearest living player and hits it in reach.
USES: Variants.Chase
VALUES USED: none
HOW TO CHANGE: Edit the values below. For variant parameters, see Variants.Chase.
HOW TO ADD: Create a new enemy entry file in the Enemies folder.
]]
return {
	id = "Chaser",
	variant = "Chase",
	health = 50, -- EDIT: Chaser health
	speed = 10, -- EDIT: Chaser walking speed studs/s
	style = {
		size = Vector3.new(2, 2, 2), -- EDIT: Default enemy size
		colors = { Color3.fromRGB(255, 0, 0), Color3.fromRGB(150, 0, 0) }, -- EDIT: Default enemy colors
	},
	params = {
		reach = 5, -- EDIT: Melee reach in studs
		damage = 10, -- EDIT: Damage per hit
		cooldown = 1, -- EDIT: Hit cooldown in seconds
	},
}
