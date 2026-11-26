--!strict
--[[
FILE: src/server/WaveService.server.luau
OWNER TASK: wave-core-v2
KIND: core
PURPOSE: Reworks WaveService to run mode-driven waves in the chosen arena synchronized with MatchService's MatchState, and updates CoreTest to validate wave start, enemy counts, kill tracking, and enemy chasing.
USES: Config, Catalog/Waves, Catalog/Enemies, Catalog/Modes, Variants, EnemyFactory
VALUES USED: ENEMIES_FOLDER_NAME, STAT_KILLS, ATTR_WAVE, ATTR_ENEMIES_LEFT, ATTR_WAVE_TOTAL, ATTR_STATE, STATE_WAITING, ARENAS_FOLDER_NAME, DEFAULT_ARENA, ARENA_NAME, ENEMY_SPAWNS_NAME, TAG_ENEMY_SPAWN, ATTR_MATCH_STATE, MATCH_ROUND, ATTR_MODE_ID, DEFAULT_MODE, ATTR_ARENA_ID, STATE_WON, MATCH_LOBBY, FIRST_WAVE_DELAY, STATE_IN_WAVE, ATTR_ENEMY_ID, STATE_INTERMISSION, INTERMISSION_SECONDS, STATE_LOST
HOW TO CHANGE: Adjust wave timing values in Config/Wave.luau, mode multipliers or wave lists in Catalog/Modes/, or arena spawns in Catalog/Arenas/; WaveService timing constants are at the top of WaveService.server.luau.
HOW TO ADD: Add new modes to Catalog/Modes/ or arenas to Catalog/Arenas/ and WaveService will automatically resolve their wave sequences, multipliers, endless scaling, and arena spawn parts.
]]
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local WaveCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Waves"))
local EnemyCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Enemies"))
local ModeCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Modes"))
local Variants = require(Shared:WaitForChild("Variants"))
local EnemyFactory = require(Shared:WaitForChild("EnemyFactory"))

local POLL_SECONDS: number = 0.2 -- State polling interval (seconds)
local AI_STEP_SECONDS: number = 0.2 -- Enemy variant step interval (seconds)
local CORPSE_CLEANUP_SECONDS: number = 1.5 -- Delay before destroying defeated enemy model (seconds)
local CHAR_WAIT_SECONDS: number = 3 -- Max wait for player characters to spawn before wave (seconds)
local TEST_GATE_WAIT_SECONDS: number = 20 -- Max wait per test gate in PipelineTestMode (seconds)
local SPAWN_HEIGHT_OFFSET: number = 3 -- Vertical offset above spawn part when placing enemies (studs)

Players.CharacterAutoLoads = false

local enemiesFolder: Folder
local existingEnemiesFolder = Workspace:FindFirstChild(Config.ENEMIES_FOLDER_NAME)
if existingEnemiesFolder and existingEnemiesFolder:IsA("Folder") then
	enemiesFolder = existingEnemiesFolder
else
	local folder = Instance.new("Folder")
	folder.Name = Config.ENEMIES_FOLDER_NAME
	folder.Parent = Workspace
	enemiesFolder = folder
end

local activeEnemyEntries: { [Model]: any } = {}

local function setupPlayer(player: Player)
	local leaderstats = player:FindFirstChild("leaderstats")
	if not leaderstats then
		leaderstats = Instance.new("Folder")
		leaderstats.Name = "leaderstats"
		leaderstats.Parent = player
	end

	local kills = leaderstats:FindFirstChild(Config.STAT_KILLS)
	if not kills then
		kills = Instance.new("IntValue")
		kills.Name = Config.STAT_KILLS
		kills.Value = 0
		kills.Parent = leaderstats
	end
end

for _, player in ipairs(Players:GetPlayers()) do
	setupPlayer(player)
end
Players.PlayerAdded:Connect(setupPlayer)

local function isPlayerAlive(player: Player): boolean
	local char = player.Character
	if not char or not char:IsDescendantOf(Workspace) then
		return false
	end
	local hum = char:FindFirstChildOfClass("Humanoid")
	return hum ~= nil and hum.Health > 0
end

local function loadDeadPlayers()
	for _, player in ipairs(Players:GetPlayers()) do
		if isPlayerAlive(player) then
			continue
		end
		task.spawn(function()
			pcall(function()
				player:LoadCharacter()
			end)
		end)
	end
