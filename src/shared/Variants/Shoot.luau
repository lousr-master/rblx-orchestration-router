--!strict
--[[
FILE: src/shared/Variants/Shoot.luau
OWNER TASK: variants-enemy
KIND: variant
PURPOSE: Implements two enemy behavior variants (Chase and Shoot) and their test script for the Wave Survival template.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit Chase.luau or Shoot.luau to modify enemy AI logic (movement, targeting, projectile behavior). Adjust test timeouts or distances in VariantEnemyTest.server.luau.
HOW TO ADD: Create new variant ModuleScripts in src/shared/Variants/ for additional enemy behaviors; they will be auto-loaded by the Variants registry.
]]
local Workspace = game:GetService("Workspace")

local Shoot = {}

local PROJECTILE_STEP_SECONDS = 0.1 -- Server projectile update interval (s, >= 0.1 per non-goals)

type ActiveProjectile = {
	projectile: BasePart,
	damage: number,
	lifetime: number,
	startTime: number,
	direction: Vector3,
	speed: number,
	players: { Player },
}

local lastFireTime: { [Model]: number } = {}
local hookedDestroying: { [Model]: boolean } = {}
local activeProjectiles: { ActiveProjectile } = {}
local updaterRunning = false

local function trackCleanup(enemy: Model)
	if hookedDestroying[enemy] then
		return
	end
	hookedDestroying[enemy] = true
	enemy.Destroying:Once(function()
		lastFireTime[enemy] = nil
		hookedDestroying[enemy] = nil
	end)
end

local function distanceToSegment(
	point: Vector3,
	segStart: Vector3,
	segEnd: Vector3
): (number, number)
	local ab = segEnd - segStart
	local abLenSq = ab:Dot(ab)
	local t = 0
	if abLenSq > 0 then
		t = math.clamp((point - segStart):Dot(ab) / abLenSq, 0, 1)
	end
	local closest = segStart + ab * t
	return (point - closest).Magnitude, t
end

local function updateProjectiles(dt: number)
	local now = os.clock()
	local i = 1

	while i <= #activeProjectiles do
		local data = activeProjectiles[i]
		local projectile = data.projectile

		if not projectile or not projectile.Parent or not projectile:IsDescendantOf(Workspace) then
			table.remove(activeProjectiles, i)
			continue
		end

		if now - data.startTime >= data.lifetime then
			projectile:Destroy()
			table.remove(activeProjectiles, i)
			continue
		end

		local oldPos = projectile.Position
		local moveDist = data.speed * dt
		local newPos = oldPos + data.direction * moveDist
		projectile.CFrame = CFrame.new(newPos, newPos + data.direction)

		-- Find the first living player character touched along [oldPos, newPos]
		local firstHumanoid: Humanoid? = nil
		local earliestT = math.huge

		for _, player in ipairs(data.players) do
			local char = player.Character
			if not char or not char:IsDescendantOf(Workspace) then
				continue
			end

			local hum = char:FindFirstChildOfClass("Humanoid")
			if not hum or hum.Health <= 0 then
				continue
			end

			local charRoot = (
				char:FindFirstChild("HumanoidRootPart") or char.PrimaryPart
			) :: BasePart?
			if not charRoot then
				continue
			end

			local hitRadius = charRoot.Size.Magnitude + projectile.Size.X / 2
			local dist, t = distanceToSegment(charRoot.Position, oldPos, newPos)
			if dist <= hitRadius and t < earliestT then
				earliestT = t
				firstHumanoid = hum
			end
		end

		if firstHumanoid then
			firstHumanoid:TakeDamage(data.damage)
			projectile:Destroy()
			table.remove(activeProjectiles, i)
			continue
		end

		i += 1
	end
end

local function ensureUpdaterRunning()
	if updaterRunning then
		return
	end
	updaterRunning = true

	task.spawn(function()
		while #activeProjectiles > 0 do
			local dt = task.wait(PROJECTILE_STEP_SECONDS)
			updateProjectiles(dt)
		end
		updaterRunning = false
	end)
end

local function createProjectile(
	enemyRoot: BasePart,
	targetPos: Vector3,
	entry: any,
	projectileSpeed: number,
	lifetime: number,
	damage: number,
	players: { Player }
)
	local styleColor = Color3.new(1, 0, 0)
	if entry.style and entry.style.colors and entry.style.colors[1] then
		styleColor = entry.style.colors[1]
	end

	local dir = targetPos - enemyRoot.Position
	local direction = if dir.Magnitude > 0 then dir.Unit else Vector3.new(0, 0, -1)

	local projectile = Instance.new("Part")
	projectile.Name = "EnemyProjectile"
	projectile.Shape = Enum.PartType.Ball
	projectile.Size = Vector3.new(1, 1, 1)
	projectile.Color = styleColor
	projectile.Material = Enum.Material.Neon
	projectile.CanCollide = false
	projectile.CanTouch = false
	projectile.Anchored = true
	projectile.Massless = true
	projectile.CFrame = CFrame.new(enemyRoot.Position, enemyRoot.Position + direction)
	projectile.Parent = Workspace

	local active: ActiveProjectile = {
		projectile = projectile,
		damage = damage,
		lifetime = lifetime,
		startTime = os.clock(),
		direction = direction,
		speed = projectileSpeed,
		players = players,
	}

	table.insert(activeProjectiles, active)
	ensureUpdaterRunning()
end

function Shoot.step(enemy: Model, entry: any, players: { Player }, _dt: number)
	if not enemy or not enemy:IsA("Model") or not enemy:IsDescendantOf(Workspace) then
		return
	end

	local humanoid = enemy:FindFirstChildOfClass("Humanoid")
	if not humanoid or humanoid.Health <= 0 then
		lastFireTime[enemy] = nil
		return
	end

	local enemyRoot = (enemy:FindFirstChild("HumanoidRootPart") or enemy.PrimaryPart) :: BasePart?
	if not enemyRoot then
		return
	end

	local params = entry.params
	if not params then
		return
	end

	local range = params.range or 0
	local projectileSpeed = params.projectileSpeed or params.projectile_speed or params.speed or 1
	local damage = params.projectileDamage or params.projectile_damage or params.damage or 0
	local lifetime = params.lifetime or params.projectileLifetime or params.projectile_lifetime or 1
	local cooldown = params.cooldown or 1

	-- Find nearest living player in range
	local nearestRoot: BasePart? = nil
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
		if dist <= range and dist < nearestDist then
			nearestDist = dist
			nearestRoot = charRoot
		end
	end

	if not nearestRoot then
		return
	end

	local now = os.clock()
	local lastFire = lastFireTime[enemy]

	if lastFire == nil or (now - lastFire >= cooldown) then
		createProjectile(
			enemyRoot,
			nearestRoot.Position,
			entry,
			projectileSpeed,
			lifetime,
			damage,
			players
		)
		lastFireTime[enemy] = now
		trackCleanup(enemy)
	end
end

return Shoot
