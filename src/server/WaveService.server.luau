--!strict
--[[
FILE: src/server/WaveService.server.luau
OWNER TASK: wave-core
KIND: core
PURPOSE: Implements the wave state machine (WaveService) and its core test (CoreTest) for the Wave Survival template.
USES: Config, Catalog/Waves, Catalog/Enemies, Variants, EnemyFactory
VALUES USED: ENEMIES_FOLDER_NAME, ATTR_WAVE, ATTR_ENEMIES_LEFT, ATTR_STATE, STATE_WAITING, STAT_KILLS, TAG_ENEMY_SPAWN, ARENA_NAME, ENEMY_SPAWNS_NAME, FIRST_WAVE_DELAY, STATE_IN_WAVE, ATTR_ENEMY_ID, STATE_WON, RESTART_SECONDS, STATE_INTERMISSION, INTERMISSION_SECONDS, STATE_LOST
HOW TO CHANGE: Modify WaveService timings (FIRST_WAVE_DELAY, INTERMISSION_SECONDS, RESTART_SECONDS) in Config/Wave.luau. Adjust spawning logic or enemy AI loop interval in WaveService. Update test timeouts or assertions in CoreTest.
HOW TO ADD: New wave entries are added via Catalog/Waves; WaveService automatically picks them up. New enemy behaviors require a variant in Variants/ and an enemy entry referencing it.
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
local Variants = require(Shared:WaitForChild("Variants"))
local EnemyFactory = require(Shared:WaitForChild("EnemyFactory"))

-- Disable character auto loading as per spec
Players.CharacterAutoLoads = false

-- Create or get Enemies folder
local enemiesFolder = Workspace:FindFirstChild(Config.ENEMIES_FOLDER_NAME) :: Folder?
if not enemiesFolder then
	local folder = Instance.new("Folder")
	folder.Name = Config.ENEMIES_FOLDER_NAME
	folder.Parent = Workspace
	enemiesFolder = folder
end

-- Initialize Workspace attributes
Workspace:SetAttribute(Config.ATTR_WAVE, 0)
Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, 0)
Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_WAITING)

-- Set up leaderstats for players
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

local function loadAllPlayerCharacters()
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

local function getSpawnParts(): { BasePart }
	local spawnParts: { BasePart } = {}
	local tagged = CollectionService:GetTagged(Config.TAG_ENEMY_SPAWN)
	for _, inst in ipairs(tagged) do
		if inst:IsA("BasePart") then
			table.insert(spawnParts, inst)
		end
	end

	if #spawnParts == 0 then
		local arena = Workspace:FindFirstChild(Config.ARENA_NAME)
		if arena then
			local folder = arena:FindFirstChild(Config.ENEMY_SPAWNS_NAME)
			if folder then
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

