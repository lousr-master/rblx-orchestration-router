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
	while ServerStorage:FindFirstChild("Weapons") do
		ServerStorage.Weapons:Destroy()
	end
	while StarterGui:FindFirstChild("WaveHud") do
		StarterGui.WaveHud:Destroy()
	end
	while Workspace:FindFirstChild("SpawnLocation") do
		Workspace.SpawnLocation:Destroy()
	end
end

cleanup()

-- Lighting settings
Lighting.Brightness = 2
Lighting.ClockTime = 14.5
Lighting.Ambient = Color3.fromRGB(90, 95, 110)

-- Arena Model
local arena = Instance.new("Model")
arena.Name = "Arena"

-- Floor
local floor = Instance.new("Part")
floor.Name = "Floor"
floor.Anchored = true
floor.Size = Vector3.new(120, 2, 120)
floor.Position = Vector3.new(0, -1, 0)
floor.Material = Enum.Material.Slate
floor.Color = Color3.fromRGB(48, 54, 64)
floor.Parent = arena

-- Center Ring
local centerRing = Instance.new("Part")
centerRing.Name = "CenterRing"
centerRing.Anchored = true
centerRing.CanCollide = false
centerRing.Size = Vector3.new(14, 0.15, 14)
centerRing.Position = Vector3.new(0, 0.05, 0)
centerRing.Shape = Enum.PartType.Cylinder
centerRing.Material = Enum.Material.SmoothPlastic
centerRing.Color = Color3.fromRGB(36, 42, 52)
centerRing.Parent = arena

-- Walls
local wallConfigs = {
	{ name = "WallNorth", size = Vector3.new(124, 18, 2), pos = Vector3.new(0, 8, 61) },
	{ name = "WallSouth", size = Vector3.new(124, 18, 2), pos = Vector3.new(0, 8, -61) },
	{ name = "WallEast", size = Vector3.new(2, 18, 120), pos = Vector3.new(61, 8, 0) },
	{ name = "WallWest", size = Vector3.new(2, 18, 120), pos = Vector3.new(-61, 8, 0) },
}

for _, cfg in ipairs(wallConfigs) do
	local wall = Instance.new("Part")
	wall.Name = cfg.name
	wall.Anchored = true
	wall.CanCollide = true
	wall.Size = cfg.size
	wall.Position = cfg.pos
	wall.Material = Enum.Material.Concrete
	wall.Color = Color3.fromRGB(72, 78, 90)
	wall.Parent = arena
end

-- Corner Pillars with Neon Caps
local pillarConfigs = {
	{ name = "PillarNE", pos = Vector3.new(61, 10, 61) },
	{ name = "PillarNW", pos = Vector3.new(-61, 10, 61) },
	{ name = "PillarSE", pos = Vector3.new(61, 10, -61) },
	{ name = "PillarSW", pos = Vector3.new(-61, 10, -61) },
}

for _, pCfg in ipairs(pillarConfigs) do
	local pillar = Instance.new("Part")
	pillar.Name = pCfg.name
	pillar.Anchored = true
	pillar.Size = Vector3.new(4, 22, 4)
	pillar.Position = pCfg.pos
	pillar.Material = Enum.Material.SmoothPlastic
	pillar.Color = Color3.fromRGB(40, 44, 52)
	pillar.Parent = arena

	local cap = Instance.new("Part")
	cap.Name = pCfg.name .. "Cap"
	cap.Anchored = true
	cap.CanCollide = false
	cap.Size = Vector3.new(4.2, 0.8, 4.2)
	cap.Position = pCfg.pos + Vector3.new(0, 11.4, 0)
	cap.Material = Enum.Material.Neon
	cap.Color = Color3.fromRGB(70, 170, 255)
	cap.Parent = arena
end

-- Player Spawn
local playerSpawn = Instance.new("SpawnLocation")
playerSpawn.Name = "PlayerSpawn"
playerSpawn.Anchored = true
playerSpawn.Neutral = true
playerSpawn.Size = Vector3.new(6, 1, 6)
playerSpawn.Position = Vector3.new(0, 0.5, 0)
playerSpawn.Material = Enum.Material.SmoothPlastic
playerSpawn.Color = Color3.fromRGB(55, 130, 210)
playerSpawn.AllowTeamChangeOnTouch = false
playerSpawn.Duration = 0
playerSpawn.Parent = arena

-- Enemy Spawns Folder
local spawnsFolder = Instance.new("Folder")
spawnsFolder.Name = "EnemySpawns"
spawnsFolder.Parent = arena

