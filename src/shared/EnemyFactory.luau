--!strict
--[[
FILE: src/shared/EnemyFactory.luau
OWNER TASK: enemy-factory
KIND: core
PURPOSE: Implements EnemyFactory to create enemy Models from catalog data with wave modifiers, supporting both procedural default looks and custom models from ServerStorage.
USES: Config
VALUES USED: ENEMY_MODELS_FOLDER_NAME, TAG_ENEMY, ATTR_ENEMY_ID
HOW TO CHANGE: Modify createDefaultLook in EnemyFactory.luau to change the default appearance; adjust applyStats to change how wave multipliers affect enemies.
HOW TO ADD: To add a custom look for an enemy, place a Model named after its entry ID in ServerStorage.EnemyModels with a Humanoid and HumanoidRootPart.
]]
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local ServerStorage = game:GetService("ServerStorage")
local CollectionService = game:GetService("CollectionService")

local EnemyFactory = {}

local function createDefaultLook(entry: any): Model
	local model = Instance.new("Model")
	model.Name = entry.id

	local style = entry.style
	local size = style.size or Vector3.new(2, 2, 2)
	local color1 = (style.colors and style.colors[1]) or Color3.new(1, 0, 0)
	local color2 = (style.colors and style.colors[2]) or Color3.new(0.5, 0, 0)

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

	local humanoid = Instance.new("Humanoid")
	humanoid.Parent = model

	return model
end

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
		and customTemplate:FindFirstChild("HumanoidRootPart")
	then
		model = customTemplate:Clone()
		if not model.PrimaryPart then
			model.PrimaryPart = model:FindFirstChild("HumanoidRootPart") :: BasePart
		end
	else
		if customTemplate then
			warn(
				string.format(
					"EnemyFactory: Custom model for %s exists but lacks Humanoid or HumanoidRootPart. Using default look.",
					entry.id
				)
			)
		end
		model = createDefaultLook(entry)
	end

	applyStats(model, entry, wave)
	CollectionService:AddTag(model, Config.TAG_ENEMY)
	model:SetAttribute(Config.ATTR_ENEMY_ID, entry.id)

	return model
end

return EnemyFactory
