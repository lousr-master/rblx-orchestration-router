--!strict
--[[
FILE: src/server/tests/EnemyFactoryTest.server.luau
OWNER TASK: enemy-factory
KIND: test
PURPOSE: Provides the EnemyFactory module that creates enemy models from catalog entries with wave modifiers, and a test script verifying default look creation and custom model cloning.
USES: Config, Catalog/Enemies, EnemyFactory
VALUES USED: TAG_ENEMY, ATTR_ENEMY_ID, ENEMY_MODELS_FOLDER_NAME
HOW TO CHANGE: Modify createDefaultLook in EnemyFactory.luau to adjust default enemy appearance. Add test cases in EnemyFactoryTest.server.luau for additional style fields.
HOW TO ADD: New enemy types only need catalog entries; the factory handles them automatically. Custom models are added to ServerStorage.EnemyModels with the enemy's id as name.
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

	local wave = { healthMultiplier = 2, speedMultiplier = 1.5 }
	local model = EnemyFactory.create(entry, wave)

	-- Check structure
	assert(model:IsA("Model"), "Factory did not return a Model")
	assert(model.PrimaryPart ~= nil, "Model has no PrimaryPart")
	assert(model:FindFirstChildOfClass("Humanoid"), "Model has no Humanoid")
	assert(model:FindFirstChild("Head"), "Model has no Head")

	-- Check stats
	local humanoid = model:FindFirstChildOfClass("Humanoid") :: Humanoid
	assert(humanoid.MaxHealth == entry.health * 2, "Health multiplier not applied")
	assert(humanoid.WalkSpeed == entry.speed * 1.5, "Speed multiplier not applied")

	-- Check tags and attributes
	assert(CollectionService:HasTag(model, Config.TAG_ENEMY), "Model is missing enemy tag")
	assert(
		model:GetAttribute(Config.ATTR_ENEMY_ID) == entry.id,
		"Model has incorrect enemy ID attribute"
	)

	model:Destroy()
	print("PIPELINE_PASS: enemy-default-look")
end

local function testOwnModel()
	-- Prepare environment
	local modelsFolder = ServerStorage:FindFirstChild(Config.ENEMY_MODELS_FOLDER_NAME)
	if not modelsFolder then
		modelsFolder = Instance.new("Folder")
		modelsFolder.Name = Config.ENEMY_MODELS_FOLDER_NAME
		modelsFolder.Parent = ServerStorage
	end

	local entry = EnemyCatalog.get("Shooter")
	if not entry then
		error("Could not find Shooter entry in catalog")
	end

	-- Create dummy custom model
	local customModel = Instance.new("Model")
	customModel.Name = entry.id
	local hrp = Instance.new("Part")
	hrp.Name = "HumanoidRootPart"
	hrp.Parent = customModel
	customModel.PrimaryPart = hrp
	local hum = Instance.new("Humanoid")
	hum.Parent = customModel

	local marker = Instance.new("BoolValue")
	marker.Name = "IsCustomModelMarker"
	marker.Parent = customModel

	customModel.Parent = modelsFolder

	-- Run factory
	local wave = { healthMultiplier = 1, speedMultiplier = 1 }
	local model = EnemyFactory.create(entry, wave)

	-- Verify it is a clone of the custom model
	assert(
		model:FindFirstChild("IsCustomModelMarker"),
		"Factory did not use the custom model template"
	)
	assert(
		model:GetAttribute(Config.ATTR_ENEMY_ID) == entry.id,
		"Custom model clone missing attribute"
	)

	-- Cleanup
	model:Destroy()
	customModel:Destroy()
	print("PIPELINE_PASS: enemy-own-model")
end

-- Run tests
local tests = {
	{ name = "enemy-default-look", fn = testDefaultLook },
	{ name = "enemy-own-model", fn = testOwnModel },
}

for _, test in ipairs(tests) do
	local ok, err = pcall(test.fn)
	if not ok then
		print(string.format("PIPELINE_FAIL: %s: %s", test.name, tostring(err)))
	end
end

Workspace:SetAttribute("TestDone_EnemyFactoryTest", true)
print("PIPELINE_DONE")
