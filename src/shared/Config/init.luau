--!strict
--[[
FILE: src/shared/Config/init.luau
OWNER TASK: config
KIND: core
PURPOSE: Provides centralized gameplay configuration for the Wave Survival template, defining shared instance names, tags, attributes, state strings, wave timing values, and combat parameters that all other modules read.
USES: child
VALUES USED: none
HOW TO CHANGE: Edit individual values directly in each Config file (Shared.luau, Wave.luau, Combat.luau); all editable fields are marked with -- EDIT: comments describing meaning, unit, and normal range. The init.luau automatically merges all child ModuleScripts, so adding new config files requires no changes to init.luau.
HOW TO ADD: Add new ModuleScripts to the src/shared/Config/ folder for additional values, or add new shared names/tags/attributes to Shared.luau; init.luau will merge them automatically and warn on name conflicts.
]]
local Config = {}
for _, child in ipairs(script:GetChildren()) do
	if child:IsA("ModuleScript") and child.Name ~= "init" then
		local moduleData = require(child)
		for key, value in pairs(moduleData) do
			if Config[key] ~= nil then
				warn(
					string.format(
						"Config name conflict: '%s' defined in both %s and %s",
						key,
						child.Name,
						script.Name
					)
				)
			else
				Config[key] = value
			end
		end
	end
end
return Config
