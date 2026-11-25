--!strict
--[[
FILE: src/shared/Variants/init.luau
OWNER TASK: variants-weapon
KIND: core
PURPOSE: Provides the Variants registry module and the two weapon hit style variants (`FrontArc` and `Spin`) for targeting enemies.
USES: none
VALUES USED: none
HOW TO CHANGE: To alter hit geometry, edit `FrontArc.luau` (for directional cone calculation) or `Spin.luau` (for radial area calculations).
HOW TO ADD: Create new variant ModuleScripts inside `src/shared/Variants/`; the `Variants` registry loads them automatically by module file name.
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