end

local function clearEnemies()
	table.clear(activeEnemyEntries)
	enemiesFolder:ClearAllChildren()
end

local function resetToWaiting()
	clearEnemies()
	Workspace:SetAttribute(Config.ATTR_WAVE, 0)
	Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, 0)
	Workspace:SetAttribute(Config.ATTR_WAVE_TOTAL, 0)
	Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_WAITING)
end

local function getSpawnParts(arenaId: string): { BasePart }
	local spawnParts: { BasePart } = {}

	local arenasFolder = Workspace:FindFirstChild(Config.ARENAS_FOLDER_NAME)
	local arena: Instance? = if arenasFolder then arenasFolder:FindFirstChild(arenaId) else nil
	if not arena and arenasFolder then
		arena = arenasFolder:FindFirstChild(Config.DEFAULT_ARENA)
	end
	if not arena then
		arena = Workspace:FindFirstChild(Config.ARENA_NAME)
	end

	if arena then
		local folder = arena:FindFirstChild(Config.ENEMY_SPAWNS_NAME)
		if folder then
			for _, child in ipairs(folder:GetChildren()) do
				if
					child:IsA("BasePart")
					and CollectionService:HasTag(child, Config.TAG_ENEMY_SPAWN)
				then
					table.insert(spawnParts, child)
				end
			end
			if #spawnParts == 0 then
				for _, child in ipairs(folder:GetChildren()) do
					if child:IsA("BasePart") then
						table.insert(spawnParts, child)
					end
				end
			end
		end
	end

	table.sort(spawnParts, function(a, b)
		return a.Name < b.Name
	end)

	return spawnParts
end

local function scaleEnemyEntry(entry: any, damageMultiplier: number): any
	local scaledEntry = table.clone(entry)
	if type(entry.params) == "table" then
		local scaledParams = {}
		for k, v in pairs(entry.params) do
			if type(v) == "number" and string.sub(string.lower(tostring(k)), -6) == "damage" then
				scaledParams[k] = v * damageMultiplier
			else
				scaledParams[k] = v
			end
		end
		scaledEntry.params = scaledParams
	end
	return scaledEntry
end

local function waitWhileRound(seconds: number): boolean
	local deadline = os.clock() + seconds
	while os.clock() < deadline do
		if Workspace:GetAttribute(Config.ATTR_MATCH_STATE) ~= Config.MATCH_ROUND then
			return false
		end
		task.wait(POLL_SECONDS)
	end
	return Workspace:GetAttribute(Config.ATTR_MATCH_STATE) == Config.MATCH_ROUND
end

local function waitForTestGate(testName: string)
	if not ServerScriptService:FindFirstChild(testName, true) then
		return
	end
	local attrName = "TestDone_" .. testName
	local start = os.clock()
	while not Workspace:GetAttribute(attrName) and (os.clock() - start < TEST_GATE_WAIT_SECONDS) do
		if Workspace:GetAttribute(Config.ATTR_MATCH_STATE) ~= Config.MATCH_ROUND then
			return
		end
		task.wait(POLL_SECONDS)
	end
end

local function waitForAnyLivingCharacter()
	local charWaitStart = os.clock()
	while os.clock() - charWaitStart < CHAR_WAIT_SECONDS do
		if Workspace:GetAttribute(Config.ATTR_MATCH_STATE) ~= Config.MATCH_ROUND then
			return
		end
		for _, p in ipairs(Players:GetPlayers()) do
			if p.Character and p.Character:FindFirstChild("HumanoidRootPart") then
				return
			end
		end
		task.wait(POLL_SECONDS)
	end
end

local function resolveMode(): any
	local modeIdAttr = Workspace:GetAttribute(Config.ATTR_MODE_ID)
	local modeId = if type(modeIdAttr) == "string" and modeIdAttr ~= ""
		then modeIdAttr
		else Config.DEFAULT_MODE
	local mode = ModeCatalog.get(modeId)
	if not mode then
		mode = ModeCatalog.get(Config.DEFAULT_MODE)
	end
	if not mode then
		local allModes = ModeCatalog.all()
		mode = allModes[1]
	end
	return mode
end

