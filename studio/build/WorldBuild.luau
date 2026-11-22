--!strict

local Workspace = game:GetService("Workspace")
local ServerStorage = game:GetService("ServerStorage")
local StarterGui = game:GetService("StarterGui")
local CollectionService = game:GetService("CollectionService")
local Lighting = game:GetService("Lighting")

local function cleanup()
	while Workspace:FindFirstChild("Arena") do
		Workspace.Arena:Destroy()
	end
	local existingWeapons = ServerStorage:FindFirstChild("Weapons")
	if existingWeapons then
		while existingWeapons:FindFirstChild("Sword") do
			existingWeapons.Sword:Destroy()
		end
	end
	while StarterGui:FindFirstChild("WaveHud") do
		StarterGui.WaveHud:Destroy()
	end
	while Workspace:FindFirstChild("SpawnLocation") do
		Workspace.SpawnLocation:Destroy()
	end
end

cleanup()

-- Lighting settings (matching Config.Lighting)
Lighting.Brightness = 2.2
Lighting.ClockTime = 14.5
Lighting.GeographicLatitude = 35
Lighting.Ambient = Color3.fromRGB(95, 102, 118)
Lighting.OutdoorAmbient = Color3.fromRGB(132, 140, 158)
Lighting.ColorShift_Top = Color3.fromRGB(255, 245, 225)
Lighting.FogStart = 120
Lighting.FogEnd = 450
Lighting.FogColor = Color3.fromRGB(165, 178, 198)

-- Arena Model (matching Config.Arena)
local arena = Instance.new("Model")
arena.Name = "Arena"

-- Floor
local floor = Instance.new("Part")
floor.Name = "Floor"
floor.Anchored = true
floor.Size = Vector3.new(120, 4, 120)
floor.Position = Vector3.new(0, -2, 0)
floor.Material = Enum.Material.Cobblestone
floor.Color = Color3.fromRGB(80, 84, 94)
floor.Parent = arena

-- Flat Horizontal Center Ring (Cylinder axis is local X; rotate 90 deg around Z to align with world Y)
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

-- Perimeter Walls
local wallConfigs = {
	{ name = "WallNorth", size = Vector3.new(128, 14, 4), pos = Vector3.new(0, 7, 62) },
	{ name = "WallSouth", size = Vector3.new(128, 14, 4), pos = Vector3.new(0, 7, -62) },
	{ name = "WallEast", size = Vector3.new(4, 14, 120), pos = Vector3.new(62, 7, 0) },
	{ name = "WallWest", size = Vector3.new(4, 14, 120), pos = Vector3.new(-62, 7, 0) },
}

for _, cfg in ipairs(wallConfigs) do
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

-- Corner Pillars with Gold Caps
local pillarConfigs = {
	{ name = "PillarNE", pos = Vector3.new(62, 10, 62) },
	{ name = "PillarNW", pos = Vector3.new(-62, 10, 62) },
	{ name = "PillarSE", pos = Vector3.new(62, 10, -62) },
	{ name = "PillarSW", pos = Vector3.new(-62, 10, -62) },
}

for _, pCfg in ipairs(pillarConfigs) do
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

-- Player Spawn (flush on Floor top Y = 0)
local playerSpawn = Instance.new("SpawnLocation")
playerSpawn.Name = "PlayerSpawn"
playerSpawn.Anchored = true
playerSpawn.Neutral = true
playerSpawn.Size = Vector3.new(10, 1, 10)
playerSpawn.Position = Vector3.new(0, 0.5, 0)
playerSpawn.Material = Enum.Material.SmoothPlastic
playerSpawn.Color = Color3.fromRGB(70, 145, 205)
playerSpawn.AllowTeamChangeOnTouch = false
playerSpawn.Duration = 0
playerSpawn.Parent = arena

-- Enemy Spawns Folder (6 pads flush on Floor top Y = 0)
local spawnsFolder = Instance.new("Folder")
spawnsFolder.Name = "EnemySpawns"
spawnsFolder.Parent = arena

for i = 1, 6 do
	local p = Instance.new("Part")
	p.Name = "EnemySpawn" .. i
	p.Anchored = true
	p.CanCollide = false
	p.Transparency = 0.25
	p.Size = Vector3.new(6, 0.6, 6)
	p.Material = Enum.Material.SmoothPlastic
	p.Color = Color3.fromRGB(185, 65, 65)
	local angle = (i - 1) * (math.pi / 3)
	p.Position = Vector3.new(math.cos(angle) * 42, 0.3, math.sin(angle) * 42)
	CollectionService:AddTag(p, "EnemySpawn")
	p.Parent = spawnsFolder
