--!strict
--[[
FILE: src/shared/Catalog/Arenas/Arena.luau
OWNER TASK: catalog-arenas
KIND: catalog
PURPOSE: Create the Arenas catalog with one Arena entry (id 'Arena', displayName 'Courtyard', sizeX 120, sizeZ 120, wallHeight 20, dark gray floor, lighter gray wall, enemySpawnCount 6, empty props list) and a loader/validator following the same interface as other catalog loaders.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the individual fields in Arena.luau (marked with -- EDIT: comments); to add more arena entries, add new ModuleScript files in src/shared/Catalog/Arenas/ following the same entry format.
HOW TO ADD: Add a new ModuleScript in src/shared/Catalog/Arenas/ with a unique id, and the loader in init.luau will automatically include it via GetChildren; validateEntry will check its fields.
]]
-- EDIT: Arena entry id
local ENTRY_ID: string = "Arena" -- The arena entry id
-- EDIT: Arena display name
local DISPLAY_NAME: string = "Courtyard" -- Display name shown in UI
-- EDIT: Arena size X
local SIZE_X: number = 120 -- Arena size in X axis (studs)
-- EDIT: Arena size Z
local SIZE_Z: number = 120 -- Arena size in Z axis (studs)
-- EDIT: Arena wall height
local WALL_HEIGHT: number = 20 -- Height of walls (studs)
-- EDIT: Arena floor color
local FLOOR_COLOR: Color3 = Color3.fromRGB(50, 50, 50) -- Dark gray floor
-- EDIT: Arena wall color
local WALL_COLOR: Color3 = Color3.fromRGB(150, 150, 150) -- Lighter gray wall
-- EDIT: Enemy spawn count
local ENEMY_SPAWN_COUNT: number = 6 -- Number of enemy spawn parts (1 to 12)
-- EDIT: Props list (empty by default)
local PROPS: { any } = {} -- List of prop names or models
return {
	id = ENTRY_ID,
	displayName = DISPLAY_NAME,
	sizeX = SIZE_X,
	sizeZ = SIZE_Z,
	wallHeight = WALL_HEIGHT,
	floorColor = FLOOR_COLOR,
	wallColor = WALL_COLOR,
	enemySpawnCount = ENEMY_SPAWN_COUNT,
	props = PROPS,
}
