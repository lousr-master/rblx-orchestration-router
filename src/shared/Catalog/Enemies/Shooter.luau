--!strict
--[[
FILE: src/shared/Catalog/Enemies/Shooter.luau
OWNER TASK: catalog-enemies
KIND: catalog
PURPOSE: Provides the enemy catalog loader and enemy entries (Chaser and Shooter).
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the -- EDIT: marked values in Chaser.luau or Shooter.luau.
HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Enemies/ with valid entry fields.
]]
return {
	id = "Shooter",
	variant = "Shoot",
	health = 30, -- EDIT: Shooter health, range 10-300
	speed = 0, -- EDIT: Shooter walking speed; 0 = stands still, range 0-30
	style = {
		size = Vector3.new(2, 2, 2), -- EDIT: Default enemy size
		colors = { Color3.fromRGB(0, 0, 255), Color3.fromRGB(0, 0, 150) }, -- EDIT: Default enemy colors
	},
	params = {
		range = 50, -- EDIT: Maximum engagement range in studs, range 10-200
		projectileSpeed = 100, -- EDIT: Projectile speed in studs/s, range 20-500
		projectileDamage = 15, -- EDIT: Damage per projectile, range 1-100
		cooldown = 2, -- EDIT: Seconds between shots, range 0.5-10
		lifetime = 5, -- EDIT: Projectile lifetime in seconds, range 1-20
	},
}
