--!strict
local Players = game:GetService("Players")
local CollectionService = game:GetService("CollectionService")
local Workspace = game:GetService("Workspace")
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))

if not Workspace:GetAttribute("PipelineTestMode") then
	return
end

local function safeRunTest(name: string, testFunc: () -> ())
	local success, err = pcall(testFunc)
	if success then
		print("PIPELINE_PASS: " .. name)
	else
		print("PIPELINE_FAIL: " .. name .. ": " .. tostring(err))
	end
end

local createdDummies: { Model } = {}

local function createTestEnemy(pos: Vector3): Model
	local model = Instance.new("Model")
	model.Name = "CombatTestDummy"
	CollectionService:AddTag(model, Config.ENEMY_TAG)

	local hrp = Instance.new("Part")
	hrp.Name = "HumanoidRootPart"
	hrp.Anchored = true
	hrp.CanCollide = false
	hrp.Size = Vector3.new(2, 2, 1)
	hrp.CFrame = CFrame.new(pos)
	hrp.Parent = model
	model.PrimaryPart = hrp

	local hum = Instance.new("Humanoid")
	hum.MaxHealth = 100
	hum.Health = 100
	hum.Parent = model

	model.Parent = Workspace
	table.insert(createdDummies, model)
	return model
end

local function waitForPlayerAndCharacter(timeoutSeconds: number): (Player?, Model?)
	local deadline = os.clock() + timeoutSeconds
	local player = Players:GetPlayers()[1]
	while not player and os.clock() < deadline do
		task.wait(0.1)
		player = Players:GetPlayers()[1]
	end
	if not player then
		return nil, nil
	end

	local character = player.Character
	while
		(not character or not character:FindFirstChild("HumanoidRootPart"))
		and os.clock() < deadline
	do
		task.wait(0.1)
		character = player.Character
	end
	return player, character
end

local function findSword(player: Player, character: Model): Tool?
	local swordName = Config.Templates.Sword
	local inChar = character:FindFirstChild(swordName)
	if inChar and inChar:IsA("Tool") then
		return inChar
	end
	local backpack = player:FindFirstChildOfClass("Backpack")
	if backpack then
		local inBackpack = backpack:FindFirstChild(swordName)
		if inBackpack and inBackpack:IsA("Tool") then
			return inBackpack
		end
	end
	return nil
end

local player, character = waitForPlayerAndCharacter(15)

safeRunTest("sword-given-on-spawn", function()
	assert(player ~= nil, "No player joined within timeout")
	assert(character ~= nil, "Player character missing within timeout")

	local deadline = os.clock() + 5
	local sword = findSword(player, character)
	while not sword and os.clock() < deadline do
		task.wait(0.1)
		sword = findSword(player, character)
	end
	assert(sword ~= nil, "Sword tool not found in backpack or character")
end)

safeRunTest("sword-damages-enemy-in-range", function()
	assert(player ~= nil and character ~= nil, "Player or character missing")
	local root = character:FindFirstChild("HumanoidRootPart")
	assert(root ~= nil and root:IsA("BasePart"), "Character HumanoidRootPart missing")

	local enemyPos = root.Position + root.CFrame.LookVector * math.min(4, Config.SWORD_RANGE - 1)
	local enemy = createTestEnemy(enemyPos)
	local hum = enemy:FindFirstChild("Humanoid") :: Humanoid

	local sword = findSword(player, character)
	assert(sword ~= nil, "Sword not found")
	sword.Parent = character
	task.wait(0.1)

	local oldHealth = hum.Health
	sword:Activate()
	task.wait(0.2)

	assert(hum.Health < oldHealth, "Enemy health did not decrease after sword activation")
	enemy:Destroy()
end)

safeRunTest("sword-ignores-enemy-out-of-range", function()
	assert(player ~= nil and character ~= nil, "Player or character missing")
	local root = character:FindFirstChild("HumanoidRootPart")
	assert(root ~= nil and root:IsA("BasePart"), "Character HumanoidRootPart missing")

	local enemyPos = root.Position + root.CFrame.LookVector * (Config.SWORD_RANGE + 10)
	local enemy = createTestEnemy(enemyPos)
	local hum = enemy:FindFirstChild("Humanoid") :: Humanoid

	local sword = findSword(player, character)
	assert(sword ~= nil, "Sword not found")
	sword.Parent = character

	task.wait(Config.SWORD_COOLDOWN + 0.1)
	local oldHealth = hum.Health
	sword:Activate()
	task.wait(0.2)

	assert(hum.Health == oldHealth, "Enemy health decreased even though it was out of range")
	enemy:Destroy()
end)

safeRunTest("kill-adds-score", function()
	assert(player ~= nil and character ~= nil, "Player or character missing")
	local root = character:FindFirstChild("HumanoidRootPart")
	assert(root ~= nil and root:IsA("BasePart"), "Character HumanoidRootPart missing")

	local enemyPos = root.Position + root.CFrame.LookVector * math.min(4, Config.SWORD_RANGE - 1)
	local enemy = createTestEnemy(enemyPos)
	local hum = enemy:FindFirstChild("Humanoid") :: Humanoid
	hum.Health = 1

	local ls = player:WaitForChild("leaderstats", 5)
	assert(ls ~= nil, "leaderstats missing")
	local kills = ls:WaitForChild(Config.KILL_STAT_NAME, 5)
	assert(kills ~= nil and kills:IsA("IntValue"), "Kills IntValue missing")
	local oldKills = kills.Value

	local sword = findSword(player, character)
	assert(sword ~= nil, "Sword not found")
	sword.Parent = character

	task.wait(Config.SWORD_COOLDOWN + 0.1)
	sword:Activate()
	task.wait(0.3)

	assert(kills.Value == oldKills + 1, "Kill score did not increment after enemy death")
	enemy:Destroy()
end)

for _, dummy in ipairs(createdDummies) do
	if dummy.Parent then
		dummy:Destroy()
	end
end

Workspace:SetAttribute("TestDone_CombatTest", true)
print("PIPELINE_DONE")
