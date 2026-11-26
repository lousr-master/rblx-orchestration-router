--!strict
--[[
FILE: src/server/tests/CoreTest.server.luau
OWNER TASK: wave-core-v2
KIND: test
PURPOSE: Reworks WaveService to run mode-driven waves in the chosen arena synchronized with MatchService's MatchState, and updates CoreTest to validate wave start, enemy counts, kill tracking, and enemy chasing.
USES: Config, Catalog/Waves, Catalog/Modes
VALUES USED: ATTR_WAVE, ATTR_STATE, ATTR_ENEMIES_LEFT, STATE_IN_WAVE, ATTR_MODE_ID, DEFAULT_MODE, ENEMIES_FOLDER_NAME
HOW TO CHANGE: Adjust wave timing values in Config/Wave.luau, mode multipliers or wave lists in Catalog/Modes/, or arena spawns in Catalog/Arenas/; WaveService timing constants are at the top of WaveService.server.luau.
HOW TO ADD: Add new modes to Catalog/Modes/ or arenas to Catalog/Arenas/ and WaveService will automatically resolve their wave sequences, multipliers, endless scaling, and arena spawn parts.
]]
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

if not Workspace:GetAttribute("PipelineTestMode") then
	return
end

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local WaveCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Waves"))
local ModeCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Modes"))

local WAVE1_WAIT_SECONDS: number = 35
local POLL_SECONDS: number = 0.2
local KILL_WAIT_SECONDS: number = 5
local CHASE_WAIT_SECONDS: number = 4
local MIN_CHASE_PROGRESS: number = 0.5

local wave1Started = false
local wave1Missed = false

local function waitForWave1(): boolean
	local start = os.clock()
	while os.clock() - start < WAVE1_WAIT_SECONDS do
		local currentWave = Workspace:GetAttribute(Config.ATTR_WAVE)
		local currentState = Workspace:GetAttribute(Config.ATTR_STATE)
		local enemiesLeft = Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT)

		if currentWave == 1 and currentState == Config.STATE_IN_WAVE then
			if type(enemiesLeft) == "number" and enemiesLeft > 0 then
				wave1Started = true
				return true
			end
		end

		if type(currentWave) == "number" and currentWave > 1 then
			wave1Missed = true
			return false
		end

		task.wait(POLL_SECONDS)
	end
	return false
end

waitForWave1()

local function testWaveStarts()
	if wave1Missed then
		error("wave 1 was missed")
	end
	assert(wave1Started, "Wave 1 did not start within timeout")
	assert(Workspace:GetAttribute(Config.ATTR_STATE) == Config.STATE_IN_WAVE, "State is not InWave")
	assert(Workspace:GetAttribute(Config.ATTR_WAVE) == 1, "Wave attribute is not 1")
	print("PIPELINE_PASS: wave-starts")
end

local function testEnemyCountMatches()
	if wave1Missed or not wave1Started then
		error("wave 1 was missed")
	end

	local modeIdAttr = Workspace:GetAttribute(Config.ATTR_MODE_ID)
	local modeId = if type(modeIdAttr) == "string" and modeIdAttr ~= ""
		then modeIdAttr
		else Config.DEFAULT_MODE
	local mode = ModeCatalog.get(modeId)
	local firstWaveId = if mode and mode.waveIds then mode.waveIds[1] else "Wave1"

	local wave1 = WaveCatalog.get(firstWaveId)
	if not wave1 then
		local allWaves = WaveCatalog.all()
		wave1 = allWaves[1]
	end
	assert(wave1 ~= nil, "Wave 1 catalog entry not found")

	local expectedCount = 0
	for _, group in ipairs(wave1.groups) do
		expectedCount += group.count
	end

	local enemiesLeft = Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT)
	assert(
		enemiesLeft == expectedCount,
		string.format("Expected EnemiesLeft to be %d, got %s", expectedCount, tostring(enemiesLeft))
	)

	local enemiesFolder = Workspace:FindFirstChild(Config.ENEMIES_FOLDER_NAME)
	assert(enemiesFolder ~= nil, "Enemies folder not found")

	local count = #enemiesFolder:GetChildren()
	assert(
		count == expectedCount,
		string.format("Expected %d enemy models in folder, found %d", expectedCount, count)
	)

	print("PIPELINE_PASS: enemy-count-matches")
