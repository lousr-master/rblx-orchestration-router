--!strict
--[[
FILE: studio/build/WorldBuild.luau
OWNER TASK: world-build-v2
KIND: build
PURPOSE: Provides the Studio build script and playtest verification script for lobby and arena construction, ensuring the built world matches Config and Catalog values.
USES: none
VALUES USED: none
HOW TO CHANGE: Update the plain-data constants and ARENA_ENTRIES / WEAPON_TOOL_NAMES tables in studio/build/WorldBuild.luau to stay aligned with Config and Catalog files.
HOW TO ADD: Add a new entry table to ARENA_ENTRIES (with unique id and slot) or tool name to WEAPON_TOOL_NAMES in studio/build/WorldBuild.luau matching the new catalog file.
]]
local FORCE_REBUILD = false

local CollectionService = game:GetService("CollectionService")
local ServerStorage = game:GetService("ServerStorage")
local StarterGui = game:GetService("StarterGui")
local Workspace = game:GetService("Workspace")

--[[
	Studio's execute_luau runs on a thread that refuses require, so this build script cannot
	read the shared modules. The values below are plain copies of the Config and Catalog entries.
	WorldTest compares the built world with the real catalog, so a copy that drifts fails.
]]

-- EDIT: lobby model name in Workspace
local LOBBY_NAME = "Lobby"
-- EDIT: spawn location name inside the lobby model
local LOBBY_SPAWN_NAME = "LobbySpawn"
-- EDIT: lobby floor width in studs
local LOBBY_SIZE_X = 80
-- EDIT: lobby floor depth in studs
local LOBBY_SIZE_Z = 80
-- EDIT: folder in Workspace that holds one model per arena
local ARENAS_FOLDER_NAME = "Arenas"
-- EDIT: distance in studs between arena centers
local ARENA_SPACING = 400
-- EDIT: old single-arena model name, removed if it is still directly in Workspace
local LEGACY_ARENA_NAME = "Arena"
-- EDIT: spawn location name inside each arena model
local PLAYER_SPAWN_NAME = "PlayerSpawn"
-- EDIT: folder name that holds the enemy spawn parts inside each arena
local ENEMY_SPAWNS_NAME = "EnemySpawns"
-- EDIT: tag put on every enemy spawn part
local TAG_ENEMY_SPAWN = "EnemySpawn"
-- EDIT: folder in ServerStorage that holds one Tool per weapon
local WEAPONS_FOLDER_NAME = "Weapons"
-- EDIT: HUD screen gui name in StarterGui
local WAVE_HUD_NAME = "WaveHud"
-- EDIT: HUD label names
local WAVE_LABEL_NAME = "WaveLabel"
local ENEMIES_LABEL_NAME = "EnemiesLabel"
local STATUS_LABEL_NAME = "StatusLabel"

type ArenaEntry = {
	id: string,
	slot: number,
	sizeX: number,
	sizeZ: number,
	wallHeight: number,
	floorColor: Color3,
	wallColor: Color3,
	enemySpawnCount: number,
}

