--!strict
--[[
FILE: studio/build/WorldBuild.luau
OWNER TASK: world-build
KIND: build
PURPOSE: Creates Studio-built world arena with floor, walls, spawn points, weapon tools, and HUD, plus a test script that validates their existence and configuration.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit WorldBuild.luau for arena geometry, tool sizes/colors, and HUD layout; edit Config files for names and timing values. Add new weapon entries to the Catalog and corresponding Tool creation in the build script.
HOW TO ADD: Add new test functions in WorldTest.server.luau following the same pattern; add new arena parts in WorldBuild.luau; add new weapon catalog entries.
]]
local FORCE_REBUILD = false

local Workspace = game:GetService("Workspace")
local ServerStorage = game:GetService("ServerStorage")
local StarterGui = game:GetService("StarterGui")
local CollectionService = game:GetService("CollectionService")
local Lighting = game:GetService("Lighting")

-- Literal names from CONTRACT.md (Shared config)
local ARENA_NAME: string = "Arena"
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

-- Cleanup phase: only destroy when FORCE_REBUILD
if FORCE_REBUILD then
	destroyIfExists(Workspace, ARENA_NAME)

	local existingWeaponsFolder: Instance? = ServerStorage:FindFirstChild(WEAPONS_FOLDER_NAME)
	if existingWeaponsFolder then
		destroyIfExists(existingWeaponsFolder, "Sword")
		destroyIfExists(existingWeaponsFolder, "Whirl")
	end

	destroyIfExists(StarterGui, WAVE_HUD_NAME)
end

-- Lighting configuration (configured once or on forced rebuild)
if FORCE_REBUILD or not Workspace:GetAttribute("LightingConfigured") then
	Lighting.Brightness = 2.2
	Lighting.ClockTime = 14.5
	Lighting.GeographicLatitude = 35
	Lighting.Ambient = Color3.fromRGB(95, 102, 118)
	Lighting.OutdoorAmbient = Color3.fromRGB(132, 140, 158)
	Lighting.ColorShift_Top = Color3.fromRGB(255, 245, 225)
	Lighting.FogStart = 120
	Lighting.FogEnd = 450
	Lighting.FogColor = Color3.fromRGB(165, 178, 198)
	Workspace:SetAttribute("LightingConfigured", true)
end

-- Arena Model (parented last if newly created)
local existingArena: Instance? = Workspace:FindFirstChild(ARENA_NAME)
local arena: Instance
local arenaIsNew: boolean = false
if existingArena then
	arena = existingArena
else
	local newArena = Instance.new("Model")
	newArena.Name = ARENA_NAME
	arena = newArena
	arenaIsNew = true
end

-- Floor
if FORCE_REBUILD or not arena:FindFirstChild("Floor") then
	destroyIfExists(arena, "Floor")
	local floor = Instance.new("Part")
	floor.Name = "Floor"
	floor.Anchored = true
	floor.Size = Vector3.new(120, 4, 120)
	floor.Position = Vector3.new(0, -2, 0)
	floor.Material = Enum.Material.Cobblestone
	floor.Color = Color3.fromRGB(80, 84, 94)
	floor.Parent = arena
end

-- Center Ring
if FORCE_REBUILD or not arena:FindFirstChild("CenterRing") then
	destroyIfExists(arena, "CenterRing")
	local centerRing = Instance.new("Part")
	centerRing.Name = "CenterRing"
	centerRing.Anchored = true
	centerRing.CanCollide = false
	centerRing.Shape = Enum.PartType.Cylinder
	centerRing.Size = Vector3.new(0.15, 36, 36)
	centerRing.CFrame = CFrame.new(0, 0.05, 0) * CFrame.Angles(0, 0, math.rad(90))
	centerRing.Material = Enum.Material.SmoothPlastic
	centerRing.Color = Color3.fromRGB(115, 132, 155)
	centerRing.Parent = arena
end

-- Perimeter Walls
local wallConfigs: { { name: string, size: Vector3, pos: Vector3 } } = {
	{ name = "WallNorth", size = Vector3.new(128, 14, 4), pos = Vector3.new(0, 7, 62) },
	{ name = "WallSouth", size = Vector3.new(128, 14, 4), pos = Vector3.new(0, 7, -62) },
	{ name = "WallEast", size = Vector3.new(4, 14, 120), pos = Vector3.new(62, 7, 0) },
	{ name = "WallWest", size = Vector3.new(4, 14, 120), pos = Vector3.new(-62, 7, 0) },
}