end

local function testKillUpdatesCount()
	if wave1Missed or not wave1Started then
		error("wave 1 was missed")
	end

	local enemiesFolder = Workspace:FindFirstChild(Config.ENEMIES_FOLDER_NAME)
	assert(enemiesFolder ~= nil, "Enemies folder not found")

	local initialCount = Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT) :: number
	assert(type(initialCount) == "number" and initialCount > 0, "No enemies active to kill")

	local enemyModel: Model? = nil
	for _, child in ipairs(enemiesFolder:GetChildren()) do
		if child:IsA("Model") then
			local hum = child:FindFirstChildOfClass("Humanoid")
			if hum and hum.Health > 0 then
				enemyModel = child
				break
			end
		end
	end

	assert(enemyModel ~= nil, "No valid living enemy found to kill")
	local hum = enemyModel:FindFirstChildOfClass("Humanoid") :: Humanoid
	hum.Health = 0

	local updated = false
	local start = os.clock()
	while os.clock() - start < KILL_WAIT_SECONDS do
		local currentCount = Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT)
		if currentCount == initialCount - 1 then
			updated = true
			break
		end
		task.wait(POLL_SECONDS)
	end

	assert(
		updated,
		string.format(
			"EnemiesLeft did not decrease from %d to %d after enemy kill",
			initialCount,
			initialCount - 1
		)
	)
	print("PIPELINE_PASS: kill-updates-count")
end

local function testEnemyChasesPlayer()
	if wave1Missed or not wave1Started then
		error("wave 1 was missed")
	end

	local targetPlayer: Player? = nil
	local waitStart = os.clock()
	while os.clock() - waitStart < KILL_WAIT_SECONDS do
		for _, player in ipairs(Players:GetPlayers()) do
			if player.Character and player.Character:FindFirstChild("HumanoidRootPart") then
				targetPlayer = player
				break
			end
		end
		if targetPlayer then
			break
		end
		task.wait(POLL_SECONDS)
	end

	assert(
		targetPlayer ~= nil and targetPlayer.Character ~= nil,
		"No player character found for enemy chase test"
	)
	local charRoot = targetPlayer.Character:FindFirstChild("HumanoidRootPart") :: BasePart
	assert(charRoot ~= nil, "Player character missing HumanoidRootPart")

	local enemiesFolder = Workspace:FindFirstChild(Config.ENEMIES_FOLDER_NAME)
	assert(enemiesFolder ~= nil, "Enemies folder not found")

	local enemyModel: Model? = nil
	for _, child in ipairs(enemiesFolder:GetChildren()) do
		if child:IsA("Model") then
			local hum = child:FindFirstChildOfClass("Humanoid")
			if hum and hum.Health > 0 then
				enemyModel = child
				break
			end
		end
	end

	assert(enemyModel ~= nil, "No living enemy found for chase test")
	local enemyRoot = (
		enemyModel:FindFirstChild("HumanoidRootPart") or enemyModel.PrimaryPart
	) :: BasePart
	assert(enemyRoot ~= nil, "Enemy missing HumanoidRootPart")

	local initialDist = (enemyRoot.Position - charRoot.Position).Magnitude
	local movedCloser = false
	local start = os.clock()

	while os.clock() - start < CHASE_WAIT_SECONDS do
		task.wait(POLL_SECONDS)
		local currentDist = (enemyRoot.Position - charRoot.Position).Magnitude
		if currentDist < initialDist - MIN_CHASE_PROGRESS then
			movedCloser = true
			break
		end
	end

	assert(movedCloser, "Enemy did not get closer to player")
	print("PIPELINE_PASS: enemy-chases-player")
end

local tests = {
	{ name = "wave-starts", fn = testWaveStarts },
	{ name = "enemy-count-matches", fn = testEnemyCountMatches },
	{ name = "kill-updates-count", fn = testKillUpdatesCount },
	{ name = "enemy-chases-player", fn = testEnemyChasesPlayer },
}

for _, test in ipairs(tests) do
	local ok, err = pcall(test.fn)
	if not ok then
		print(string.format("PIPELINE_FAIL: %s: %s", test.name, tostring(err)))
	end
end

Workspace:SetAttribute("TestDone_CoreTest", true)
print("PIPELINE_DONE")
