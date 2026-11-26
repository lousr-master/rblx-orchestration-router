--!strict
--[[
FILE: studio/build/WorldBuild.luau
OWNER TASK: world-build-v2
KIND: build
PURPOSE: Generated module.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit this file or its Config values.
HOW TO ADD: none
]]
local FORCE_REBUILD = false

local Workspace = game:GetService("Workspace")
local ServerStorage = game:GetService("ServerStorage")
local StarterGui = game:GetService("StarterGui")
local CollectionService = game:GetService("CollectionService")

local ARENA_NAME: string = "Arena"
local ARENAS_FOLDER_NAME: string = "Arenas"
local LOBBY_NAME: string = "Lobby"
local LOBBY_SPAWN_NAME: string = "LobbySpawn"
local PLAYER_SPAWN_NAME: string = "PlayerSpawn"
local ENEMY_SPAWNS_NAME: string = "EnemySpawns"
local ENEMY_SPAWN_TAG: string = "EnemySpawn"
local WEAPONS_FOLDER_NAME: string = "Weapons"
local WAVE_HUD_NAME: string = "WaveHud"
local WAVE_LABEL_NAME: string = "WaveLabel"
local ENEMIES_LABEL_NAME: string = "EnemiesLabel"
local STATUS_LABEL_NAME: string = "StatusLabel"

local function destroyIfExists(parent: Instance, name: string)
	local child: Instance? = parent:FindFirstChild(name)
	if child then
		child:Destroy()
	end
end

if FORCE_REBUILD then
	destroyIfExists(Workspace, ARENA_NAME)
	local existingArenasFolder: Instance? = Workspace:FindFirstChild(ARENAS_FOLDER_NAME)
	if existingArenasFolder then
		existingArenasFolder:Destroy()
	end
	destroyIfExists(Workspace, LOBBY_NAME)
	local existingWeaponsFolder: Instance? = ServerStorage:FindFirstChild(WEAPONS_FOLDER_NAME)
	if existingWeaponsFolder then
		existingWeaponsFolder:Destroy()
	end
	destroyIfExists(StarterGui, WAVE_HUD_NAME)
end

if not Workspace:FindFirstChild(ARENAS_FOLDER_NAME) then
	local f = Instance.new("Folder")
	f.Name = ARENAS_FOLDER_NAME
	f.Parent = Workspace
end

local arenasFolder = Workspace:FindFirstChild(ARENAS_FOLDER_NAME)
if arenasFolder and not arenasFolder:FindFirstChild("Arena") then
	local arena = Instance.new("Model")
	arena.Name = "Arena"

	local floor = Instance.new("Part")
	floor.Name = "Floor"
	floor.Anchored = true
	floor.Size = Vector3.new(120, 4, 120)
	floor.Position = Vector3.new(0, -2, 0)
	floor.Material = Enum.Material.Cobblestone
	floor.Color = Color3.fromRGB(50, 50, 50)
	floor.Parent = arena

	local wallNorth = Instance.new("Part")
	wallNorth.Name = "WallNorth"
	wallNorth.Anchored = true
	wallNorth.Size = Vector3.new(128, 20, 4)
	wallNorth.Position = Vector3.new(0, 10, 62)
	wallNorth.Material = Enum.Material.Concrete
	wallNorth.Color = Color3.fromRGB(150, 150, 150)
	wallNorth.Parent = arena

	local wallSouth = Instance.new("Part")
	wallSouth.Name = "WallSouth"
	wallSouth.Anchored = true
	wallSouth.Size = Vector3.new(128, 20, 4)
	wallSouth.Position = Vector3.new(0, 10, -62)
	wallSouth.Material = Enum.Material.Concrete
	wallSouth.Color = Color3.fromRGB(150, 150, 150)
	wallSouth.Parent = arena

	local wallEast = Instance.new("Part")
	wallEast.Name = "WallEast"
	wallEast.Anchored = true
	wallEast.Size = Vector3.new(4, 20, 120)
	wallEast.Position = Vector3.new(62, 10, 0)
	wallEast.Material = Enum.Material.Concrete
	wallEast.Color = Color3.fromRGB(150, 150, 150)
	wallEast.Parent = arena

	local wallWest = Instance.new("Part")
	wallWest.Name = "WallWest"
	wallWest.Anchored = true
	wallWest.Size = Vector3.new(4, 20, 120)
	wallWest.Position = Vector3.new(-62, 10, 0)
	wallWest.Material = Enum.Material.Concrete
	wallWest.Color = Color3.fromRGB(150, 150, 150)
	wallWest.Parent = arena

	local playerSpawn = Instance.new("SpawnLocation")
	playerSpawn.Name = PLAYER_SPAWN_NAME
	playerSpawn.Anchored = true
	playerSpawn.Neutral = true
	playerSpawn.Size = Vector3.new(10, 1, 10)
	playerSpawn.Position = Vector3.new(0, 0.5, 0)
	playerSpawn.Material = Enum.Material.SmoothPlastic
	playerSpawn.Color = Color3.fromRGB(70, 145, 205)
	playerSpawn.Parent = arena

	local spawnsFolder = Instance.new("Folder")
	spawnsFolder.Name = ENEMY_SPAWNS_NAME
	for i = 1, 6 do
		local p = Instance.new("Part")
		p.Name = "EnemySpawn" .. tostring(i)
		p.Anchored = true
		p.CanCollide = false
		p.Transparency = 0.25
		p.Size = Vector3.new(6, 0.6, 6)
		p.Material = Enum.Material.SmoothPlastic
		p.Color = Color3.fromRGB(185, 65, 65)
		local angle: number = (i - 1) * (math.pi / 3)
		p.Position = Vector3.new(math.cos(angle) * 42, 0.3, math.sin(angle) * 42)
		CollectionService:AddTag(p, ENEMY_SPAWN_TAG)
		p.Parent = spawnsFolder
	end
	spawnsFolder.Parent = arena

	arena.Parent = arenasFolder