-- Main Game State Machine Loop
task.spawn(function()
	while true do
		Workspace:SetAttribute(Config.ATTR_WAVE, 0)
		Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, 0)
		Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_WAITING)

		-- Wait until at least 1 player is connected
		while #Players:GetPlayers() == 0 do
			task.wait(0.5)
		end

		-- Load initial characters for waiting state
		loadAllPlayerCharacters()

		-- Allow characters to spawn in Workspace before test gates
		local charReady = false
		local charWaitStart = os.clock()
		while os.clock() - charWaitStart < 3 do
			for _, p in ipairs(Players:GetPlayers()) do
				if p.Character and p.Character:FindFirstChild("HumanoidRootPart") then
					charReady = true
					break
				end
			end
			if charReady then
				break
			end
			task.wait(0.2)
		end

		-- Pipeline Test Mode Gate Wait (inside the loop, before first wave delay)
		if Workspace:GetAttribute("PipelineTestMode") then
			if ServerScriptService:FindFirstChild("CombatTest", true) then
				local start = os.clock()
				while
					not Workspace:GetAttribute("TestDone_CombatTest") and (os.clock() - start < 20)
				do
					task.wait(0.2)
				end
			end

			if ServerScriptService:FindFirstChild("VariantEnemyTest", true) then
				local start = os.clock()
				while
					not Workspace:GetAttribute("TestDone_VariantEnemyTest")
					and (os.clock() - start < 20)
				do
					task.wait(0.2)
				end
			end
		end

		-- First wave delay before starting game loop
		task.wait(Config.FIRST_WAVE_DELAY)

		local waves = WaveCatalog.all()
		local gameLost = false

		for waveIdx, wave in ipairs(waves) do
			if #Players:GetPlayers() == 0 then
				gameLost = true
				break
			end

			Workspace:SetAttribute(Config.ATTR_WAVE, wave.order or waveIdx)

			-- Respawn / load all player characters at start of wave
			loadAllPlayerCharacters()

			-- Allow characters to spawn in Workspace before enemies
			charReady = false
			charWaitStart = os.clock()
			while os.clock() - charWaitStart < 3 do
				for _, p in ipairs(Players:GetPlayers()) do
					if p.Character and p.Character:FindFirstChild("HumanoidRootPart") then
						charReady = true
						break
					end
				end
				if charReady then
					break
				end
				task.wait(0.2)
			end

			-- Clear old enemy models
			(enemiesFolder :: Folder):ClearAllChildren()

			local spawnParts = getSpawnParts()
			local totalEnemiesToSpawn = 0
			for _, group in ipairs(wave.groups) do
				totalEnemiesToSpawn += group.count
			end

			local currentEnemiesAlive = 0
			local spawnIndex = 1

			-- Spawn enemies across spawn parts in turn
			for _, group in ipairs(wave.groups) do
				local entry = EnemyCatalog.get(group.id)
				if not entry then
					continue
				end

				for _ = 1, group.count do
					local enemyModel = EnemyFactory.create(entry, wave)
					local spawnPart = if #spawnParts > 0 then spawnParts[spawnIndex] else nil
					spawnIndex = if #spawnParts > 0 then (spawnIndex % #spawnParts) + 1 else 1

					if spawnPart then
						enemyModel:PivotTo(spawnPart.CFrame + Vector3.new(0, 3, 0))
					else
						enemyModel:PivotTo(CFrame.new(0, 3, 0))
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

							-- Check kill attribution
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

							task.delay(1.5, function()
								if enemyModel and enemyModel.Parent then
									enemyModel:Destroy()
								end
							end)
						end)
					end
				end
			end

			-- Set state attributes after spawning completes so tests don't see 0 enemies
			Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, currentEnemiesAlive)
			Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_IN_WAVE)

			-- Wave Loop
			while currentEnemiesAlive > 0 do
				-- Check living players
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

				-- Step enemy AI variants
				local enemyChildren = (enemiesFolder :: Folder):GetChildren()
				for _, enemyObj in ipairs(enemyChildren) do
					if enemyObj:IsA("Model") and enemyObj:IsDescendantOf(Workspace) then
						local hum = enemyObj:FindFirstChildOfClass("Humanoid")
						if hum and hum.Health > 0 then
							local enemyId = enemyObj:GetAttribute(Config.ATTR_ENEMY_ID)
							if type(enemyId) == "string" then
								local entry = EnemyCatalog.get(enemyId)
								if entry and entry.variant then
									local variant = Variants.get(entry.variant)
									if variant and type(variant.step) == "function" then
										pcall(variant.step, enemyObj, entry, livingPlayers, 0.2)
									end
								end
							end
						end
					end
				end

				task.wait(0.2)
			end

			if gameLost then
				break
			end

			(enemiesFolder :: Folder):ClearAllChildren()

			if waveIdx == #waves then
				Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_WON)
				Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, 0)
				task.wait(Config.RESTART_SECONDS)
			else
				Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_INTERMISSION)
				Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, 0)
				task.wait(Config.INTERMISSION_SECONDS)
			end
		end

		if gameLost then
			(enemiesFolder :: Folder):ClearAllChildren()
			Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_LOST)
			Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, 0)
			task.wait(Config.RESTART_SECONDS)
		end
	end
end)
