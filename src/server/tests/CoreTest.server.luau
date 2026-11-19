--!strict
local Workspace = game:GetService("Workspace")
local Players = game:GetService("Players")

if not Workspace:GetAttribute("PipelineTestMode") then
	return
end

local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local WaveMath = require(Shared:WaitForChild("WaveMath"))

local function safeRunTest(name: string, testFunc: () -> ())
	local success, err = pcall(testFunc)
	if success then
		print("PIPELINE_PASS: " .. name)
	else
		print("PIPELINE_FAIL: " .. name .. ": " .. tostring(err))
	end
end

-- Must have a player for the game logic to proceed
if #Players:GetPlayers() == 0 then
	Players.PlayerAdded:Wait()
end

safeRunTest("wave-starts", function()
	local start = os.clock()
	while Workspace:GetAttribute(Config.ATTR_STATE) ~= Config.STATE_IN_WAVE do
		task.wait(0.5)
		if os.clock() - start > 30 then
			error("Wave did not start within 30s")
		end
	end
	assert(Workspace:GetAttribute(Config.ATTR_WAVE) == 1, "Wave should be 1")
end)

safeRunTest("enemy-count-matches", function()
	local wave = Workspace:GetAttribute(Config.ATTR_WAVE)
	local expected = WaveMath.enemyCount(wave)
	local actual = Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT)
	assert(
		actual == expected,
		"EnemiesLeft " .. tostring(actual) .. " does not match expected " .. tostring(expected)
	)
end)

safeRunTest("kill-updates-count", function()
	local initial = Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT)
	local enemiesFolder = Workspace:FindFirstChild(Config.ENEMY_FOLDER_NAME)
	assert(enemiesFolder, "Enemies folder missing")
	local enemy = enemiesFolder:FindFirstChildWhichIsA("Model")
	assert(enemy, "No enemy found to kill")
	local hum = enemy:FindFirstChild("Humanoid") :: Humanoid
	assert(hum, "Enemy Humanoid missing")

	hum.Health = 0
	local start = os.clock()
	while Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT) >= initial do
		task.wait(0.1)
		if os.clock() - start > 5 then
			error("EnemiesLeft did not decrement")
		end
	end
	assert(
		Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT) == initial - 1,
		"Count incorrect after kill"
	)
end)

safeRunTest("enemy-chases-player", function()
	local enemiesFolder = Workspace:FindFirstChild(Config.ENEMY_FOLDER_NAME)
	local enemy = enemiesFolder:FindFirstChildWhichIsA("Model")
	assert(enemy, "No enemy found for chase test")
	local root = enemy.PrimaryPart
	assert(root, "Enemy PrimaryPart missing")

	local pos1 = root.Position
	task.wait(1)
	local pos2 = root.Position
	local dist = (pos2 - pos1).Magnitude
	assert(dist > 0.1, "Enemy did not move (dist: " .. tostring(dist) .. ")")
end)

Workspace:SetAttribute("TestDone_CoreTest", true)
print("PIPELINE_DONE")
