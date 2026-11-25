--!strict
--[[
FILE: src/shared/Config/init.luau
OWNER TASK: config
KIND: core
PURPOSE: Provides the four Config files for the Wave Survival template, exposing all gameplay values, names, and timing parameters.
USES: child
VALUES USED: none
HOW TO CHANGE: Edit values directly in each Config file; all fields have -- EDIT: comments describing meaning, unit, and normal range.
HOW TO ADD: Add new Config ModuleScripts to the folder - init.luau merges them automatically. Add new shared names to Shared.luau, new wave timings to Wave.luau, or new combat values to Combat.luau.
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
