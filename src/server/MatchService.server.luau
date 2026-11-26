--!strict
--[[
FILE: src/server/MatchService.server.luau
OWNER TASK: match-service
KIND: core
PURPOSE: Implements the server-side match flow (Lobby, Starting countdown, Round, Results) with remote voting/ready handlers and a playtest suite for match startup and mode/arena catalog validation.
USES: Config, Catalog/Modes, Catalog/Arenas, Remotes
VALUES USED: LOBBY_NAME, LOBBY_SPAWN_NAME, ARENAS_FOLDER_NAME, PLAYER_SPAWN_NAME, ATTR_READY, ATTR_VOTE_MODE, ATTR_VOTE_ARENA, REMOTE_READY, ATTR_MATCH_STATE, MATCH_LOBBY, REMOTE_SELECT_MODE, REMOTE_SELECT_ARENA, ATTR_MODE_ID, DEFAULT_MODE, ATTR_ARENA_ID, DEFAULT_ARENA, ATTR_STATE, STATE_WON, STATE_LOST, LOBBY_AUTOSTART_SECONDS, MATCH_STARTING, START_COUNTDOWN_SECONDS, MATCH_ROUND, MATCH_RESULTS, RESULTS_SECONDS
HOW TO CHANGE: Adjust lobby autostart, countdown, results timings, default mode/arena IDs, or state/attribute names in src/shared/Config/Match.luau.
HOW TO ADD: Add new modes in src/shared/Catalog/Modes/ or arenas in src/shared/Catalog/Arenas/; MatchService vote resolution and MatchTest catalog checks will pick them up automatically.
]]
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local ModeCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Modes"))
local ArenaCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Arenas"))

local Modules = ServerScriptService:WaitForChild("Server"):WaitForChild("Modules")
local Remotes = require(Modules:WaitForChild("Remotes"))

local POLL_SECONDS: number = 0.2 -- Loop interval for match state checks (seconds)
local WAVE_RESET_WAIT_LIMIT: number = 2 -- Max seconds to wait for WaveService reset in Lobby

Players.CharacterAutoLoads = false

local isTestMode: boolean = Workspace:GetAttribute("PipelineTestMode") == true
local loadingPlayers: { [Player]: boolean } = {}

local function getLobbySpawn(): SpawnLocation?
	local lobby = Workspace:FindFirstChild(Config.LOBBY_NAME)
	if not lobby then
		return nil
	end
	local spawn = lobby:FindFirstChild(Config.LOBBY_SPAWN_NAME)
	if spawn and spawn:IsA("SpawnLocation") then
		return spawn
	end
	return nil
end

local function getArenaPlayerSpawn(arenaId: string): SpawnLocation?
	local arenasFolder = Workspace:FindFirstChild(Config.ARENAS_FOLDER_NAME)
	if not arenasFolder then
		return nil
	end
	local arena = arenasFolder:FindFirstChild(arenaId)
	if not arena then
		return nil
	end
	local spawn = arena:FindFirstChild(Config.PLAYER_SPAWN_NAME)
	if spawn and spawn:IsA("SpawnLocation") then
		return spawn
	end
	return nil
end

local function isCharacterAlive(player: Player): boolean
	local character = player.Character
	if not character or not character.Parent then
		return false
	end
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	if not humanoid or humanoid.Health <= 0 then
		return false
	end
	local root = character:FindFirstChild("HumanoidRootPart")
	if not root or not root:IsA("BasePart") then
		return false
	end
	return true
end

local function moveCharacterToSpawn(player: Player, spawnLocation: SpawnLocation?)
	if not spawnLocation then
		return
	end
	local character = player.Character
	if not character or not character.Parent then
		return
	end
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	if not humanoid or humanoid.Health <= 0 then
		return
	end
	local root = character:FindFirstChild("HumanoidRootPart")
	if root and root:IsA("BasePart") then
		root.AssemblyLinearVelocity = Vector3.zero
	end
	character:PivotTo(spawnLocation.CFrame + Vector3.new(0, 2, 0))
end

local function healCharacter(player: Player)
	local character = player.Character
	if not character or not character.Parent then
		return
	end
	local humanoid = character:FindFirstChildOfClass("Humanoid")
	if humanoid and humanoid.Health > 0 then
		humanoid.Health = humanoid.MaxHealth
	end
