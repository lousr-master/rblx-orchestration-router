--!strict
--[[
FILE: src/server/tests/FullRunTest.server.luau
OWNER TASK: full-run
KIND: test
PURPOSE: Full game end-to-end test covering win, auto-restart, and loss scenarios for the Wave Survival template.
USES: Config, Catalog/Waves
VALUES USED: ATTR_STATE, ATTR_WAVE, STATE_INTERMISSION, STATE_WON, ENEMIES_FOLDER_NAME, RESTART_SECONDS, STATE_WAITING, FIRST_WAVE_DELAY, STATE_IN_WAVE, ATTR_ENEMIES_LEFT, STATE_LOST
HOW TO CHANGE: Modify timeouts (90s win, RESTART_SECONDS+6 restart, FIRST_WAVE_DELAY+8 next wave, 6s loss) or assertions in the three test functions.
HOW TO ADD: N/A - this is the final integration test; new gameplay features should add their own test scripts.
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
local WaveCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Waves"))

-- Initial wait: wait for a player and for other test scripts (max 60 s total)
local startWait = os.clock()
while os.clock() - startWait < 60 do
	local playerOk = #Players:GetPlayers() > 0
	local otherTestsDone = true

	local otherTests = {
		"WorldTest",
		"TemplateTest",
		"EnemyFactoryTest",
		"VariantEnemyTest",
		"CoreTest",
		"CombatTest",
	}

	for _, name in ipairs(otherTests) do
		if ServerScriptService:FindFirstChild(name, true) then
			if not Workspace:GetAttribute("TestDone_" .. name) then
				otherTestsDone = false
				break
			end
		end
	end

	if playerOk and otherTestsDone then
		break
	end

	task.wait(0.5)
end

local function testGameReachesWon()
	local sawIntermission = false
	local maxWaveSeen = 0
	local start = os.clock()

	while os.clock() - start < 90 do
		local currentState = Workspace:GetAttribute(Config.ATTR_STATE)
		local currentWave = Workspace:GetAttribute(Config.ATTR_WAVE)
		if type(currentWave) == "number" and currentWave > maxWaveSeen then
			maxWaveSeen = currentWave
		end

		if currentState == Config.STATE_INTERMISSION then
			sawIntermission = true
		elseif currentState == Config.STATE_WON then
			break
		end

		local enemiesFolder = Workspace:FindFirstChild(Config.ENEMIES_FOLDER_NAME)
		if enemiesFolder then
			for _, child in ipairs(enemiesFolder:GetChildren()) do
				if child:IsA("Model") then
					local hum = child:FindFirstChildOfClass("Humanoid")
					if hum and hum.Health > 0 then
						hum.Health = 0
					end
				end
			end
		end

		task.wait(0.3)
	end

	local finalState = Workspace:GetAttribute(Config.ATTR_STATE)
	assert(
		finalState == Config.STATE_WON,
		string.format("Expected State '%s', got '%s'", Config.STATE_WON, tostring(finalState))
	)

	local totalWaves = WaveCatalog.count()
	assert(
		maxWaveSeen == totalWaves,
		string.format("Expected max wave %d, got %d", totalWaves, maxWaveSeen)
	)

	assert(sawIntermission, "Intermission state was not seen during progression")

	print("PIPELINE_PASS: game-reaches-won")
end

local function testGameRestarts()
	local restartTimeout = (Config.RESTART_SECONDS or 4) + 6
	local startRestart = os.clock()
	local reachedWaiting = false

	while os.clock() - startRestart < restartTimeout do
		local currentState = Workspace:GetAttribute(Config.ATTR_STATE)
		local currentWave = Workspace:GetAttribute(Config.ATTR_WAVE)

		if currentState == Config.STATE_WAITING and currentWave == 0 then
			reachedWaiting = true
			break
		end
		task.wait(0.2)
	end

	assert(
		reachedWaiting,
		string.format(
			"Game did not return to Waiting with Wave 0 within %f seconds after Won",
			restartTimeout
		)
	)

	local firstWaveTimeout = (Config.FIRST_WAVE_DELAY or 2) + 8
	local startFirstWave = os.clock()
	local reachedInWave = false

	while os.clock() - startFirstWave < firstWaveTimeout do
		local currentState = Workspace:GetAttribute(Config.ATTR_STATE)
		if currentState == Config.STATE_IN_WAVE then
			reachedInWave = true
			break
		end
		task.wait(0.2)
	end

	assert(
		reachedInWave,
		string.format(
			"Game did not transition to InWave within %f seconds after Waiting",
			firstWaveTimeout
		)
	)

	print("PIPELINE_PASS: game-restarts")
end

local function testGameReachesLost()
	-- Ensure we are in InWave state before proceeding
	local startWaveWait = os.clock()
	while os.clock() - startWaveWait < 10 do
		if Workspace:GetAttribute(Config.ATTR_STATE) == Config.STATE_IN_WAVE then
			break
		end
		task.wait(0.2)
	end

	assert(
		Workspace:GetAttribute(Config.ATTR_STATE) == Config.STATE_IN_WAVE,
		"State is not InWave before testing game-reaches-lost"
	)

	-- Kill all living players
	for _, player in ipairs(Players:GetPlayers()) do
		local char = player.Character
		if char then
			local hum = char:FindFirstChildOfClass("Humanoid")
			if hum and hum.Health > 0 then
				hum.Health = 0
			end
		end
	end

	-- Check for Lost state within 6 s
	local startLost = os.clock()
	local reachedLost = false

	while os.clock() - startLost < 6 do
		local state = Workspace:GetAttribute(Config.ATTR_STATE)
		local enemiesLeft = Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT)

		if state == Config.STATE_LOST and enemiesLeft == 0 then
			reachedLost = true
			break
		end
		task.wait(0.2)
	end

	assert(
		reachedLost,
		string.format(
			"Expected State '%s' and EnemiesLeft 0 within 6 s, got State '%s' and EnemiesLeft %s",
			Config.STATE_LOST,
			tostring(Workspace:GetAttribute(Config.ATTR_STATE)),
			tostring(Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT))
		)
	)

	print("PIPELINE_PASS: game-reaches-lost")
end

local tests = {
	{ name = "game-reaches-won", fn = testGameReachesWon },
	{ name = "game-restarts", fn = testGameRestarts },
	{ name = "game-reaches-lost", fn = testGameReachesLost },
}

for _, test in ipairs(tests) do
	local ok, err = pcall(test.fn)
	if not ok then
		print(string.format("PIPELINE_FAIL: %s: %s", test.name, tostring(err)))
	end
end

Workspace:SetAttribute("TestDone_FullRunTest", true)
print("PIPELINE_DONE")
