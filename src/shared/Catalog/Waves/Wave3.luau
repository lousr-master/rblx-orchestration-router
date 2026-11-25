--!strict
--[[
FILE: src/shared/Catalog/Waves/Wave3.luau
OWNER TASK: catalog-waves
KIND: catalog
PURPOSE: Wave entry for wave 3 - 5 Chasers and 2 Shooters with increased health and speed.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the values below.
HOW TO ADD: Create a new wave entry file in the Waves folder.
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
