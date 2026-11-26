--!strict
--[[
FILE: src/shared/Variants/init.luau
OWNER TASK: variants-weapon
KIND: core
PURPOSE: Implements the Variants registry to load behavior modules by ID and provides weapon targeting logic for FrontArc (cone) and Spin (radial) attacks.
USES: none
VALUES USED: none
HOW TO CHANGE: Modify geometry calculations in FrontArc.luau or Spin.luau; adjust the dot product threshold in FrontArc.luau for wider/narrower arcs.
HOW TO ADD: Create a new ModuleScript in src/shared/Variants/ and implement the findTargets function; the registry will automatically detect and load it by its filename.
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