for i = 1, 6 do
	local p = Instance.new("Part")
	p.Name = "EnemySpawn" .. i
	p.Anchored = true
	p.CanCollide = false
	p.Transparency = 1
	p.Size = Vector3.new(4, 1, 4)
	local angle = (i - 1) * (math.pi / 3)
	p.Position = Vector3.new(math.cos(angle) * 45, 0.5, math.sin(angle) * 45)
	CollectionService:AddTag(p, "EnemySpawn")
	p.Parent = spawnsFolder
end

arena.Parent = Workspace

-- Weapons & Sword
local weaponsFolder = Instance.new("Folder")
weaponsFolder.Name = "Weapons"

local sword = Instance.new("Tool")
sword.Name = "Sword"
sword.CanBeDropped = false
sword.RequiresHandle = true
sword.Grip = CFrame.new(0, -1.2, 0)

local handle = Instance.new("Part")
handle.Name = "Handle"
handle.CanCollide = false
handle.Size = Vector3.new(0.35, 1.4, 0.35)
handle.Material = Enum.Material.Wood
handle.Color = Color3.fromRGB(60, 42, 30)
handle.Parent = sword

local guard = Instance.new("Part")
guard.Name = "Guard"
guard.CanCollide = false
guard.Massless = true
guard.Size = Vector3.new(1.3, 0.2, 0.45)
guard.Material = Enum.Material.Metal
guard.Color = Color3.fromRGB(210, 175, 65)
guard.Position = handle.Position + Vector3.new(0, 0.8, 0)
guard.Parent = sword

local guardWeld = Instance.new("WeldConstraint")
guardWeld.Part0 = handle
guardWeld.Part1 = guard
guardWeld.Parent = guard

local blade = Instance.new("Part")
blade.Name = "Blade"
blade.CanCollide = false
blade.Massless = true
blade.Size = Vector3.new(0.22, 3.4, 0.5)
blade.Material = Enum.Material.Metal
blade.Color = Color3.fromRGB(215, 225, 240)
blade.Position = handle.Position + Vector3.new(0, 2.6, 0)
blade.Parent = sword

local bladeWeld = Instance.new("WeldConstraint")
bladeWeld.Part0 = handle
bladeWeld.Part1 = blade
bladeWeld.Parent = blade

sword.Parent = weaponsFolder
weaponsFolder.Parent = ServerStorage

-- WaveHud
local hud = Instance.new("ScreenGui")
hud.Name = "WaveHud"
hud.ResetOnSpawn = false

local panel = Instance.new("Frame")
panel.Name = "Panel"
panel.AnchorPoint = Vector2.new(0.5, 0)
panel.Position = UDim2.new(0.5, 0, 0, 12)
panel.Size = UDim2.fromOffset(320, 96)
panel.BackgroundColor3 = Color3.fromRGB(18, 22, 30)
panel.BackgroundTransparency = 0.2
panel.BorderSizePixel = 0
panel.Parent = hud

local corner = Instance.new("UICorner")
corner.CornerRadius = UDim.new(0, 8)
corner.Parent = panel

local stroke = Instance.new("UIStroke")
stroke.Color = Color3.fromRGB(70, 80, 100)
stroke.Thickness = 2
stroke.Parent = panel

local padding = Instance.new("UIPadding")
padding.PaddingTop = UDim.new(0, 8)
padding.PaddingBottom = UDim.new(0, 8)
padding.PaddingLeft = UDim.new(0, 8)
padding.PaddingRight = UDim.new(0, 8)
padding.Parent = panel

local listLayout = Instance.new("UIListLayout")
listLayout.FillDirection = Enum.FillDirection.Vertical
listLayout.HorizontalAlignment = Enum.HorizontalAlignment.Center
listLayout.VerticalAlignment = Enum.VerticalAlignment.Center
listLayout.SortOrder = Enum.SortOrder.LayoutOrder
listLayout.Padding = UDim.new(0, 4)
listLayout.Parent = panel

local labelNames = { "WaveLabel", "EnemiesLabel", "StatusLabel" }
for i, name in ipairs(labelNames) do
	local lbl = Instance.new("TextLabel")
	lbl.Name = name
	lbl.Size = UDim2.new(1, -12, 0, 26)
	lbl.BackgroundTransparency = 1
	lbl.Font = Enum.Font.GothamBold
	lbl.TextScaled = true
	lbl.TextColor3 = Color3.new(1, 1, 1)
	lbl.Text = name
	lbl.LayoutOrder = i
	lbl.Parent = panel

	local lblStroke = Instance.new("UIStroke")
	lblStroke.Color = Color3.new(0, 0, 0)
	lblStroke.Thickness = 1.5
	lblStroke.Parent = lbl
end

hud.Parent = StarterGui

print("BUILD_OK")
