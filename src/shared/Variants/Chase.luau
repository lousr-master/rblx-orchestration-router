--!strict
--[[
FILE: src/shared/Variants/Chase.luau
OWNER TASK: variants-enemy
KIND: variant
PURPOSE: Implements Chase and Shoot enemy AI variants and a test script to verify movement and combat logic.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the step logic in Chase.luau for navigation or Shoot.luau for projectile handling; modify projectile speeds or cooldowns in catalog entries.
HOW TO ADD: Create a new ModuleScript in src/shared/Variants/ with a step function to define a new AI behavior, then reference it in an enemy catalog entry.
]]
local Workspace = game:GetService("Workspace")

local Chase = {}

local lastHitTime: { [Model]: number } = {}
local hookedDestroying: { [Model]: boolean } = {}

local function trackCleanup(enemy: Model)
	if hookedDestroying[enemy] then
		return
	end
	hookedDestroying[enemy] = true
	enemy.Destroying:Once(function()
		lastHitTime[enemy] = nil
		hookedDestroying[enemy] = nil
	end)
end

function Chase.step(enemy: Model, entry: any, players: { Player }, _dt: number)
	if not enemy or not enemy:IsA("Model") or not enemy:IsDescendantOf(Workspace) then
		return
	end

	local humanoid = enemy:FindFirstChildOfClass("Humanoid")
	if not humanoid or humanoid.Health <= 0 then
		lastHitTime[enemy] = nil
		return
	end

	local enemyRoot = (enemy:FindFirstChild("HumanoidRootPart") or enemy.PrimaryPart) :: BasePart?
	if not enemyRoot then
		return
	end

	-- Find nearest living player
	local nearestRoot: BasePart? = nil
	local nearestHumanoid: Humanoid? = nil
	local nearestDist = math.huge

	for _, player in ipairs(players) do
		local character = player.Character
		if not character or not character:IsDescendantOf(Workspace) then
			continue
		end

		local charHumanoid = character:FindFirstChildOfClass("Humanoid")
		if not charHumanoid or charHumanoid.Health <= 0 then
			continue
		end

		local charRoot = (
			character:FindFirstChild("HumanoidRootPart") or character.PrimaryPart
		) :: BasePart?
		if not charRoot then
			continue
		end

		local dist = (charRoot.Position - enemyRoot.Position).Magnitude
		if dist < nearestDist then
			nearestDist = dist
			nearestRoot = charRoot
			nearestHumanoid = charHumanoid
		end
	end

	if not nearestRoot or not nearestHumanoid then
		return
	end

	humanoid:MoveTo(nearestRoot.Position)

	local params = entry.params
	if not params then
		return
	end

	local reach = params.reach or 5
	local damage = params.damage or 10
	local cooldown = params.cooldown or 1

	if nearestDist <= reach then
		local now = os.clock()
		local lastHit = lastHitTime[enemy]

		if lastHit == nil or (now - lastHit >= cooldown) then
			if nearestHumanoid.Health > 0 then
				nearestHumanoid:TakeDamage(damage)
				lastHitTime[enemy] = now
				trackCleanup(enemy)
			end
		end
	end
end

return Chase