end

arena.Parent = Workspace

-- Weapons & Multi-Part Sword (matching Config.SWORD_GRIP and Config.Sword)
local weaponsFolder = ServerStorage:FindFirstChild("Weapons")
if not weaponsFolder then
	weaponsFolder = Instance.new("Folder")
	weaponsFolder.Name = "Weapons"
	weaponsFolder.Parent = ServerStorage
end

local sword = Instance.new("Tool")
sword.Name = "Sword"
sword.CanBeDropped = false
sword.RequiresHandle = true
sword.Grip = CFrame.new(0, -0.5, 0) * CFrame.Angles(math.rad(-15), 0, 0)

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
pommelWeld.Parent = pommel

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
guardWeld.Parent = guard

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
bladeWeld.Parent = blade

sword.Parent = weaponsFolder

-- WaveHud (matching Config.Hud)
local hud = Instance.new("ScreenGui")
hud.Name = "WaveHud"
hud.ResetOnSpawn = false

local panel = Instance.new("Frame")
panel.Name = "HudPanel"
panel.AnchorPoint = Vector2.new(0.5, 0)
panel.Position = UDim2.new(0.5, 0, 0, 14)
panel.Size = UDim2.fromOffset(420, 84)
panel.BackgroundColor3 = Color3.fromRGB(22, 26, 34)
panel.BackgroundTransparency = 0.18
panel.BorderSizePixel = 0
panel.Parent = hud

local corner = Instance.new("UICorner")
corner.CornerRadius = UDim.new(0, 10)
corner.Parent = panel

local stroke = Instance.new("UIStroke")
stroke.Color = Color3.fromRGB(95, 120, 160)
stroke.Thickness = 2
stroke.Parent = panel

local waveLabel = Instance.new("TextLabel")
waveLabel.Name = "WaveLabel"
waveLabel.Size = UDim2.new(0.5, -16, 0, 32)
waveLabel.Position = UDim2.fromOffset(12, 8)
waveLabel.BackgroundTransparency = 1
waveLabel.Font = Enum.Font.GothamBold
waveLabel.TextSize = 20
waveLabel.TextColor3 = Color3.fromRGB(240, 244, 250)
waveLabel.TextXAlignment = Enum.TextXAlignment.Left
waveLabel.Text = "Wave: 0 / 3"
waveLabel.Parent = panel

local waveStroke = Instance.new("UIStroke")
waveStroke.Color = Color3.new(0, 0, 0)
waveStroke.Thickness = 1.5
waveStroke.Parent = waveLabel

local enemiesLabel = Instance.new("TextLabel")
enemiesLabel.Name = "EnemiesLabel"
enemiesLabel.Size = UDim2.new(0.5, -16, 0, 32)
enemiesLabel.Position = UDim2.new(0.5, 4, 0, 8)
enemiesLabel.BackgroundTransparency = 1
enemiesLabel.Font = Enum.Font.GothamBold
enemiesLabel.TextSize = 20
enemiesLabel.TextColor3 = Color3.fromRGB(255, 145, 120)
enemiesLabel.TextXAlignment = Enum.TextXAlignment.Right
enemiesLabel.Text = "Enemies: 0"
enemiesLabel.Parent = panel

local enemiesStroke = Instance.new("UIStroke")
enemiesStroke.Color = Color3.new(0, 0, 0)
enemiesStroke.Thickness = 1.5
enemiesStroke.Parent = enemiesLabel

local statusLabel = Instance.new("TextLabel")
statusLabel.Name = "StatusLabel"
statusLabel.Size = UDim2.new(1, -24, 0, 28)
statusLabel.Position = UDim2.fromOffset(12, 46)
statusLabel.BackgroundTransparency = 1
statusLabel.Font = Enum.Font.GothamBold
statusLabel.TextSize = 18
statusLabel.TextColor3 = Color3.fromRGB(160, 215, 255)
statusLabel.TextXAlignment = Enum.TextXAlignment.Center
statusLabel.Text = "Get Ready..."
statusLabel.Parent = panel

local statusStroke = Instance.new("UIStroke")
statusStroke.Color = Color3.new(0, 0, 0)
statusStroke.Thickness = 1.5
statusStroke.Parent = statusLabel

hud.Parent = StarterGui

print("BUILD_OK")