for _, cfg in ipairs(wallConfigs) do
	if FORCE_REBUILD or not arena:FindFirstChild(cfg.name) then
		destroyIfExists(arena, cfg.name)
		local wall = Instance.new("Part")
		wall.Name = cfg.name
		wall.Anchored = true
		wall.CanCollide = true
		wall.Size = cfg.size
		wall.Position = cfg.pos
		wall.Material = Enum.Material.Concrete
		wall.Color = Color3.fromRGB(62, 66, 76)
		wall.Parent = arena
	end
end

-- Corner Pillars with Gold Caps
local pillarConfigs: { { name: string, pos: Vector3 } } = {
	{ name = "PillarNE", pos = Vector3.new(62, 10, 62) },
	{ name = "PillarNW", pos = Vector3.new(-62, 10, 62) },
	{ name = "PillarSE", pos = Vector3.new(62, 10, -62) },
	{ name = "PillarSW", pos = Vector3.new(-62, 10, -62) },
}

for _, pCfg in ipairs(pillarConfigs) do
	if FORCE_REBUILD or not arena:FindFirstChild(pCfg.name) then
		destroyIfExists(arena, pCfg.name)
		destroyIfExists(arena, pCfg.name .. "Cap")
		local pillar = Instance.new("Part")
		pillar.Name = pCfg.name
		pillar.Anchored = true
		pillar.Size = Vector3.new(7, 20, 7)
		pillar.Position = pCfg.pos
		pillar.Material = Enum.Material.Concrete
		pillar.Color = Color3.fromRGB(98, 102, 114)
		pillar.Parent = arena

		local cap = Instance.new("Part")
		cap.Name = pCfg.name .. "Cap"
		cap.Anchored = true
		cap.CanCollide = false
		cap.Size = Vector3.new(7.6, 1.2, 7.6)
		cap.Position = pCfg.pos + Vector3.new(0, 10.6, 0)
		cap.Material = Enum.Material.Neon
		cap.Color = Color3.fromRGB(190, 150, 72)
		cap.Parent = arena
	end
end

-- Player Spawn
if FORCE_REBUILD or not arena:FindFirstChild(PLAYER_SPAWN_NAME) then
	destroyIfExists(arena, PLAYER_SPAWN_NAME)
	local playerSpawn = Instance.new("SpawnLocation")
	playerSpawn.Name = PLAYER_SPAWN_NAME
	playerSpawn.Anchored = true
	playerSpawn.Neutral = true
	playerSpawn.Size = Vector3.new(10, 1, 10)
	playerSpawn.Position = Vector3.new(0, 0.5, 0)
	playerSpawn.Material = Enum.Material.SmoothPlastic
	playerSpawn.Color = Color3.fromRGB(70, 145, 205)
	playerSpawn.AllowTeamChangeOnTouch = false
	playerSpawn.Duration = 0
	playerSpawn.Parent = arena
end

-- Enemy Spawns Folder (6 parts with EnemySpawn tag)
local existingSpawnsFolder: Instance? = arena:FindFirstChild(ENEMY_SPAWNS_NAME)
local spawnsFolder: Instance
local spawnsFolderIsNew: boolean = false
if existingSpawnsFolder then
	spawnsFolder = existingSpawnsFolder
else
	local newSpawnsFolder = Instance.new("Folder")
	newSpawnsFolder.Name = ENEMY_SPAWNS_NAME
	spawnsFolder = newSpawnsFolder
	spawnsFolderIsNew = true
end

local existingSpawns: number = 0
for _, child in ipairs(spawnsFolder:GetChildren()) do
	if child:IsA("BasePart") and CollectionService:HasTag(child, ENEMY_SPAWN_TAG) then
		existingSpawns += 1
	end
end

if FORCE_REBUILD or existingSpawns < 6 then
	for _, child in ipairs(spawnsFolder:GetChildren()) do
		if child:IsA("BasePart") and CollectionService:HasTag(child, ENEMY_SPAWN_TAG) then
			child:Destroy()
		end
	end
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
end

if spawnsFolderIsNew then
	spawnsFolder.Parent = arena
end

if arenaIsNew then
	arena.Parent = Workspace
end

