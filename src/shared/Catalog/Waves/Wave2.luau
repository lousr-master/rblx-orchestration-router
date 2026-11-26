--!strict
--[[
FILE: src/shared/Catalog/Waves/Wave2.luau
OWNER TASK: catalog-waves
KIND: catalog
PURPOSE: Provides the wave catalog system for Wave Survival template with loader and three default wave entries (Wave1: 3 Chasers, Wave2: 5 Chasers with increased health/speed, Wave3: 5 Chasers and 2 Shooters with further increased health/speed).
USES: none
VALUES USED: none
HOW TO CHANGE: Edit individual wave entry files in src/shared/Catalog/Waves/ to modify wave progression, enemy groups, or multiplier values. Add new wave entries by creating new ModuleScript files following the entry field format.
HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Waves/ with id, order, groups (enemy id and count), healthMultiplier, and speedMultiplier fields; the loader will automatically validate and include it.
]]
return {
	id = "Wave2",
	order = 2,
	groups = {
		{ id = "Chaser", count = 5 },
	},
	healthMultiplier = 1.2,
	speedMultiplier = 1.1,
}
