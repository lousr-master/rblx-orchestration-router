--!strict
if not game:GetService("Workspace"):GetAttribute("PipelineTestMode") then
	return
end

local Players = game:GetService("Players")
local CollectionService = game:GetService("CollectionService")
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))

local function safeRunTest(name: string, testFunc: () -> ())
	local success, err = pcall(testFunc)
	if success then
		print("PIPELINE_PASS: " .. name)
	else
		print("PIPELINE_FAIL: " .. name .. ": " .. tostring(err))
	end
end

local function createDummy(pos: Vector3): Model
	local enemy = Instance.new("Model")
	enemy.Name = "EnemyDummy"
	CollectionService:AddTag(enemy, Config.ENEMY_TAG)

	local hrp = Instance.new("Part")
	hrp.Name = "HumanoidRootPart"
	hrp.Size = Vector3.new(2, 2, 1)
	hrp.CFrame = CFrame.new(pos)
	hrp.Parent = enemy
	enemy.PrimaryPart = hrp

	local hum = Instance.new("Humanoid")
	hum.MaxHealth = 100
	hum.Health = 100
	hum.Parent = enemy

	enemy.Parent = workspace
	return enemy
end

-- Wait for a player to be available
local player = Players:GetPlayers()[1]
local timeout = 0
while not player and timeout < 10 do
	task.wait(1)
	player = Players:GetPlayers()[1]
	timeout += 1
end

if not player then
	print("PIPELINE_FAIL: CombatTest: No player found")
	print("PIPELINE_DONE")
	return
end

safeRunTest("sword-given-on-spawn", function()
	local char = player.Character or player.CharacterAdded:Wait()
	task.wait(0.5) -- Wait for giveSword
	local sword = player.Backpack:FindFirstChild(Config.SWORD_NAME)
		or char:FindFirstChild(Config.SWORD_NAME)
	assert(sword ~= nil, "Sword not found in backpack or character")
end)

safeRunTest("sword-damages-enemy-in-range", function()
	local char = player.Character
	assert(char and char.PrimaryPart, "Player character missing")

	local dummyPos = char.PrimaryPart.Position + char.PrimaryPart.CFrame.LookVector * 4
	local dummy = createDummy(dummyPos)
	local hum = dummy:FindFirstChild("Humanoid") :: Humanoid

	local sword = player.Backpack:FindFirstChild(Config.SWORD_NAME)
		or char:FindFirstChild(Config.SWORD_NAME)
	assert(sword:IsA("Tool"), "Sword tool missing")

	local initialHealth = hum.Health
	sword.Parent = char -- Equip
	task.wait(0.1)
	sword:Activate()
	task.wait(0.2)

	assert(hum.Health < initialHealth, "Enemy did not take damage. Health: " .. hum.Health)
	dummy:Destroy()
end)

safeRunTest("sword-ignores-enemy-out-of-range", function()
	local char = player.Character
	assert(char and char.PrimaryPart, "Player character missing")

	local dummyPos = char.PrimaryPart.Position
		+ char.PrimaryPart.CFrame.LookVector * (Config.SWORD_RANGE + 5)
	local dummy = createDummy(dummyPos)
	local hum = dummy:FindFirstChild("Humanoid") :: Humanoid

	local sword = char:FindFirstChild(Config.SWORD_NAME)
		or player.Backpack:FindFirstChild(Config.SWORD_NAME)
	assert(sword:IsA("Tool"), "Sword tool missing")

	local initialHealth = hum.Health
	sword.Parent = char
	task.wait(Config.SWORD_COOLDOWN + 0.1) -- Wait for cooldown
	sword:Activate()
	task.wait(0.2)

	assert(hum.Health == initialHealth, "Enemy out of range took damage")
	dummy:Destroy()
end)

safeRunTest("kill-adds-score", function()
	local char = player.Character
	assert(char and char.PrimaryPart, "Player character missing")

	local dummyPos = char.PrimaryPart.Position + char.PrimaryPart.CFrame.LookVector * 4
	local dummy = createDummy(dummyPos)
	local hum = dummy:FindFirstChild("Humanoid") :: Humanoid
	hum.Health = 1 -- Near death

	local ls = player:WaitForChild("leaderstats")
	local kills = ls:WaitForChild(Config.KILL_STAT_NAME) :: IntValue
	local initialKills = kills.Value

	local sword = char:FindFirstChild(Config.SWORD_NAME)
		or player.Backpack:FindFirstChild(Config.SWORD_NAME)
	sword.Parent = char
	task.wait(Config.SWORD_COOLDOWN + 0.1)
	sword:Activate()
	task.wait(0.2)

	assert(kills.Value == initialKills + 1, "Kill score did not increment. Kills: " .. kills.Value)
	dummy:Destroy()
end)

-- Cleanup
for _, dummy in ipairs(workspace:GetChildren()) do
	if dummy.Name == "EnemyDummy" then
		dummy:Destroy()
	end
end

workspace:SetAttribute("TestDone_CombatTest", true)
print("PIPELINE_DONE")