-- Weapons Folder
local existingWeapons: Instance? = ServerStorage:FindFirstChild(WEAPONS_FOLDER_NAME)
local weaponsFolder: Instance
local weaponsFolderIsNew: boolean = false
if existingWeapons then
	weaponsFolder = existingWeapons
else
	local newWeapons = Instance.new("Folder")
	newWeapons.Name = WEAPONS_FOLDER_NAME
	weaponsFolder = newWeapons
	weaponsFolderIsNew = true
end

-- Sword Tool
local swordGripOffset: number = 0.25
if FORCE_REBUILD or not weaponsFolder:FindFirstChild("Sword") then
	destroyIfExists(weaponsFolder, "Sword")
	local sword = Instance.new("Tool")
	sword.Name = "Sword"
	sword.CanBeDropped = false
	sword.RequiresHandle = true
	sword.Grip = CFrame.new(0, -swordGripOffset, 0) * CFrame.Angles(math.rad(-15), 0, 0)

	local handle = Instance.new("Part")
	handle.Name = "Handle"
	handle.Anchored = false
	handle.CanCollide = false
	handle.Size = Vector3.new(0.32, 1.1, 0.32)
	handle.CFrame = CFrame.new(0, 0, 0)
	handle.Material = Enum.Material.Wood
	handle.Color = Color3.fromRGB(92, 60, 38)
	handle.Parent = sword

	local pommel = Instance.new("Part")
	pommel.Name = "Pommel"
	pommel.Anchored = false
	pommel.CanCollide = false
	pommel.Massless = true
	pommel.Size = Vector3.new(0.42, 0.3, 0.42)
	pommel.CFrame = CFrame.new(0, -0.7, 0)
	pommel.Material = Enum.Material.Metal
	pommel.Color = Color3.fromRGB(212, 175, 70)
	pommel.Parent = sword

	local pommelWeld = Instance.new("WeldConstraint")
	pommelWeld.Part0 = handle
	pommelWeld.Part1 = pommel
	pommelWeld.Parent = handle

	local guard = Instance.new("Part")
	guard.Name = "Guard"
	guard.Anchored = false
	guard.CanCollide = false
	guard.Massless = true
	guard.Size = Vector3.new(1.15, 0.22, 0.38)
	guard.CFrame = CFrame.new(0, 0.66, 0)
	guard.Material = Enum.Material.Metal
	guard.Color = Color3.fromRGB(212, 175, 70)
	guard.Parent = sword

	local guardWeld = Instance.new("WeldConstraint")
	guardWeld.Part0 = handle
	guardWeld.Part1 = guard
	guardWeld.Parent = handle

	local blade = Instance.new("Part")
	blade.Name = "Blade"
	blade.Anchored = false
	blade.CanCollide = false
	blade.Massless = true
	blade.Size = Vector3.new(0.18, 3.2, 0.42)
	blade.CFrame = CFrame.new(0, 2.37, 0)
	blade.Material = Enum.Material.Metal
	blade.Color = Color3.fromRGB(205, 218, 232)
	blade.Parent = sword

	local bladeWeld = Instance.new("WeldConstraint")
	bladeWeld.Part0 = handle
	bladeWeld.Part1 = blade
	bladeWeld.Parent = handle

	sword.Parent = weaponsFolder
end

-- Whirl Tool
local whirlGripOffset: number = 0.25
if FORCE_REBUILD or not weaponsFolder:FindFirstChild("Whirl") then
	destroyIfExists(weaponsFolder, "Whirl")
	local whirl = Instance.new("Tool")
	whirl.Name = "Whirl"
	whirl.CanBeDropped = false
	whirl.RequiresHandle = true
	whirl.Grip = CFrame.new(0, -whirlGripOffset, 0) * CFrame.Angles(math.rad(-15), 0, 0)

	local handle = Instance.new("Part")
	handle.Name = "Handle"
	handle.Anchored = false
	handle.CanCollide = false
	handle.Size = Vector3.new(0.36, 1.3, 0.36)
	handle.CFrame = CFrame.new(0, 0, 0)
	handle.Material = Enum.Material.Wood
	handle.Color = Color3.fromRGB(60, 50, 90)
	handle.Parent = whirl

	local orb = Instance.new("Part")
	orb.Name = "Orb"
	orb.Anchored = false
	orb.CanCollide = false
	orb.Massless = true
	orb.Shape = Enum.PartType.Ball
	orb.Size = Vector3.new(1.2, 1.2, 1.2)
	orb.CFrame = CFrame.new(0, 1.5, 0)
	orb.Material = Enum.Material.Neon
	orb.Color = Color3.fromRGB(100, 150, 255)
	orb.Parent = whirl

	local orbWeld = Instance.new("WeldConstraint")
	orbWeld.Part0 = handle
	orbWeld.Part1 = orb
	orbWeld.Parent = handle

	local ring = Instance.new("Part")
	ring.Name = "Ring"
	ring.Anchored = false
	ring.CanCollide = false
	ring.Massless = true
	ring.Shape = Enum.PartType.Cylinder
	ring.Size = Vector3.new(0.15, 1.8, 1.8)
	ring.CFrame = CFrame.new(0, 1.5, 0) * CFrame.Angles(math.rad(90), 0, 0)
	ring.Material = Enum.Material.Neon
	ring.Color = Color3.fromRGB(150, 200, 255)
	ring.Parent = whirl

	local ringWeld = Instance.new("WeldConstraint")
	ringWeld.Part0 = handle
	ringWeld.Part1 = ring
	ringWeld.Parent = handle

	whirl.Parent = weaponsFolder
