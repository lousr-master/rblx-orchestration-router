--!strict
--[[
FILE: src/server/tests/VariantEnemyTest.server.luau
OWNER TASK: variants-enemy
KIND: test
PURPOSE: Implements two enemy behavior variants (Chase and Shoot) and their test script for the Wave Survival template.
USES: Config, Catalog/Enemies, EnemyFactory, Variants
VALUES USED: none
HOW TO CHANGE: Edit Chase.luau or Shoot.luau to modify enemy AI logic (movement, targeting, projectile behavior). Adjust test timeouts or distances in VariantEnemyTest.server.luau.
HOW TO ADD: Create new variant ModuleScripts in src/shared/Variants/ for additional enemy behaviors; they will be auto-loaded by the Variants registry.
]]
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")
local Workspace = game:GetService("Workspace")

if not Workspace:GetAttribute("PipelineTestMode") then
	return
end

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local EnemyCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Enemies"))
local EnemyFactory = require(Shared:WaitForChild("EnemyFactory"))
local Variants = require(Shared:WaitForChild("Variants"))

-- Quiet-state rule: wait at most 30 s for TestDone_CombatTest if CombatTest exists
if ServerScriptService:FindFirstChild("CombatTest", true) then
	local waitStart = os.clock()
	while not Workspace:GetAttribute("TestDone_CombatTest") and (os.clock() - waitStart < 30) do
		task.wait(0.2)
	end
end

local testFolder = Workspace:FindFirstChild("TestDummies")
if not testFolder then
	testFolder = Instance.new("Folder")
	testFolder.Name = "TestDummies"
	testFolder.Parent = Workspace
end

local createdDummyChar: Model? = nil
local testFloor: Part? = nil

local function getOrCreateTestPlayer(): Player
	local player: Player? = Players:GetPlayers()[1]
	if not player then
		local waitStart = os.clock()
		while #Players:GetPlayers() == 0 and (os.clock() - waitStart < 2) do
			task.wait(0.2)
		end
		player = Players:GetPlayers()[1]
	end

	if player then
		local charStart = os.clock()
		while not player.Character and (os.clock() - charStart < 10) do
			task.wait(0.2)
		end
		if player.Character then
			local hrp = player.Character:WaitForChild("HumanoidRootPart", 5)
			local hum = player.Character:FindFirstChildOfClass("Humanoid")
			if hrp and hum and hum.Health > 0 then
				return player
			end
		end
	end

	-- Fallback dummy character if no real player character is available
	local dummyChar = Instance.new("Model")
	dummyChar.Name = "TestDummyPlayer"

	local hrp = Instance.new("Part")
	hrp.Name = "HumanoidRootPart"
	hrp.Size = Vector3.new(2, 2, 1)
	hrp.Position = Vector3.new(0, 3, 0)
	hrp.Anchored = true
	hrp.Parent = dummyChar
	dummyChar.PrimaryPart = hrp

	local hum = Instance.new("Humanoid")
	hum.MaxHealth = 1000
	hum.Health = 1000
	hum.Parent = dummyChar

	dummyChar.Parent = testFolder
	createdDummyChar = dummyChar

	return ({
		Character = dummyChar,
	} :: any) :: Player
end

local function ensureFloorNear(pos: Vector3)
	if testFloor and testFloor.Parent then
		return
	end
	local floor = Instance.new("Part")
	floor.Name = "TestFloor"
	floor.Size = Vector3.new(200, 2, 200)
	floor.Position = Vector3.new(pos.X, pos.Y - 4, pos.Z)
	floor.Anchored = true
	floor.CanCollide = true
	floor.Parent = testFolder
	testFloor = floor
end

local function findClearSpawnCFrame(char: Model, charRoot: BasePart, desiredDist: number): CFrame
	local rayParams = RaycastParams.new()
	rayParams.FilterType = Enum.RaycastFilterType.Exclude
	rayParams.FilterDescendantsInstances = { char, testFolder }

	local directions = {
		Vector3.new(0, 0, 1),
		Vector3.new(0, 0, -1),
		Vector3.new(1, 0, 0),
		Vector3.new(-1, 0, 0),
	}

	for _, dir in ipairs(directions) do
		local horizHit = Workspace:Raycast(charRoot.Position, dir * (desiredDist + 2), rayParams)
		if not horizHit then
			local checkOrigin = charRoot.Position + dir * desiredDist + Vector3.new(0, 2, 0)
			local groundHit = Workspace:Raycast(checkOrigin, Vector3.new(0, -20, 0), rayParams)
			if groundHit then
				return CFrame.new(groundHit.Position + Vector3.new(0, 3, 0))
			end
		end
	end

	ensureFloorNear(charRoot.Position)
	return CFrame.new(charRoot.Position + Vector3.new(0, 0, desiredDist))
end

local function verifyEnemyGeometry(enemy: Model)
	local primary = enemy.PrimaryPart
	assert(primary ~= nil, "Enemy model has no PrimaryPart")

	local connected: { [Instance]: boolean } = { [primary] = true }
	for _, part in ipairs(primary:GetConnectedParts(true)) do
		connected[part] = true
	end

	for _, desc in ipairs(enemy:GetDescendants()) do
		if desc:IsA("BasePart") then
			assert(
				connected[desc] == true,
				string.format("Part '%s' is not welded to PrimaryPart", desc.Name)
			)
		end
	end

	local _, size = enemy:GetBoundingBox()
	local maxLimit = (Config :: any).MAX_MODEL_SIZE or 100
	assert(size.X > 0 and size.Y > 0 and size.Z > 0, "Enemy bounding box must be non-zero")
	assert(
		size.X <= maxLimit and size.Y <= maxLimit and size.Z <= maxLimit,
		"Enemy bounding box exceeds limit"
	)