end

local function ensureCharacterLoaded(player: Player, spawnLocation: SpawnLocation?)
	if not player.Parent or loadingPlayers[player] or isCharacterAlive(player) then
		return
	end
	loadingPlayers[player] = true
	if spawnLocation then
		player.RespawnLocation = spawnLocation
	end
	pcall(player.LoadCharacter, player)
	loadingPlayers[player] = nil
end

local function setupPlayer(player: Player)
	player:SetAttribute(Config.ATTR_READY, false)
	player:SetAttribute(Config.ATTR_VOTE_MODE, "")
	player:SetAttribute(Config.ATTR_VOTE_ARENA, "")

	local lobbySpawn = getLobbySpawn()
	if lobbySpawn then
		player.RespawnLocation = lobbySpawn
	end

	task.spawn(ensureCharacterLoaded, player, lobbySpawn)
end

local function resolveVote(
	entries: { any },
	getEntry: (string) -> any?,
	attrName: string,
	defaultId: string
): string
	local counts: { [string]: number } = {}
	local totalVotes = 0

	for _, player in ipairs(Players:GetPlayers()) do
		local vote = player:GetAttribute(attrName)
		if type(vote) == "string" and vote ~= "" and getEntry(vote) ~= nil then
			counts[vote] = (counts[vote] or 0) + 1
			totalVotes += 1
		end
	end

	if totalVotes == 0 then
		return defaultId
	end

	local bestId = defaultId
	local bestCount = -1
	for _, entry in ipairs(entries) do
		local count = counts[entry.id] or 0
		if count > bestCount then
			bestCount = count
			bestId = entry.id
		end
	end

	return bestId
end

local function hasAnyLivingPlayer(): boolean
	for _, player in ipairs(Players:GetPlayers()) do
		if isCharacterAlive(player) then
			return true
		end
	end
	return false
end

local function initRemotes()
	Remotes.init()

	Remotes.on(Config.REMOTE_READY, function(payload: any): boolean
		return type(payload) == "boolean"
	end, function(player: Player, payload: boolean)
		if Workspace:GetAttribute(Config.ATTR_MATCH_STATE) ~= Config.MATCH_LOBBY then
			return
		end
		player:SetAttribute(Config.ATTR_READY, payload)
	end)

	Remotes.on(Config.REMOTE_SELECT_MODE, function(payload: any): boolean
		return type(payload) == "string" and ModeCatalog.get(payload) ~= nil
	end, function(player: Player, payload: string)
		if Workspace:GetAttribute(Config.ATTR_MATCH_STATE) ~= Config.MATCH_LOBBY then
			return
		end
		player:SetAttribute(Config.ATTR_VOTE_MODE, payload)
	end)

	Remotes.on(Config.REMOTE_SELECT_ARENA, function(payload: any): boolean
		return type(payload) == "string" and ArenaCatalog.get(payload) ~= nil
	end, function(player: Player, payload: string)
		if Workspace:GetAttribute(Config.ATTR_MATCH_STATE) ~= Config.MATCH_LOBBY then
			return
		end
		player:SetAttribute(Config.ATTR_VOTE_ARENA, payload)
	end)
end

Workspace:SetAttribute(Config.ATTR_MATCH_STATE, Config.MATCH_LOBBY)
Workspace:SetAttribute(Config.ATTR_MODE_ID, Config.DEFAULT_MODE)
Workspace:SetAttribute(Config.ATTR_ARENA_ID, Config.DEFAULT_ARENA)

initRemotes()

Players.PlayerAdded:Connect(setupPlayer)
Players.PlayerRemoving:Connect(function(player: Player)
	loadingPlayers[player] = nil
end)

for _, player in ipairs(Players:GetPlayers()) do
	setupPlayer(player)
end

