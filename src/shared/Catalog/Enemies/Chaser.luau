--!strict
--[[
FILE: src/shared/Catalog/Enemies/Chaser.luau
OWNER TASK: catalog-enemies
KIND: catalog
PURPOSE: Provides the enemy catalog loader and two enemy entries (Chaser and Shooter) for the Wave Survival template, with validation and data-driven entries.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the -- EDIT: marked values in each entry file or add new enemy ModuleScripts in the Enemies folder following the entry field format.
HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Enemies/ with the required fields (id, variant, health, speed, style, params); the loader will automatically validate and include it.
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
