--!strict
--[[
FILE: src/shared/Catalog/Waves/Wave3.luau
OWNER TASK: catalog-waves
KIND: catalog
PURPOSE: Provides the wave catalog loader and three wave entries with default values for the Wave Survival template. The loader validates entries against the enemy catalog and sorts by order field. The three wave entries define the default wave progression: Wave 1 (3 Chasers), Wave 2 (5 Chasers with increased health/speed), and Wave 3 (5 Chasers and 2 Shooters with further increased health/speed).
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the -- EDIT: marked values in any wave entry file, or add new ModuleScript files in src/shared/Catalog/Waves/ following the entry field format. The loader automatically picks up new entries.
HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Waves/ with the required fields (id, order, groups, healthMultiplier, speedMultiplier); the loader will automatically validate and include it. Each groups entry must reference a valid enemy id from the EnemyCatalog.
]]
return {
	id = "Wave3",
	order = 3,
	groups = {
		{ id = "Chaser", count = 5 },
		{ id = "Shooter", count = 2 },
	},
	healthMultiplier = 1.4,
	speedMultiplier = 1.2,
}
