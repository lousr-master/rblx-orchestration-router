--!strict
--[[
FILE: src/shared/EnemyFactory.luau
OWNER TASK: enemy-factory
KIND: core
PURPOSE: Provides the EnemyFactory module that creates enemy models from catalog entries with wave modifiers, and a test script verifying default look creation and custom model cloning.
USES: ReplicatedStorage/Shared/Config
VALUES USED: ENEMY_MODELS_FOLDER_NAME, TAG_ENEMY, ATTR_ENEMY_ID
HOW TO CHANGE: Modify createDefaultLook in EnemyFactory.luau to adjust default enemy appearance. Add test cases in EnemyFactoryTest.server.luau for additional style fields.
HOW TO ADD: New enemy types only need catalog entries; the factory handles them automatically. Custom models are added to ServerStorage.EnemyModels with the enemy's id as name.
]]
local Config =
	require(game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Config"))
local ServerStorage = game:GetService("ServerStorage")
local CollectionService = game:GetService("CollectionService")

local EnemyFactory = {}

-- Creates the default look for an enemy
local function createDefaultLook(entry: any): Model
	local model = Instance.new("Model")
	model.Name = entry.id

	local style = entry.style
	local size = style.size or Vector3.new(2, 2, 2)
	local color1 = (style.colors and style.colors[1]) or Color3.new(1, 0, 0)
	local color2 = (style.colors and style.colors[2]) or Color3.new(0.5, 0, 0)

	-- HumanoidRootPart
	local hrp = Instance.new("Part")
	hrp.Name = "HumanoidRootPart"
	hrp.Size = size
	hrp.Color = color1
	hrp.TopSurface = Enum.SurfaceType.Smooth
	hrp.BottomSurface = Enum.SurfaceType.Smooth
	hrp.CanCollide = true
	hrp.Anchored = false
	hrp.Parent = model
	model.PrimaryPart = hrp

	-- Head
	local head = Instance.new("Part")
	head.Name = "Head"
	head.Size = Vector3.new(size.X * 0.6, size.X * 0.6, size.X * 0.6)
	head.Color = color2
	head.TopSurface = Enum.SurfaceType.Smooth
	head.BottomSurface = Enum.SurfaceType.Smooth
	head.CanCollide = true
	head.Anchored = false
	head.CFrame = hrp.CFrame * CFrame.new(0, size.Y / 2 + head.Size.Y / 2, 0)
	head.Parent = model

	local weld = Instance.new("WeldConstraint")
	weld.Part0 = hrp
	weld.Part1 = head
	weld.Parent = head

	-- Humanoid
	local humanoid = Instance.new("Humanoid")
	humanoid.Parent = model

	return model
end

-- Sets the stats on the humanoid based on entry and wave
local function applyStats(model: Model, entry: any, wave: any)
	local humanoid = model:FindFirstChildOfClass("Humanoid")
	if not humanoid then
		return
	end

	local healthMultiplier = wave.healthMultiplier or 1
	local speedMultiplier = wave.speedMultiplier or 1

	local finalHealth = entry.health * healthMultiplier
	local finalSpeed = entry.speed * speedMultiplier

	humanoid.MaxHealth = finalHealth
	humanoid.Health = finalHealth
	humanoid.WalkSpeed = finalSpeed
end

function EnemyFactory.create(entry: any, wave: any): Model
	local enemyModelsFolder = ServerStorage:FindFirstChild(Config.ENEMY_MODELS_FOLDER_NAME)
	local customTemplate = if enemyModelsFolder
		then enemyModelsFolder:FindFirstChild(entry.id)
		else nil

	local model: Model
	if
		customTemplate
		and customTemplate:IsA("Model")
		and customTemplate:FindFirstChildOfClass("Humanoid")
		and customTemplate.PrimaryPart
	then
		model = customTemplate:Clone()
	else
		if customTemplate then
			warn(
				string.format(
					"EnemyFactory: Custom model for %s exists but lacks Humanoid or PrimaryPart. Using default look.",
					entry.id
				)
			)
		end
		model = createDefaultLook(entry)
	end

	-- Shared logic for both default and custom
	applyStats(model, entry, wave)
	CollectionService:AddTag(model, Config.TAG_ENEMY)
	model:SetAttribute(Config.ATTR_ENEMY_ID, entry.id)

	return model
end

return EnemyFactory
