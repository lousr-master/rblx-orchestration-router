--!strict
--[[
FILE: src/shared/Variants/Spin.luau
OWNER TASK: variants-weapon
KIND: variant
PURPOSE: Provides the Variants registry module and the two weapon hit style variants (`FrontArc` and `Spin`) for targeting enemies.
USES: none
VALUES USED: none
HOW TO CHANGE: To alter hit geometry, edit `FrontArc.luau` (for directional cone calculation) or `Spin.luau` (for radial area calculations).
HOW TO ADD: Create new variant ModuleScripts inside `src/shared/Variants/`; the `Variants` registry loads them automatically by module file name.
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