end

local lobby = Workspace:FindFirstChild(LOBBY_NAME)
if not lobby then
	lobby = Instance.new("Model")
	lobby.Name = LOBBY_NAME

	local floor = Instance.new("Part")
	floor.Name = "Floor"
	floor.Anchored = true
	floor.Size = Vector3.new(100, 4, 100)
	floor.Position = Vector3.new(0, -2, 0)
	floor.Material = Enum.Material.Cobblestone
	floor.Color = Color3.fromRGB(80, 84, 94)
	floor.Parent = lobby

	local lobbySpawn = Instance.new("SpawnLocation")
	lobbySpawn.Name = LOBBY_SPAWN_NAME
	lobbySpawn.Anchored = true
	lobbySpawn.Neutral = true
	lobbySpawn.Size = Vector3.new(10, 1, 10)
	lobbySpawn.Position = Vector3.new(0, 0.5, 0)
	lobbySpawn.Material = Enum.Material.SmoothPlastic
	lobbySpawn.Color = Color3.fromRGB(70, 145, 205)
	lobbySpawn.Parent = lobby

	lobby.Parent = Workspace
end

local weaponsFolder = ServerStorage:FindFirstChild(WEAPONS_FOLDER_NAME)
if not weaponsFolder then
	weaponsFolder = Instance.new("Folder")
	weaponsFolder.Name = WEAPONS_FOLDER_NAME
	weaponsFolder.Parent = ServerStorage
end

if not weaponsFolder:FindFirstChild("Sword") then
	local sword = Instance.new("Tool")
	sword.Name = "Sword"
	sword.CanBeDropped = false
	sword.RequiresHandle = true
	sword.Grip = CFrame.new(0, -0.25, 0) * CFrame.Angles(math.rad(-15), 0, 0)

	local handle = Instance.new("Part")
	handle.Name = "Handle"
	handle.Size = Vector3.new(0.32, 1.1, 0.32)
	handle.Material = Enum.Material.Wood
	handle.Color = Color3.fromRGB(92, 60, 38)
	handle.Parent = sword

	sword.Parent = weaponsFolder
end

if not weaponsFolder:FindFirstChild("Whirl") then
	local whirl = Instance.new("Tool")
	whirl.Name = "Whirl"
	whirl.CanBeDropped = false
	whirl.RequiresHandle = true
	whirl.Grip = CFrame.new(0, -0.25, 0) * CFrame.Angles(math.rad(-15), 0, 0)

	local handle = Instance.new("Part")
	handle.Name = "Handle"
	handle.Size = Vector3.new(0.36, 1.3, 0.36)
	handle.Material = Enum.Material.Wood
	handle.Color = Color3.fromRGB(60, 50, 90)
	handle.Parent = whirl

	whirl.Parent = weaponsFolder
end

local existingWaveHud = StarterGui:FindFirstChild(WAVE_HUD_NAME)
if not existingWaveHud then
	local hud = Instance.new("ScreenGui")
	hud.Name = WAVE_HUD_NAME
	hud.ResetOnSpawn = false

	local waveLabel = Instance.new("TextLabel")
	waveLabel.Name = WAVE_LABEL_NAME
	waveLabel.Size = UDim2.fromOffset(220, 36)
	waveLabel.Position = UDim2.fromOffset(16, 16)
	waveLabel.BackgroundTransparency = 1
	waveLabel.Text = "Wave: 0"
	waveLabel.Parent = hud

	local enemiesLabel = Instance.new("TextLabel")
	enemiesLabel.Name = ENEMIES_LABEL_NAME
	enemiesLabel.Size = UDim2.fromOffset(220, 36)
	enemiesLabel.Position = UDim2.fromOffset(16, 52)
	enemiesLabel.BackgroundTransparency = 1
	enemiesLabel.Text = "Enemies: 0"
	enemiesLabel.Parent = hud

	local statusLabel = Instance.new("TextLabel")
	statusLabel.Name = STATUS_LABEL_NAME
	statusLabel.Size = UDim2.fromOffset(400, 36)
	statusLabel.Position = UDim2.fromOffset(16, 88)
	statusLabel.BackgroundTransparency = 1
	statusLabel.Text = "Waiting..."
	statusLabel.Parent = hud

	hud.Parent = StarterGui
end

print("BUILD_OK")
