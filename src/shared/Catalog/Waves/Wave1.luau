--!strict
--[[
FILE: src/shared/Catalog/Waves/Wave1.luau
OWNER TASK: catalog-waves
KIND: catalog
PURPOSE: Wave entry for wave 1 - 3 Chasers.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the values below.
HOW TO ADD: Create a new wave entry file in the Waves folder.
]]
return {
	id = "Wave1",
	order = 1,
	groups = {
		{ id = "Chaser", count = 3 },
	},
	healthMultiplier = 1,
	speedMultiplier = 1,
}
