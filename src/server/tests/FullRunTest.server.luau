--!strict
--[[
FILE: src/server/tests/FullRunTest.server.luau
OWNER TASK: full-run
KIND: test
PURPOSE: Implements the full-run integration test script verifying wave victory, match restart into the next round, and player wipe loss.
USES: Config, Catalog/Waves
VALUES USED: STATE_INTERMISSION, ATTR_STATE, ATTR_WAVE, STATE_WON, ENEMIES_FOLDER_NAME, RESTART_SECONDS, RESULTS_SECONDS, STATE_WAITING, FIRST_WAVE_DELAY, STATE_IN_WAVE, ATTR_ENEMIES_LEFT, STATE_LOST
HOW TO CHANGE: Adjust timeout constants at the top of `src/server/tests/FullRunTest.server.luau` or add/update test assertions inside the three test functions.
HOW TO ADD: none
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

local INITIAL_WAIT_TIMEOUT: number = 60
local WIN_TIMEOUT: number = 90
local KILL_POLL_INTERVAL: number = 0.3
local STATE_POLL_INTERVAL: number = 0.2
local LOST_TIMEOUT: number = 6
local IN_WAVE_WAIT_TIMEOUT: number = 4
local RESTART_BUFFER_SECONDS: number = 6
local FIRST_WAVE_BUFFER_SECONDS: number = 8

local function getOtherTestNames(): { string }
	local namesMap: { [string]: boolean } = {}
	local knownTests = {
		"WorldTest",
		"TemplateTest",
		"EnemyFactoryTest",
		"VariantEnemyTest",
		"CoreTest",
		"CombatTest",
		"RemotesTest",
		"PlayerDataTest",
		"MatchTest",
	}

	for _, name in ipairs(knownTests) do
		if ServerScriptService:FindFirstChild(name, true) then
			namesMap[name] = true
		end
	end

	local parentFolder = script.Parent
	if parentFolder then
		for _, child in ipairs(parentFolder:GetChildren()) do
			if child:IsA("Script") and child.Enabled and child ~= script then
				namesMap[child.Name] = true
			end
		end
	end

	local names: { string } = {}
	for name in pairs(namesMap) do
		table.insert(names, name)
	end
	return names
end

-- Wait for a player and for all other test scripts to complete (max 60 s total)
local otherTestNames = getOtherTestNames()
local waitStart = os.clock()
while os.clock() - waitStart < INITIAL_WAIT_TIMEOUT do
	local playerOk = #Players:GetPlayers() > 0
	local otherTestsDone = true

	for _, name in ipairs(otherTestNames) do
		if not Workspace:GetAttribute("TestDone_" .. name) then
			otherTestsDone = false
			break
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

	local function recordState(stateVal: any)
		if stateVal == Config.STATE_INTERMISSION then
			sawIntermission = true
		end
	end

	local function recordWave(waveVal: any)
		if type(waveVal) == "number" and waveVal > maxWaveSeen then
			maxWaveSeen = waveVal
		end
	end

	recordState(Workspace:GetAttribute(Config.ATTR_STATE))
	recordWave(Workspace:GetAttribute(Config.ATTR_WAVE))

	local stateConn = Workspace:GetAttributeChangedSignal(Config.ATTR_STATE):Connect(function()
		recordState(Workspace:GetAttribute(Config.ATTR_STATE))
	end)
	local waveConn = Workspace:GetAttributeChangedSignal(Config.ATTR_WAVE):Connect(function()
		recordWave(Workspace:GetAttribute(Config.ATTR_WAVE))
	end)

	local start = os.clock()
	while os.clock() - start < WIN_TIMEOUT do
		local currentState = Workspace:GetAttribute(Config.ATTR_STATE)
		recordState(currentState)
		recordWave(Workspace:GetAttribute(Config.ATTR_WAVE))

		if currentState == Config.STATE_WON then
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

		task.wait(KILL_POLL_INTERVAL)
	end

	stateConn:Disconnect()
	waveConn:Disconnect()

	local finalState = Workspace:GetAttribute(Config.ATTR_STATE)
	assert(
		finalState == Config.STATE_WON,
		string.format("Expected State '%s', got '%s'", Config.STATE_WON, tostring(finalState))
	)

	local totalWaves = WaveCatalog.count()
	local finalWave = Workspace:GetAttribute(Config.ATTR_WAVE)
	assert(
		finalWave == totalWaves and maxWaveSeen == totalWaves,
		string.format(
			"Expected Wave %d (max %d), got %s",
			totalWaves,
			maxWaveSeen,
			tostring(finalWave)
		)
	)

	assert(sawIntermission, "Intermission state was not seen during progression")

	print("PIPELINE_PASS: game-reaches-won")
end

local function testGameRestarts()
	local baseRestart = if type(Config.RESTART_SECONDS) == "number"
		then Config.RESTART_SECONDS
		else 4
	local baseResults = if type(Config.RESULTS_SECONDS) == "number"
		then Config.RESULTS_SECONDS
		else 0
	local restartTimeout = math.max(baseRestart, baseResults) + RESTART_BUFFER_SECONDS
	local startRestart = os.clock()
	local reachedWaiting = false

	while os.clock() - startRestart < restartTimeout do
		local currentState = Workspace:GetAttribute(Config.ATTR_STATE)
		local currentWave = Workspace:GetAttribute(Config.ATTR_WAVE)

		if currentState == Config.STATE_WAITING and currentWave == 0 then
			reachedWaiting = true
			break
		end
		task.wait(STATE_POLL_INTERVAL)
	end

	assert(
		reachedWaiting,
		string.format(
			"Game did not return to Waiting with Wave 0 within %.1f s after Won",
			restartTimeout
		)
	)

	local baseFirstWave = if type(Config.FIRST_WAVE_DELAY) == "number"
		then Config.FIRST_WAVE_DELAY
		else 2
	local firstWaveTimeout = baseFirstWave + FIRST_WAVE_BUFFER_SECONDS
	local startFirstWave = os.clock()
	local reachedInWave = false

	while os.clock() - startFirstWave < firstWaveTimeout do
		local currentState = Workspace:GetAttribute(Config.ATTR_STATE)
		if currentState == Config.STATE_IN_WAVE then
			reachedInWave = true
			break
		end
		task.wait(STATE_POLL_INTERVAL)
	end

	assert(
		reachedInWave,
		string.format(
			"Game did not transition to InWave within %.1f s after Waiting",
			firstWaveTimeout
		)
	)

	print("PIPELINE_PASS: game-restarts")
end

local function testGameReachesLost()
	local startWaveWait = os.clock()
	while os.clock() - startWaveWait < IN_WAVE_WAIT_TIMEOUT do
		if Workspace:GetAttribute(Config.ATTR_STATE) == Config.STATE_IN_WAVE then
			break
		end
		task.wait(STATE_POLL_INTERVAL)
	end

	assert(
		Workspace:GetAttribute(Config.ATTR_STATE) == Config.STATE_IN_WAVE,
		"State is not InWave before testing game-reaches-lost"
	)

	for _, player in ipairs(Players:GetPlayers()) do
		local char = player.Character
		if char then
			local hum = char:FindFirstChildOfClass("Humanoid")
			if hum and hum.Health > 0 then
				hum.Health = 0
			end
		end
	end

	local startLost = os.clock()
	local reachedLost = false

	while os.clock() - startLost < LOST_TIMEOUT do
		local state = Workspace:GetAttribute(Config.ATTR_STATE)
		local enemiesLeft = Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT)

		if state == Config.STATE_LOST and enemiesLeft == 0 then
			reachedLost = true
			break
		end
		task.wait(STATE_POLL_INTERVAL)
	end

	assert(
		reachedLost,
		string.format(
			"Expected State '%s' and EnemiesLeft 0 within %d s, got State '%s' and EnemiesLeft %s",
			Config.STATE_LOST,
			LOST_TIMEOUT,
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
