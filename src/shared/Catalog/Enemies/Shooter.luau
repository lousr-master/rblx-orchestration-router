--!strict
--[[
FILE: src/shared/Catalog/Enemies/Shooter.luau
OWNER TASK: catalog-enemies
KIND: catalog
PURPOSE: Provides the enemy catalog loader and two enemy entries (Chaser and Shooter) for the Wave Survival template, with validation and data-driven entries.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the -- EDIT: marked values in each entry file or add new enemy ModuleScripts in the Enemies folder following the entry field format.
HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Enemies/ with the required fields (id, variant, health, speed, style, params); the loader will automatically validate and include it.
]]
return {
	id = "Shooter",
	variant = "Shoot",
	health = 30, -- EDIT: Shooter health; speed of 0 means stands still
	speed = 0, -- EDIT: Shooter walking speed; 0 = stands still
	style = {
		size = Vector3.new(2, 2, 2), -- EDIT: Default enemy size
		colors = { Color3.fromRGB(0, 0, 255), Color3.fromRGB(0, 0, 150) }, -- EDIT: Default enemy colors
	},
	params = {
		range = 50, -- EDIT: Maximum engagement range in studs
		projectileSpeed = 100, -- EDIT: Projectile speed in studs/s
		projectileDamage = 15, -- EDIT: Damage per projectile
		cooldown = 2, -- EDIT: Seconds between shots
		lifetime = 5, -- EDIT: Projectile lifetime in seconds
	},
}
