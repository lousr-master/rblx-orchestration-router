--!strict
--[[
FILE: src/shared/Catalog/Enemies/Shooter.luau
OWNER TASK: catalog-enemies
KIND: catalog
PURPOSE: Shooter enemy entry - stands still and shoots projectiles at nearest living player in range.
USES: Variants.Shoot
VALUES USED: none
HOW TO CHANGE: Edit the values below. For variant parameters, see Variants.Shoot.
HOW TO ADD: Create a new enemy entry file in the Enemies folder.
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