local function resolveArenaId(): string
	local arenaIdAttr = Workspace:GetAttribute(Config.ATTR_ARENA_ID)
	if type(arenaIdAttr) == "string" and arenaIdAttr ~= "" then
		return arenaIdAttr
	end
	return Config.DEFAULT_ARENA
end

resetToWaiting()

task.spawn(function()
	while true do
		resetToWaiting()

		-- Wait until MatchService enters the Round state
		while Workspace:GetAttribute(Config.ATTR_MATCH_STATE) ~= Config.MATCH_ROUND do
			task.wait(POLL_SECONDS)
		end

		local mode = resolveMode()
		local arenaId = resolveArenaId()
		if not mode or type(mode.waveIds) ~= "table" or #mode.waveIds == 0 then
			Workspace:SetAttribute(Config.ATTR_WAVE_TOTAL, 0)
			Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_WON)
			while Workspace:GetAttribute(Config.ATTR_MATCH_STATE) ~= Config.MATCH_LOBBY do
				task.wait(POLL_SECONDS)
			end
			continue
		end

		local isEndless = mode.endless == true
		local endlessGrowth = if type(mode.endlessGrowth) == "number" then mode.endlessGrowth else 0
		local waveIds: { string } = mode.waveIds
		local totalConfiguredWaves = #waveIds

		Workspace:SetAttribute(
			Config.ATTR_WAVE_TOTAL,
			if isEndless then 0 else totalConfiguredWaves
		)

		-- Pipeline Test Mode Gate Wait (before first wave delay)
		if Workspace:GetAttribute("PipelineTestMode") then
			waitForTestGate("CombatTest")
			waitForTestGate("VariantEnemyTest")
		end

		if Workspace:GetAttribute(Config.ATTR_MATCH_STATE) ~= Config.MATCH_ROUND then
			continue
		end

		if not waitWhileRound(Config.FIRST_WAVE_DELAY) then
			continue
		end

		local gameLost = false
		local gameWon = false
		local abortedToLobby = false
		local waveIndex = 0

		while true do
			waveIndex += 1

			if Workspace:GetAttribute(Config.ATTR_MATCH_STATE) ~= Config.MATCH_ROUND then
				abortedToLobby = true
				break
			end

			if #Players:GetPlayers() == 0 then
				gameLost = true
				break
			end

			if not isEndless and waveIndex > totalConfiguredWaves then
				gameWon = true
				break
			end

			local repeatCount = if waveIndex > totalConfiguredWaves
				then waveIndex - totalConfiguredWaves
				else 0
			local waveId = if waveIndex <= totalConfiguredWaves
				then waveIds[waveIndex]
				else waveIds[totalConfiguredWaves]
			local baseWave = WaveCatalog.get(waveId)
			if not baseWave then
				if not isEndless and waveIndex >= totalConfiguredWaves then
					gameWon = true
					break
				end
				continue
			end

			local growthOffset = repeatCount * endlessGrowth
			local effectiveHealthMult = (baseWave.healthMultiplier or 1)
				* ((mode.healthMultiplier or 1) + growthOffset)
			local effectiveSpeedMult = (baseWave.speedMultiplier or 1)
				* ((mode.speedMultiplier or 1) + growthOffset)
			local effectiveDamageMult = (mode.damageMultiplier or 1) + growthOffset

			local scaledWave = {
				id = baseWave.id,
				order = waveIndex,
				groups = baseWave.groups,
				healthMultiplier = effectiveHealthMult,
				speedMultiplier = effectiveSpeedMult,
			}

			Workspace:SetAttribute(Config.ATTR_WAVE, waveIndex)

			-- Load players with no living character (living players are not reloaded)
			loadDeadPlayers()
			waitForAnyLivingCharacter()

			if Workspace:GetAttribute(Config.ATTR_MATCH_STATE) ~= Config.MATCH_ROUND then
				abortedToLobby = true
				break
			end

			clearEnemies()

			local spawnParts = getSpawnParts(arenaId)
			local currentEnemiesAlive = 0
			local spawnIndex = 1

			for _, group in ipairs(baseWave.groups) do
				local baseEntry = EnemyCatalog.get(group.id)
				if not baseEntry then
					continue
				end

				for _ = 1, group.count do
					local scaledEntry = scaleEnemyEntry(baseEntry, effectiveDamageMult)
					local enemyModel = EnemyFactory.create(scaledEntry, scaledWave)
					activeEnemyEntries[enemyModel] = scaledEntry

					enemyModel.Destroying:Once(function()
						activeEnemyEntries[enemyModel] = nil
					end)

					local spawnPart = if #spawnParts > 0 then spawnParts[spawnIndex] else nil
					spawnIndex = if #spawnParts > 0 then (spawnIndex % #spawnParts) + 1 else 1

					if spawnPart then
						enemyModel:PivotTo(
							spawnPart.CFrame + Vector3.new(0, SPAWN_HEIGHT_OFFSET, 0)
						)
					else
						enemyModel:PivotTo(CFrame.new(0, SPAWN_HEIGHT_OFFSET, 0))
					end

					enemyModel.Parent = enemiesFolder
					currentEnemiesAlive += 1

					local humanoid = enemyModel:FindFirstChildOfClass("Humanoid")
					if humanoid then
						local diedProcessed = false
						humanoid.Died:Connect(function()
							if diedProcessed then
								return
							end
							diedProcessed = true

							local creator = humanoid:FindFirstChild("creator")
							if
								creator
								and creator:IsA("ObjectValue")
								and creator.Value
								and creator.Value:IsA("Player")
							then
								local killer = creator.Value :: Player
								local ls = killer:FindFirstChild("leaderstats")
								if ls then
									local killsVal = ls:FindFirstChild(Config.STAT_KILLS)
									if killsVal and killsVal:IsA("IntValue") then
										killsVal.Value += 1
									end
								end
							end

							currentEnemiesAlive = math.max(0, currentEnemiesAlive - 1)
							Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, currentEnemiesAlive)

							task.delay(CORPSE_CLEANUP_SECONDS, function()
								if enemyModel and enemyModel.Parent then
									enemyModel:Destroy()
								end
							end)
						end)
					end
				end
			end

			Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, currentEnemiesAlive)
			Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_IN_WAVE)

			while currentEnemiesAlive > 0 do
				if Workspace:GetAttribute(Config.ATTR_MATCH_STATE) ~= Config.MATCH_ROUND then
					abortedToLobby = true
					break
				end

				local livingPlayers: { Player } = {}
				for _, player in ipairs(Players:GetPlayers()) do
					if isPlayerAlive(player) then
						table.insert(livingPlayers, player)
					end
				end

				if #livingPlayers == 0 then
					gameLost = true
					break
				end

				local enemyChildren = enemiesFolder:GetChildren()
				for _, enemyObj in ipairs(enemyChildren) do
					if enemyObj:IsA("Model") and enemyObj:IsDescendantOf(Workspace) then
						local hum = enemyObj:FindFirstChildOfClass("Humanoid")
						if hum and hum.Health > 0 then
							local entry = activeEnemyEntries[enemyObj]
							if not entry then
								local enemyId = enemyObj:GetAttribute(Config.ATTR_ENEMY_ID)
								if type(enemyId) == "string" then
									entry = EnemyCatalog.get(enemyId)
								end
							end
							if entry and entry.variant then
								local variant = Variants.get(entry.variant)
								if variant and type(variant.step) == "function" then
									pcall(
										variant.step,
										enemyObj,
										entry,
										livingPlayers,
										AI_STEP_SECONDS
									)
								end
							end
						end
					end
				end

				task.wait(AI_STEP_SECONDS)
			end

			if abortedToLobby or gameLost then
				break
			end

			clearEnemies()

			if not isEndless and waveIndex >= totalConfiguredWaves then
				gameWon = true
				break
			end

			Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_INTERMISSION)
			Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, 0)
			if not waitWhileRound(Config.INTERMISSION_SECONDS) then
				abortedToLobby = true
				break
			end
		end

		if abortedToLobby then
			continue
		end

		clearEnemies()
		Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, 0)
		if gameLost then
			Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_LOST)
		elseif gameWon then
			Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_WON)
		end

		-- Do not restart by itself; wait until MatchService returns MatchState to Lobby
		while Workspace:GetAttribute(Config.ATTR_MATCH_STATE) ~= Config.MATCH_LOBBY do
			task.wait(POLL_SECONDS)
		end
	end
end)
