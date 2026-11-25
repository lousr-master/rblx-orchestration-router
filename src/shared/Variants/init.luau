--!strict
--[[
FILE: src/shared/Variants/init.luau
OWNER TASK: variants-weapon
KIND: core
PURPOSE: Registry for variant modules, finding variants by module file name.
USES: none
VALUES USED: none
HOW TO CHANGE: Add new variant ModuleScripts into the Variants folder.
HOW TO ADD: Create a new ModuleScript in src/shared/Variants/ with the variant logic.
]]

local registry: { [string]: any } = {}

local function loadVariants()
	for _, child in ipairs(script:GetChildren()) do
		if child:IsA("ModuleScript") and child.Name ~= "init" then
			local success, mod = pcall(require, child)
			if success then
				registry[child.Name] = mod
			else
				warn(
					string.format(
						"Variants init: failed to load variant '%s': %s",
						child.Name,
						tostring(mod)
					)
				)
			end
		end
	end
end

loadVariants()

local Variants = {}

function Variants.get(id: string): any
	local variant = registry[id]
	if not variant then
		local child = script:FindFirstChild(id)
		if child and child:IsA("ModuleScript") then
			local success, mod = pcall(require, child)
			if success then
				registry[id] = mod
				return mod
			end
		end
		warn(string.format("Variants: variant '%s' not found", tostring(id)))
		return nil
	end
	return variant
end

return Variants
