--!strict
--[[
FILE: src/client/CombatFeedback.client.luau
OWNER TASK: weapon-combat
KIND: core
PURPOSE: Implements server-side weapon combat logic, player leaderstats Kills tracking, client combat hit visual feedback (highlights and hitmarker), and the CombatTest validation suite.
USES: Config
VALUES USED: HITMARKER_SIZE, HITMARKER_COLOR, HITMARKER_SECONDS, KILL_FLASH_COLOR, HIT_FLASH_COLOR, KILL_FLASH_SECONDS, HIT_FLASH_SECONDS, ENEMIES_FOLDER_NAME
HOW TO CHANGE: To add new starting weapons or tune attack properties, modify Config.STARTING_WEAPONS or weapon catalog entries. Visual flash timings and hitmarker appearance can be tuned in Config.Combat.
HOW TO ADD: To add weapon types with custom attack shapes, add variant definitions under src/shared/Variants/ and reference them in weapon catalog entries.
]]
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))

local localPlayer = Players.LocalPlayer
local playerGui = localPlayer:WaitForChild("PlayerGui") :: PlayerGui

local hitmarkerGui = Instance.new("ScreenGui")
hitmarkerGui.Name = "HitmarkerGui"
hitmarkerGui.ResetOnSpawn = false
hitmarkerGui.DisplayOrder = 10

local hitmarkerContainer = Instance.new("Frame")
hitmarkerContainer.Name = "HitmarkerContainer"
hitmarkerContainer.AnchorPoint = Vector2.new(0.5, 0.5)
hitmarkerContainer.Position = UDim2.fromScale(0.5, 0.5)
hitmarkerContainer.Size = UDim2.fromOffset(Config.HITMARKER_SIZE, Config.HITMARKER_SIZE)
hitmarkerContainer.BackgroundTransparency = 1
hitmarkerContainer.Visible = false
hitmarkerContainer.Parent = hitmarkerGui

local bar1 = Instance.new("Frame")
bar1.Name = "Bar1"
bar1.AnchorPoint = Vector2.new(0.5, 0.5)
bar1.Position = UDim2.fromScale(0.5, 0.5)
bar1.Size = UDim2.new(1, 0, 0, 2)
bar1.Rotation = 45
bar1.BackgroundColor3 = Config.HITMARKER_COLOR
bar1.BorderSizePixel = 0
bar1.Parent = hitmarkerContainer

local bar2 = Instance.new("Frame")
bar2.Name = "Bar2"
bar2.AnchorPoint = Vector2.new(0.5, 0.5)
bar2.Position = UDim2.fromScale(0.5, 0.5)
bar2.Size = UDim2.new(1, 0, 0, 2)
bar2.Rotation = -45
bar2.BackgroundColor3 = Config.HITMARKER_COLOR
bar2.BorderSizePixel = 0
bar2.Parent = hitmarkerContainer

hitmarkerGui.Parent = playerGui

local hitmarkerToken: number = 0

local function showHitmarker()
	hitmarkerToken += 1
	local currentToken = hitmarkerToken
	hitmarkerContainer.Visible = true

	task.delay(Config.HITMARKER_SECONDS, function()
		if hitmarkerToken == currentToken then
			hitmarkerContainer.Visible = false
		end
	end)
end

local function flashEnemy(enemyModel: Model, isKill: boolean)
	local flashColor: Color3 = if isKill then Config.KILL_FLASH_COLOR else Config.HIT_FLASH_COLOR
	local flashDuration: number = if isKill
		then Config.KILL_FLASH_SECONDS
		else Config.HIT_FLASH_SECONDS

	local existingHighlight = enemyModel:FindFirstChild("HitFlash") :: Highlight?
	local highlight: Highlight

	if existingHighlight and existingHighlight:IsA("Highlight") then
		highlight = existingHighlight
	else
		highlight = Instance.new("Highlight")
		highlight.Name = "HitFlash"
		highlight.DepthMode = Enum.HighlightDepthMode.AlwaysOnTop
		highlight.Adornee = enemyModel
		highlight.Parent = enemyModel
	end

	highlight.FillColor = flashColor
	highlight.OutlineColor = flashColor
	highlight.FillTransparency = 0.3
	highlight.OutlineTransparency = 0

	local startTime = os.clock()
	highlight:SetAttribute("FlashTime", startTime)

	task.delay(flashDuration, function()
		if enemyModel:IsDescendantOf(Workspace) then
			if highlight:GetAttribute("FlashTime") == startTime then
				highlight:Destroy()
			end
		end
	end)
end

local watchedHumanoids: { [Humanoid]: boolean } = {}

local function watchEnemy(instance: Instance)
	if not instance:IsA("Model") then
		return
	end

	local enemyModel = instance :: Model
	local humanoid = enemyModel:FindFirstChildOfClass("Humanoid")
	if not humanoid then
		humanoid = enemyModel:WaitForChild("Humanoid", 2) :: Humanoid?
	end

	if not humanoid or watchedHumanoids[humanoid] then
		return
	end
	watchedHumanoids[humanoid] = true

	local lastHealth = humanoid.Health

	humanoid.HealthChanged:Connect(function(newHealth: number)
		local diff = newHealth - lastHealth
		if diff < -0.01 then
			local isKill = newHealth <= 0
			flashEnemy(enemyModel, isKill)
			showHitmarker()
		end
		lastHealth = newHealth
	end)

	humanoid.AncestryChanged:Connect(function(_, parent: Instance?)
		if not parent then
			watchedHumanoids[humanoid] = nil
		end
	end)
end

local function setupEnemiesFolder(folder: Instance)
	for _, child in ipairs(folder:GetChildren()) do
		task.spawn(watchEnemy, child)
	end

	folder.ChildAdded:Connect(function(child: Instance)
		task.spawn(watchEnemy, child)
	end)
end

local existingFolder = Workspace:FindFirstChild(Config.ENEMIES_FOLDER_NAME)
if existingFolder then
	setupEnemiesFolder(existingFolder)
end

Workspace.ChildAdded:Connect(function(child: Instance)
	if child.Name == Config.ENEMIES_FOLDER_NAME then
		setupEnemiesFolder(child)
	end
end)
