--!strict
--[[
FILE: src/shared/Catalog/Waves/Wave2.luau
OWNER TASK: catalog-waves
KIND: catalog
PURPOSE: Wave entry for wave 2 - 5 Chasers with increased health and speed.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the values below.
HOW TO ADD: Create a new wave entry file in the Waves folder.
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
