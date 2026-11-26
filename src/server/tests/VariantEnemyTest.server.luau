--!strict
--[[
FILE: src/server/tests/VariantEnemyTest.server.luau
OWNER TASK: variants-enemy
KIND: test
PURPOSE: Implements Chase and Shoot enemy AI variants and a test script to verify movement and combat logic.
USES: Catalog/Enemies, EnemyFactory, Variants
VALUES USED: none
HOW TO CHANGE: Edit the step logic in Chase.luau for navigation or Shoot.luau for projectile handling; modify projectile speeds or cooldowns in catalog entries.
HOW TO ADD: Create a new ModuleScript in src/shared/Variants/ with a step function to define a new AI behavior, then reference it in an enemy catalog entry.
]]
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")
local Workspace = game:GetService("Workspace")

if not Workspace:GetAttribute("PipelineTestMode") then
	return
end

local Shared = ReplicatedStorage:WaitForChild("Shared")
local EnemyCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Enemies"))
local EnemyFactory = require(Shared:WaitForChild("EnemyFactory"))
local Variants = require(Shared:WaitForChild("Variants"))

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

local function getOrCreateTestPlayer(): Player
	local player = Players:GetPlayers()[1]
	if player and player.Character then
		local hum = player.Character:FindFirstChildOfClass("Humanoid")
		if hum and hum.Health > 0 then
			return player
		end
	end

	local dummyChar = Instance.new("Model")
	dummyChar.Name = "TestDummyPlayer"
	local hrp = Instance.new("Part")
	hrp.Name = "HumanoidRootPart"
	hrp.Position = Vector3.new(0, 5, 0)
	hrp.Anchored = true
	hrp.Parent = dummyChar
	local hum = Instance.new("Humanoid")
	hum.MaxHealth = 1000
	hum.Health = 1000
	hum.Parent = dummyChar
	dummyChar.Parent = testFolder

	return ({ Character = dummyChar } :: any) :: Player
end

local function verifyEnemyGeometry(enemy: Model)
	local primary = enemy.PrimaryPart
	assert(primary ~= nil, "Enemy model has no PrimaryPart")

	for _, desc in ipairs(enemy:GetDescendants()) do
		if desc:IsA("BasePart") and desc ~= primary then
			local connected = false
			for _, part in ipairs(primary:GetConnectedParts(true)) do
				if part == desc then
					connected = true
					break
				end
			end
			assert(connected, string.format("Part '%s' is not joined to PrimaryPart", desc.Name))
		end
	end

	local _, size = enemy:GetBoundingBox()
	local limit = 50
	assert(
		size.X <= limit and size.Y <= limit and size.Z <= limit,
		"Enemy model exceeds bounding box limits"
	)
end

local testPlayer = getOrCreateTestPlayer()

local function testChaserMovesTowardPlayer()
	local entry = EnemyCatalog.get("Chaser")
	assert(entry ~= nil, "Chaser entry missing")
	local variant = Variants.get("Chase")
	assert(variant ~= nil, "Chase variant missing")

	local char = testPlayer.Character
	assert(char ~= nil, "Test character missing")
	local charRoot = char:FindFirstChild("HumanoidRootPart") :: BasePart

	local wave = { healthMultiplier = 1, speedMultiplier = 1 }
	local enemy = EnemyFactory.create(entry, wave)
	enemy.Parent = testFolder
	verifyEnemyGeometry(enemy)

	local enemyRoot = enemy:FindFirstChild("HumanoidRootPart") :: BasePart
	enemy:PivotTo(CFrame.new(charRoot.Position + Vector3.new(20, 0, 0)))

	local startDist = (enemyRoot.Position - charRoot.Position).Magnitude
	local players = { testPlayer }

	for _ = 1, 10 do
		variant.step(enemy, entry, players, 0.2)
		task.wait(0.2)
	end

	local endDist = (enemyRoot.Position - charRoot.Position).Magnitude
	enemy:Destroy()

	assert(endDist < startDist - 1, "Chaser did not move towards player")
	print("PIPELINE_PASS: chaser-moves-toward-player")
end

local function testShooterHurtsPlayer()
	local entry = EnemyCatalog.get("Shooter")
	assert(entry ~= nil, "Shooter entry missing")
	local variant = Variants.get("Shoot")
	assert(variant ~= nil, "Shoot variant missing")

	local char = testPlayer.Character
	assert(char ~= nil, "Test character missing")
	local charRoot = char:FindFirstChild("HumanoidRootPart") :: BasePart
	local hum = char:FindFirstChildOfClass("Humanoid") :: Humanoid
	local startHealth = hum.Health

	local wave = { healthMultiplier = 1, speedMultiplier = 1 }
	local enemy = EnemyFactory.create(entry, wave)
	enemy.Parent = testFolder
	verifyEnemyGeometry(enemy)

	enemy:PivotTo(CFrame.new(charRoot.Position + Vector3.new(10, 0, 0)))

	local players = { testPlayer }
	local damaged = false

	local startTime = os.clock()
	while os.clock() - startTime < 5 do
		variant.step(enemy, entry, players, 0.2)
		task.wait(0.2)
		if hum.Health < startHealth then
			damaged = true
			break
		end
	end

	enemy:Destroy()
	assert(damaged, "Shooter did not damage player")
	print("PIPELINE_PASS: shooter-hurts-player")
end

local function runTests()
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

	testFolder:Destroy()
	Workspace:SetAttribute("TestDone_VariantEnemyTest", true)
	print("PIPELINE_DONE")
end

runTests()
