--!strict
--[[
FILE: src/shared/Variants/FrontArc.luau
OWNER TASK: variants-weapon
KIND: variant
PURPOSE: Implements FrontArc weapon hit style variant targeting enemies in front of the character within range.
USES: none
VALUES USED: none
HOW TO CHANGE: Adjust geometry logic if needed for arc calculation.
HOW TO ADD: N/A - this is a variant implementation file.
]]

local FrontArc = {}

function FrontArc.findTargets(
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
	local charLook = charRoot.CFrame.LookVector
	local flatCharLook = Vector3.new(charLook.X, 0, charLook.Z)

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
			local toEnemy = enemyRoot.Position - charPos
			local flatToEnemy = Vector3.new(toEnemy.X, 0, toEnemy.Z)

			if flatCharLook.Magnitude > 0 and flatToEnemy.Magnitude > 0 then
				local dot = flatCharLook.Unit:Dot(flatToEnemy.Unit)
				if dot > 0 then
					table.insert(targets, enemy)
				end
			end
		end
	end

	return targets
end

return FrontArc
