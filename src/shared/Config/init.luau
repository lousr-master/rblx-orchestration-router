--!strict
--[[
FILE: src/shared/Config/init.luau
OWNER TASK: config
KIND: core
PURPOSE: Merges all Config files in this folder into a single module.
USES: none
VALUES USED: all Config/*.luau files in this folder
HOW TO CHANGE: Add new Config files to this folder; they will be merged automatically.
HOW TO ADD: Create a new ModuleScript in this folder with the same structure as existing Config files.
]]
local Config = {}
for _, script in ipairs(script:GetChildren()) do
	if script:IsA("ModuleScript") and script.Name ~= "init" then
		local moduleData = require(script)
		for key, value in pairs(moduleData) do
			if Config[key] ~= nil then
				warn(
					string.format(
						"Config name conflict: '%s' defined in both %s and %s",
						key,
						script.Name,
						"init.luau"
					)
				)
			else
				Config[key] = value
			end
		end
	end
end
return Config