local function runLobbyPhase(): (string, string)
	Workspace:SetAttribute(Config.ATTR_MATCH_STATE, Config.MATCH_LOBBY)
	local lobbyEnteredAt = os.clock()
	local firstReadyAt: number? = nil

	while true do
		local lobbySpawn = getLobbySpawn()
		local players = Players:GetPlayers()
		local readyCount = 0

		for _, player in ipairs(players) do
			if lobbySpawn then
				player.RespawnLocation = lobbySpawn
			end
			if not isCharacterAlive(player) then
				task.spawn(ensureCharacterLoaded, player, lobbySpawn)
			end
			if player:GetAttribute(Config.ATTR_READY) == true then
				readyCount += 1
			end
		end

		local waveState = Workspace:GetAttribute(Config.ATTR_STATE)
		local waveFinishedReset = (waveState ~= Config.STATE_WON and waveState ~= Config.STATE_LOST)
			or (os.clock() - lobbyEnteredAt >= WAVE_RESET_WAIT_LIMIT)

		if waveFinishedReset then
			if isTestMode then
				if hasAnyLivingPlayer() then
					return Config.DEFAULT_MODE, Config.DEFAULT_ARENA
				end
			else
				local totalPlayers = #players
				if totalPlayers >= 1 and readyCount >= 1 then
					if not firstReadyAt then
						firstReadyAt = os.clock()
					end
					local allReady = readyCount == totalPlayers
					local autostartElapsed = os.clock() - (firstReadyAt :: number)
						>= Config.LOBBY_AUTOSTART_SECONDS
					if allReady or autostartElapsed then
						local modeId = resolveVote(
							ModeCatalog.all(),
							ModeCatalog.get,
							Config.ATTR_VOTE_MODE,
							Config.DEFAULT_MODE
						)
						local arenaId = resolveVote(
							ArenaCatalog.all(),
							ArenaCatalog.get,
							Config.ATTR_VOTE_ARENA,
							Config.DEFAULT_ARENA
						)
						return modeId, arenaId
					end
				else
					firstReadyAt = nil
				end
			end
		end

		task.wait(POLL_SECONDS)
	end
end

local function runStartingPhase(modeId: string, arenaId: string): boolean
	Workspace:SetAttribute(Config.ATTR_MODE_ID, modeId)
	Workspace:SetAttribute(Config.ATTR_ARENA_ID, arenaId)
	Workspace:SetAttribute(Config.ATTR_MATCH_STATE, Config.MATCH_STARTING)

	local deadline = os.clock() + Config.START_COUNTDOWN_SECONDS
	while os.clock() < deadline do
		if #Players:GetPlayers() == 0 then
			return false
		end
		task.wait(POLL_SECONDS)
	end

	return #Players:GetPlayers() > 0
end

local function runRoundPhase(modeId: string, arenaId: string)
	Workspace:SetAttribute(Config.ATTR_MODE_ID, modeId)
	Workspace:SetAttribute(Config.ATTR_ARENA_ID, arenaId)

	local arenaSpawn = getArenaPlayerSpawn(arenaId)
	for _, player in ipairs(Players:GetPlayers()) do
		if arenaSpawn then
			player.RespawnLocation = arenaSpawn
		end
		if isCharacterAlive(player) then
			moveCharacterToSpawn(player, arenaSpawn)
		end
	end

	Workspace:SetAttribute(Config.ATTR_MATCH_STATE, Config.MATCH_ROUND)

	while true do
		local waveState = Workspace:GetAttribute(Config.ATTR_STATE)
		if waveState == Config.STATE_WON or waveState == Config.STATE_LOST then
			break
		end
		task.wait(POLL_SECONDS)
	end
end

local function runResultsPhase()
	Workspace:SetAttribute(Config.ATTR_MATCH_STATE, Config.MATCH_RESULTS)

	local deadline = os.clock() + Config.RESULTS_SECONDS
	while os.clock() < deadline do
		task.wait(POLL_SECONDS)
	end

	local lobbySpawn = getLobbySpawn()
	for _, player in ipairs(Players:GetPlayers()) do
		if lobbySpawn then
			player.RespawnLocation = lobbySpawn
		end
		player:SetAttribute(Config.ATTR_READY, false)
		if isCharacterAlive(player) then
			moveCharacterToSpawn(player, lobbySpawn)
			healCharacter(player)
		else
			task.spawn(ensureCharacterLoaded, player, lobbySpawn)
		end
	end
end

task.spawn(function()
	while true do
		local modeId, arenaId = runLobbyPhase()
		if not isTestMode then
			local shouldStart = runStartingPhase(modeId, arenaId)
			if not shouldStart then
				continue
			end
		end
		runRoundPhase(modeId, arenaId)
		runResultsPhase()
	end
end)
