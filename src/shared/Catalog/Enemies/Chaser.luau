--!strict
--[[
FILE: src/shared/Catalog/Enemies/Chaser.luau
OWNER TASK: catalog-enemies
KIND: catalog
PURPOSE: Provides the enemy catalog loader and enemy entries (Chaser and Shooter).
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the -- EDIT: marked values in Chaser.luau or Shooter.luau.
HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Enemies/ with valid entry fields.
]]
return {
	id = "Chaser",
	variant = "Chase",
	health = 50, -- EDIT: Chaser health, range 10-500
	speed = 10, -- EDIT: Chaser walking speed studs/s, range 1-50
	style = {
		size = Vector3.new(2, 2, 2), -- EDIT: Default enemy size
		colors = { Color3.fromRGB(255, 0, 0), Color3.fromRGB(150, 0, 0) }, -- EDIT: Default enemy colors
	},
	params = {
		reach = 5, -- EDIT: Melee reach in studs, range 1-20
		damage = 10, -- EDIT: Damage per hit, range 1-100
		cooldown = 1, -- EDIT: Hit cooldown in seconds, range 0.1-5
	},
}
