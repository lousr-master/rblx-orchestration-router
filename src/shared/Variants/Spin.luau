--!strict
--[[
FILE: src/shared/Variants/Spin.luau
OWNER TASK: variants-weapon
KIND: variant
PURPOSE: Implements the Variants registry to load behavior modules by ID and provides weapon targeting logic for FrontArc (cone) and Spin (radial) attacks.
USES: none
VALUES USED: none
HOW TO CHANGE: Modify geometry calculations in FrontArc.luau or Spin.luau; adjust the dot product threshold in FrontArc.luau for wider/narrower arcs.
HOW TO ADD: Create a new ModuleScript in src/shared/Variants/ and implement the findTargets function; the registry will automatically detect and load it by its filename.
]]
local Spin = {}

function Spin.findTargets(character: Model, entry: { [string]: any }, enemies: { Model }): { Model }
	local targets: { Model } = {}
	if not character then
		return targets
	end

	local charRoot = character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not charRoot then
		return targets
	end

	local charPos = charRoot.Position

	for _, enemy in ipairs(enemies) do
		if not enemy or not enemy:IsA("Model") then
			continue
		end

		local humanoid = enemy:FindFirstChildOfClass("Humanoid")
		if not humanoid or humanoid.Health <= 0 then
			continue
		end

		local enemyRoot = (
			enemy:FindFirstChild("HumanoidRootPart") or enemy.PrimaryPart
		) :: BasePart?
		if not enemyRoot then
			continue
		end

		local dist = (enemyRoot.Position - charPos).Magnitude
		if dist <= entry.range then
			table.insert(targets, enemy)
		end
	end

	return targets
end

return Spin
