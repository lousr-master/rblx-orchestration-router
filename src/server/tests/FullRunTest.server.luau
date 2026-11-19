--!strict
local Workspace = game:GetService("Workspace")
local Players = game:GetService("Players")
local ServerScriptService = game:GetService("ServerScriptService")

if not Workspace:GetAttribute("PipelineTestMode") then
	return
end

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

-- Wait for player and other required tests
local function waitForPrerequisites()
	local start = os.clock()
	while #Players:GetPlayers() == 0 and os.clock() - start < 60 do
		task.wait(1)
	end

	local testScripts = { "WorldTest", "CoreTest", "CombatTest" }
	for _, scriptName in ipairs(testScripts) do
		local scriptPath = ServerScriptService:FindFirstChild("Server", true)
		if scriptPath then
			local testsFolder = scriptPath:FindFirstChild("tests")
			if testsFolder and testsFolder:FindFirstChild(scriptName) then
				local attrName = "TestDone_" .. scriptName
				while not Workspace:GetAttribute(attrName) and os.clock() - start < 60 do
					task.wait(0.5)
				end
			end
		end
	end
end

waitForPrerequisites()

local function killAllEnemies()
	local enemiesFolder = Workspace:FindFirstChild(Config.ENEMY_FOLDER_NAME)
	if enemiesFolder then
		for _, enemy in ipairs(enemiesFolder:GetChildren()) do
			local hum = enemy:FindFirstChild("Humanoid") :: Humanoid?
			if hum and hum.Health > 0 then
				hum.Health = 0
			end
		end
	end
end

local function killAllPlayers()
	for _, player in ipairs(Players:GetPlayers()) do
		local char = player.Character
		if char then
			local hum = char:FindFirstChild("Humanoid") :: Humanoid?
			if hum then
				hum.Health = 0
			end
		end
	end
end

safeRunTest("game-reaches-won", function()
	local intermissionSeen = false
	local startTime = os.clock()

	while os.clock() - startTime < 90 do
		local state = Workspace:GetAttribute(Config.ATTR_STATE)
		local wave = Workspace:GetAttribute(Config.ATTR_WAVE)

		if state == Config.STATE_WON then
			assert(wave == Config.TOTAL_WAVES, "Should be at max waves on win")
			assert(intermissionSeen, "Should have seen intermission between waves")
			return
		end

		if state == Config.STATE_INTERMISSION then
			intermissionSeen = true
		end

		if state == Config.STATE_IN_WAVE then
			killAllEnemies()
		end

		task.wait(0.3)
	end

	error("Timed out waiting for STATE_WON")
end)

safeRunTest("game-restarts", function()
	-- After Won, it should go to Waiting (Wave 0) then back to InWave (Wave 1)
	local seenWaiting = false
	local startTime = os.clock()

	while os.clock() - startTime < 30 do
		local state = Workspace:GetAttribute(Config.ATTR_STATE)
		local wave = Workspace:GetAttribute(Config.ATTR_WAVE)

		if state == Config.STATE_WAITING and wave == 0 then
			seenWaiting = true
		end

		if seenWaiting and state == Config.STATE_IN_WAVE and wave == 1 then
			return
		end

		task.wait(0.5)
	end

	error("Game did not restart properly to Wave 1")
end)

safeRunTest("game-reaches-lost", function()
	-- Wait for InWave then kill players
	local startTime = os.clock()
	local killedPlayers = false

	while os.clock() - startTime < 30 do
		local state = Workspace:GetAttribute(Config.ATTR_STATE)

		if state == Config.STATE_IN_WAVE then
			if not killedPlayers then
				killAllPlayers()
				killedPlayers = true
			end
		end

		if state == Config.STATE_LOST then
			local enemiesLeft = Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT)
			assert(enemiesLeft == 0, "Enemies should be cleaned up on loss")
			return
		end

		task.wait(0.5)
	end

	error("Game did not reach STATE_LOST")
end)

Workspace:SetAttribute("TestDone_FullRunTest", true)
print("PIPELINE_DONE")