-- EDIT: one table per arena entry, copied from src/shared/Catalog/Arenas/*.luau
local ARENA_ENTRIES: { ArenaEntry } = {
	{
		id = "Arena",
		slot = 1,
		sizeX = 120,
		sizeZ = 120,
		wallHeight = 20,
		floorColor = Color3.fromRGB(50, 50, 50),
		wallColor = Color3.fromRGB(150, 150, 150),
		enemySpawnCount = 6,
	},
}

-- EDIT: one tool name per weapon entry, copied from src/shared/Catalog/Weapons/*.luau
local WEAPON_TOOL_NAMES: { string } = {
	"Sword",
	"Whirl",
}

local function destroyIfExists(parent: Instance, name: string)
	local child = parent:FindFirstChild(name)
	if child then
		child:Destroy()
	end
end

local function ensureFolder(parent: Instance, name: string): Folder
	local existing = parent:FindFirstChild(name)
	if existing and existing:IsA("Folder") then
		return existing
	end
	if existing then
		existing:Destroy()
	end
	local folder = Instance.new("Folder")
	folder.Name = name
	folder.Parent = parent
	return folder
end

if FORCE_REBUILD then
	destroyIfExists(Workspace, LEGACY_ARENA_NAME)
	destroyIfExists(Workspace, ARENAS_FOLDER_NAME)
	destroyIfExists(Workspace, LOBBY_NAME)
	destroyIfExists(ServerStorage, WEAPONS_FOLDER_NAME)
	destroyIfExists(StarterGui, WAVE_HUD_NAME)
end

-- Remove the old single-arena model if it is still directly in Workspace.
local legacy = Workspace:FindFirstChild(LEGACY_ARENA_NAME)
if legacy and legacy:IsA("Model") then
	legacy:Destroy()
end

-- Build one arena model per entry, placed at slot * ARENA_SPACING on the X axis.
local function buildArena(entry: ArenaEntry, parent: Instance)
	local arena = Instance.new("Model")
	arena.Name = entry.id

	local centerX = entry.slot * ARENA_SPACING
	local halfX = entry.sizeX / 2
	local halfZ = entry.sizeZ / 2

	local floor = Instance.new("Part")
	floor.Name = "Floor"
	floor.Anchored = true
	floor.Size = Vector3.new(entry.sizeX, 4, entry.sizeZ)
	floor.Position = Vector3.new(centerX, -2, 0)
	floor.Color = entry.floorColor
	floor.Parent = arena
	arena.PrimaryPart = floor

	local wallRight = Instance.new("Part")
	wallRight.Name = "WallRight"
	wallRight.Anchored = true
	wallRight.Size = Vector3.new(4, entry.wallHeight, entry.sizeZ)
	wallRight.Position = Vector3.new(centerX + halfX + 2, entry.wallHeight / 2 - 2, 0)
	wallRight.Color = entry.wallColor
	wallRight.Parent = arena

	local wallLeft = Instance.new("Part")
	wallLeft.Name = "WallLeft"
	wallLeft.Anchored = true
	wallLeft.Size = Vector3.new(4, entry.wallHeight, entry.sizeZ)
	wallLeft.Position = Vector3.new(centerX - halfX - 2, entry.wallHeight / 2 - 2, 0)
	wallLeft.Color = entry.wallColor
	wallLeft.Parent = arena

	local wallFront = Instance.new("Part")
	wallFront.Name = "WallFront"
	wallFront.Anchored = true
	wallFront.Size = Vector3.new(entry.sizeX, entry.wallHeight, 4)
	wallFront.Position = Vector3.new(centerX, entry.wallHeight / 2 - 2, halfZ + 2)
	wallFront.Color = entry.wallColor
	wallFront.Parent = arena

	local wallBack = Instance.new("Part")
	wallBack.Name = "WallBack"
	wallBack.Anchored = true
	wallBack.Size = Vector3.new(entry.sizeX, entry.wallHeight, 4)
	wallBack.Position = Vector3.new(centerX, entry.wallHeight / 2 - 2, -halfZ - 2)
	wallBack.Color = entry.wallColor
	wallBack.Parent = arena

	local playerSpawn = Instance.new("SpawnLocation")
	playerSpawn.Name = PLAYER_SPAWN_NAME
	playerSpawn.Anchored = true
	playerSpawn.Size = Vector3.new(6, 1, 6)
	playerSpawn.Position = Vector3.new(centerX, 0.5, 0)
	playerSpawn.Parent = arena

	local enemySpawns = Instance.new("Folder")
	enemySpawns.Name = ENEMY_SPAWNS_NAME
	local radius = math.min(halfX, halfZ) * 0.7
	for i = 1, entry.enemySpawnCount do
		local part = Instance.new("Part")
		part.Name = "EnemySpawn" .. i
		part.Anchored = true
		part.Size = Vector3.new(4, 1, 4)
		part.Transparency = 1
		part.CanCollide = false
		local angle = (i / entry.enemySpawnCount) * math.pi * 2
		part.Position = Vector3.new(centerX + math.cos(angle) * radius, 1, math.sin(angle) * radius)
		CollectionService:AddTag(part, TAG_ENEMY_SPAWN)
		part.Parent = enemySpawns
	end
	enemySpawns.Parent = arena

	arena.Parent = parent
end

local function arenaMatches(arena: Instance, entry: ArenaEntry): boolean
	if not arena:IsA("Model") then
		return false
	end
	local floor = arena:FindFirstChild("Floor")
	if not floor or not floor:IsA("BasePart") then
		return false
	end
	if math.abs(floor.Size.X - entry.sizeX) > 0.1 or math.abs(floor.Size.Z - entry.sizeZ) > 0.1 then
		return false
	end
	if math.abs(floor.Position.X - entry.slot * ARENA_SPACING) > 0.5 then
		return false
	end
	local playerSpawn = arena:FindFirstChild(PLAYER_SPAWN_NAME)
	if not playerSpawn or not playerSpawn:IsA("SpawnLocation") then
		return false
	end
	for _, wallName in ipairs({ "WallLeft", "WallRight", "WallFront", "WallBack" }) do
		local wall = arena:FindFirstChild(wallName)
		if not wall or not wall:IsA("BasePart") then
			return false
		end
	end
	local enemySpawns = arena:FindFirstChild(ENEMY_SPAWNS_NAME)
	if not enemySpawns or not enemySpawns:IsA("Folder") then
		return false
	end
	if #enemySpawns:GetChildren() ~= entry.enemySpawnCount then
		return false
	end
	return true
end

local arenasFolder: Folder = ensureFolder(Workspace, ARENAS_FOLDER_NAME)

for _, entry in ipairs(ARENA_ENTRIES) do
	local existing = arenasFolder:FindFirstChild(entry.id)
	if existing and not arenaMatches(existing, entry) then
		existing:Destroy()
		existing = nil
	end
	if not existing then
		buildArena(entry, arenasFolder)
	else
		local enemySpawns = existing:FindFirstChild(ENEMY_SPAWNS_NAME)
		if enemySpawns then
			for _, part in ipairs(enemySpawns:GetChildren()) do
				if part:IsA("BasePart") and not CollectionService:HasTag(part, TAG_ENEMY_SPAWN) then
					CollectionService:AddTag(part, TAG_ENEMY_SPAWN)
				end
			end
		end
	end
end

-- Build the lobby model, centered at the origin.
local function ensureLobby(): Model
	local existing = Workspace:FindFirstChild(LOBBY_NAME)
	if existing and existing:IsA("Model") then
		return existing
	end
	if existing then
		existing:Destroy()
	end
	local model = Instance.new("Model")
	model.Name = LOBBY_NAME

	local floor = Instance.new("Part")
	floor.Name = "Floor"
	floor.Anchored = true
	floor.Size = Vector3.new(LOBBY_SIZE_X, 4, LOBBY_SIZE_Z)
	floor.Position = Vector3.new(0, -2, 0)
	floor.Color = Color3.fromRGB(60, 60, 60)
	floor.Parent = model
	model.PrimaryPart = floor

	local spawn = Instance.new("SpawnLocation")
	spawn.Name = LOBBY_SPAWN_NAME
	spawn.Anchored = true
	spawn.Size = Vector3.new(6, 1, 6)
	spawn.Position = Vector3.new(0, 0.5, 0)
	spawn.Parent = model

	model.Parent = Workspace
	return model
end

local lobby: Model = ensureLobby()

local lobbyFloor = lobby:FindFirstChild("Floor")
if lobbyFloor and lobbyFloor:IsA("BasePart") then
	if
		math.abs(lobbyFloor.Size.X - LOBBY_SIZE_X) > 0.1
		or math.abs(lobbyFloor.Size.Z - LOBBY_SIZE_Z) > 0.1
	then
		lobbyFloor.Size = Vector3.new(LOBBY_SIZE_X, 4, LOBBY_SIZE_Z)
		lobbyFloor.Position = Vector3.new(0, -2, 0)
	end
end
if not lobby:FindFirstChild(LOBBY_SPAWN_NAME) then
	local spawn = Instance.new("SpawnLocation")
	spawn.Name = LOBBY_SPAWN_NAME
	spawn.Anchored = true
	spawn.Size = Vector3.new(6, 1, 6)
	spawn.Position = Vector3.new(0, 0.5, 0)
	spawn.Parent = lobby
end

-- Build one Tool per weapon entry in ServerStorage.
local weaponsFolder: Folder = ensureFolder(ServerStorage, WEAPONS_FOLDER_NAME)

for _, toolName in ipairs(WEAPON_TOOL_NAMES) do
	local existing = weaponsFolder:FindFirstChild(toolName)
	if not existing or not existing:IsA("Tool") then
		if existing then
			existing:Destroy()
		end
		local tool = Instance.new("Tool")
		tool.Name = toolName
		tool.RequiresHandle = true

		local handle = Instance.new("Part")
		handle.Name = "Handle"
		handle.Size = Vector3.new(1, 1, 4)
		handle.Parent = tool

		tool.Parent = weaponsFolder
	end
end

-- Build the wave HUD in StarterGui.
local function ensureHud(): ScreenGui
	local existing = StarterGui:FindFirstChild(WAVE_HUD_NAME)
	if existing and existing:IsA("ScreenGui") then
		return existing
	end
	if existing then
		existing:Destroy()
	end
	local gui = Instance.new("ScreenGui")
	gui.Name = WAVE_HUD_NAME
	gui.ResetOnSpawn = false
	gui.Parent = StarterGui
	return gui
end

local hud: ScreenGui = ensureHud()

for _, labelName in ipairs({ WAVE_LABEL_NAME, ENEMIES_LABEL_NAME, STATUS_LABEL_NAME }) do
	if not hud:FindFirstChild(labelName) then
		local label = Instance.new("TextLabel")
		label.Name = labelName
		label.BackgroundTransparency = 1
		label.TextScaled = true
		label.TextColor3 = Color3.new(1, 1, 1)
		label.Font = Enum.Font.GothamBold
		label.Parent = hud
	end
end

print("BUILD_OK")
