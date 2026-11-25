--!strict
--[[
FILE: src/shared/Variants/Spin.luau
OWNER TASK: variants-weapon
KIND: variant
PURPOSE: Implements Spin weapon hit style variant targeting all living enemies in range in any direction.
USES: none
VALUES USED: none
HOW TO CHANGE: Adjust geometry logic if needed for radial range check.
HOW TO ADD: N/A - this is a variant implementation file.
]]

local Spin = {}

function Spin.findTargets(
	character: Model,
	entry: { range: number, [string]: any },
	enemies: { Model }
): { Model }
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
