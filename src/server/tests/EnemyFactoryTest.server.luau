--!strict
--[[
FILE: src/server/tests/EnemyFactoryTest.server.luau
OWNER TASK: enemy-factory
KIND: test
PURPOSE: Implements EnemyFactory to create enemy Models from catalog data with wave modifiers, supporting both procedural default looks and custom models from ServerStorage.
USES: Config, Catalog/Enemies, EnemyFactory
VALUES USED: TAG_ENEMY, ATTR_ENEMY_ID, ENEMY_MODELS_FOLDER_NAME
HOW TO CHANGE: Modify createDefaultLook in EnemyFactory.luau to change the default appearance; adjust applyStats to change how wave multipliers affect enemies.
HOW TO ADD: To add a custom look for an enemy, place a Model named after its entry ID in ServerStorage.EnemyModels with a Humanoid and HumanoidRootPart.
]]
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")
local Workspace = game:GetService("Workspace")
local CollectionService = game:GetService("CollectionService")

if not Workspace:GetAttribute("PipelineTestMode") then
	return
end

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local EnemyCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Enemies"))
local EnemyFactory = require(Shared:WaitForChild("EnemyFactory"))

local function testDefaultLook()
	local entry = EnemyCatalog.get("Chaser")
	if not entry then
		error("Could not find Chaser entry in catalog")
	end

	local wave = { healthMultiplier = 2.0, speedMultiplier = 1.5 }
	local model = EnemyFactory.create(entry, wave)

	assert(model:IsA("Model"), "Factory did not return a Model")
	assert(model.PrimaryPart ~= nil, "Model has no PrimaryPart")
	assert(model:FindFirstChild("HumanoidRootPart"), "Model has no HumanoidRootPart")
	assert(model:FindFirstChild("Head"), "Model has no Head")

	local humanoid = model:FindFirstChildOfClass("Humanoid")
	assert(humanoid, "Model has no Humanoid")
	assert(humanoid.MaxHealth == entry.health * 2, "MaxHealth not applied correctly")
	assert(humanoid.Health == entry.health * 2, "Health not applied correctly")
	assert(humanoid.WalkSpeed == entry.speed * 1.5, "WalkSpeed not applied correctly")

	assert(CollectionService:HasTag(model, Config.TAG_ENEMY), "Model missing enemy tag")
	assert(model:GetAttribute(Config.ATTR_ENEMY_ID) == entry.id, "Model missing enemy ID attribute")

	model:Destroy()
	print("PIPELINE_PASS: enemy-default-look")
end

local function testOwnModel()
	local folderName = Config.ENEMY_MODELS_FOLDER_NAME
	local modelsFolder = ServerStorage:FindFirstChild(folderName)
	local createdFolder = false
	if not modelsFolder then
		modelsFolder = Instance.new("Folder")
		modelsFolder.Name = folderName
		modelsFolder.Parent = ServerStorage
		createdFolder = true
	end

	local tempId = "TestCustomEnemy"
	local entry = {
		id = tempId,
		health = 100,
		speed = 16,
		style = {},
		params = {},
	}

	local template = Instance.new("Model")
	template.Name = tempId
	local hrp = Instance.new("Part")
	hrp.Name = "HumanoidRootPart"
	hrp.Parent = template
	template.PrimaryPart = hrp
	local hum = Instance.new("Humanoid")
	hum.Parent = template
	local marker = Instance.new("BoolValue")
	marker.Name = "IsCustomTemplate"
	marker.Parent = template
	template.Parent = modelsFolder

	local wave = { healthMultiplier = 1, speedMultiplier = 1 }
	local model = EnemyFactory.create(entry, wave)

	assert(model:FindFirstChild("IsCustomTemplate"), "Factory did not clone custom template")
	assert(model:GetAttribute(Config.ATTR_ENEMY_ID) == tempId, "Attribute not set on custom model")

	local humanoid = model:FindFirstChildOfClass("Humanoid")
	assert(humanoid and humanoid.MaxHealth == 100, "Stats not applied to custom model")

	model:Destroy()
	template:Destroy()
	if createdFolder then
		modelsFolder:Destroy()
	end
	print("PIPELINE_PASS: enemy-own-model")
end

local function runTests()
	local tests = {
		{ name = "enemy-default-look", fn = testDefaultLook },
		{ name = "enemy-own-model", fn = testOwnModel },
	}

	for _, test in ipairs(tests) do
		local success, err = pcall(test.fn)
		if not success then
			print(string.format("PIPELINE_FAIL: %s: %s", test.name, tostring(err)))
		end
	end

	Workspace:SetAttribute("TestDone_EnemyFactoryTest", true)
	print("PIPELINE_DONE")
end

runTests()