end

if weaponsFolderIsNew then
	weaponsFolder.Parent = ServerStorage
end

-- WaveHud in StarterGui
local function createWaveLabel(): TextLabel
	local waveLabel = Instance.new("TextLabel")
	waveLabel.Name = WAVE_LABEL_NAME
	waveLabel.Size = UDim2.fromOffset(220, 36)
	waveLabel.Position = UDim2.fromOffset(16, 16)
	waveLabel.BackgroundTransparency = 1
	waveLabel.Font = Enum.Font.GothamBold
	waveLabel.TextSize = 20
	waveLabel.TextColor3 = Color3.fromRGB(240, 244, 250)
	waveLabel.TextXAlignment = Enum.TextXAlignment.Left
	waveLabel.Text = "Wave: 0"
	return waveLabel
end

local function createEnemiesLabel(): TextLabel
	local enemiesLabel = Instance.new("TextLabel")
	enemiesLabel.Name = ENEMIES_LABEL_NAME
	enemiesLabel.Size = UDim2.fromOffset(220, 36)
	enemiesLabel.Position = UDim2.fromOffset(16, 52)
	enemiesLabel.BackgroundTransparency = 1
	enemiesLabel.Font = Enum.Font.GothamBold
	enemiesLabel.TextSize = 20
	enemiesLabel.TextColor3 = Color3.fromRGB(255, 145, 120)
	enemiesLabel.TextXAlignment = Enum.TextXAlignment.Left
	enemiesLabel.Text = "Enemies: 0"
	return enemiesLabel
end

local function createStatusLabel(): TextLabel
	local statusLabel = Instance.new("TextLabel")
	statusLabel.Name = STATUS_LABEL_NAME
	statusLabel.Size = UDim2.fromOffset(400, 36)
	statusLabel.Position = UDim2.fromOffset(16, 88)
	statusLabel.BackgroundTransparency = 1
	statusLabel.Font = Enum.Font.GothamBold
	statusLabel.TextSize = 18
	statusLabel.TextColor3 = Color3.fromRGB(160, 215, 255)
	statusLabel.TextXAlignment = Enum.TextXAlignment.Left
	statusLabel.Text = "Waiting..."
	return statusLabel
end

local existingWaveHud: Instance? = StarterGui:FindFirstChild(WAVE_HUD_NAME)
if FORCE_REBUILD or not existingWaveHud or not existingWaveHud:IsA("ScreenGui") then
	if existingWaveHud then
		existingWaveHud:Destroy()
	end
	local hud = Instance.new("ScreenGui")
	hud.Name = WAVE_HUD_NAME
	hud.ResetOnSpawn = false

	createWaveLabel().Parent = hud
	createEnemiesLabel().Parent = hud
	createStatusLabel().Parent = hud

	hud.Parent = StarterGui
else
	if not existingWaveHud:FindFirstChild(WAVE_LABEL_NAME, true) then
		createWaveLabel().Parent = existingWaveHud
	end
	if not existingWaveHud:FindFirstChild(ENEMIES_LABEL_NAME, true) then
		createEnemiesLabel().Parent = existingWaveHud
	end
	if not existingWaveHud:FindFirstChild(STATUS_LABEL_NAME, true) then
		createStatusLabel().Parent = existingWaveHud
	end
end

print("BUILD_OK")