end

local testPlayer = getOrCreateTestPlayer()

local function getCharacterParts(): (Model, BasePart, Humanoid)
	local char = testPlayer.Character
	assert(char ~= nil, "Test player has no Character")
	local charRoot = (char:FindFirstChild("HumanoidRootPart") or char.PrimaryPart) :: BasePart?
	assert(charRoot ~= nil, "Test character has no HumanoidRootPart")
	local charHumanoid = char:FindFirstChildOfClass("Humanoid")
	assert(charHumanoid ~= nil, "Test character has no Humanoid")
	return char, charRoot, charHumanoid
end

local function testChaserMovesTowardPlayer()
	local entry = EnemyCatalog.get("Chaser")
	assert(entry ~= nil, "Could not find Chaser entry in catalog")

	local chaseVariant = Variants.get("Chase")
	assert(chaseVariant ~= nil, "Could not find Chase variant")

	local char, charRoot, charHumanoid = getCharacterParts()
	if charHumanoid.Health < 50 then
		charHumanoid.Health = charHumanoid.MaxHealth
	end

	local wave = { healthMultiplier = 1, speedMultiplier = 1 }
	local enemy = EnemyFactory.create(entry, wave)
	enemy.Parent = testFolder
	verifyEnemyGeometry(enemy)

	local enemyRoot = (enemy:FindFirstChild("HumanoidRootPart") or enemy.PrimaryPart) :: BasePart?
	assert(enemyRoot ~= nil, "Enemy has no HumanoidRootPart")

	enemy:PivotTo(findClearSpawnCFrame(char, charRoot, 15))
	enemyRoot.AssemblyLinearVelocity = Vector3.zero

	local initialDist = (enemyRoot.Position - charRoot.Position).Magnitude
	local players = { testPlayer }
	local startTime = os.clock()
	local moved = false

	while os.clock() - startTime < 4 do
		chaseVariant.step(enemy, entry, players, 0.2)
		task.wait(0.2)

		local currentDist = (enemyRoot.Position - charRoot.Position).Magnitude
		if currentDist < initialDist - 1 then
			moved = true
			break
		end
	end

	enemy:Destroy()

	assert(moved, "Chaser did not move toward player")
	assert(charHumanoid.Health > 0, "Player died during chaser test")

	print("PIPELINE_PASS: chaser-moves-toward-player")
end

local function testShooterHurtsPlayer()
	local entry = EnemyCatalog.get("Shooter")
	assert(entry ~= nil, "Could not find Shooter entry in catalog")

	local shootVariant = Variants.get("Shoot")
	assert(shootVariant ~= nil, "Could not find Shoot variant")

	local char, charRoot, charHumanoid = getCharacterParts()
	if charHumanoid.Health < 50 then
		charHumanoid.Health = charHumanoid.MaxHealth
	end

	local wave = { healthMultiplier = 1, speedMultiplier = 1 }
	local enemy = EnemyFactory.create(entry, wave)
	enemy.Parent = testFolder
	verifyEnemyGeometry(enemy)

	local enemyRoot = (enemy:FindFirstChild("HumanoidRootPart") or enemy.PrimaryPart) :: BasePart?
	assert(enemyRoot ~= nil, "Enemy has no HumanoidRootPart")

	enemy:PivotTo(findClearSpawnCFrame(char, charRoot, 12))
	enemyRoot.AssemblyLinearVelocity = Vector3.zero

	local initialHealth = charHumanoid.Health
	local players = { testPlayer }
	local startTime = os.clock()
	local damaged = false

	while os.clock() - startTime < 6 do
		shootVariant.step(enemy, entry, players, 0.2)
		task.wait(0.2)

		if charHumanoid.Health < initialHealth then
			damaged = true
			break
		end
	end

	enemy:Destroy()

	for _, obj in ipairs(Workspace:GetChildren()) do
		if obj.Name == "EnemyProjectile" then
			obj:Destroy()
		end
	end

	assert(damaged, "Shooter did not damage player")
	assert(charHumanoid.Health > 0, "Player died during shooter test")

	print("PIPELINE_PASS: shooter-hurts-player")
end

local tests = {
	{ name = "chaser-moves-toward-player", fn = testChaserMovesTowardPlayer },
	{ name = "shooter-hurts-player", fn = testShooterHurtsPlayer },
}

for _, test in ipairs(tests) do
	local ok, err = pcall(test.fn)
	if not ok then
		print(string.format("PIPELINE_FAIL: %s: %s", test.name, tostring(err)))
	end
end

-- Restore real player health so subsequent tests start cleanly
if
	not createdDummyChar
	and testPlayer
	and typeof(testPlayer) == "Instance"
	and testPlayer:IsA("Player")
then
	local char = testPlayer.Character
	if char then
		local hum = char:FindFirstChildOfClass("Humanoid")
		if hum and hum.Health > 0 then
			hum.Health = hum.MaxHealth
		end
	end
end

testFolder:Destroy()

Workspace:SetAttribute("TestDone_VariantEnemyTest", true)
print("PIPELINE_DONE")
