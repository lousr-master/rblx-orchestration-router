--!strict

if not game:GetService("Workspace"):GetAttribute("PipelineTestMode") then
	return
end

local Workspace = game:GetService("Workspace")
local ServerStorage = game:GetService("ServerStorage")
local StarterGui = game:GetService("StarterGui")
local CollectionService = game:GetService("CollectionService")

local function safeRunTest(name: string, testFunc: () -> ())
	local success, err = pcall(testFunc)
	if success then
		print("PIPELINE_PASS: " .. name)
	else
		print("PIPELINE_FAIL: " .. name .. ": " .. tostring(err))
	end
end

safeRunTest("world-has-arena", function()
	local arena = Workspace:FindFirstChild("Arena")
	assert(arena ~= nil, "Arena model missing from Workspace")
	assert(arena:FindFirstChild("Floor") ~= nil, "Floor missing")
end)

safeRunTest("world-has-spawns", function()
	local arena = Workspace:FindFirstChild("Arena")
	assert(arena ~= nil, "Arena missing")
	local spawnsFolder = arena:FindFirstChild("EnemySpawns")
	assert(spawnsFolder ~= nil, "EnemySpawns folder missing")
	local count = 0
	for _, child in ipairs(spawnsFolder:GetChildren()) do
		if CollectionService:HasTag(child, "EnemySpawn") then
			count += 1
		end
	end
	assert(count == 6, "Expected 6 tagged EnemySpawn parts, found " .. tostring(count))
end)

safeRunTest("world-has-sword", function()
	local weapons = ServerStorage:FindFirstChild("Weapons")
	assert(weapons ~= nil, "Weapons folder missing from ServerStorage")
	local sword = weapons:FindFirstChild("Sword")
	assert(sword ~= nil, "Sword tool missing")

	local handle = sword:FindFirstChild("Handle")
	local guard = sword:FindFirstChild("Guard")
	local blade = sword:FindFirstChild("Blade")

	assert(handle ~= nil, "Handle missing")
	assert(guard ~= nil, "Guard missing")
	assert(blade ~= nil, "Blade missing")

	assert(handle:IsA("BasePart") and handle.CanCollide == false, "Handle CanCollide must be false")
	assert(guard:IsA("BasePart") and guard.CanCollide == false, "Guard CanCollide must be false")
	assert(blade:IsA("BasePart") and blade.CanCollide == false, "Blade CanCollide must be false")
end)

safeRunTest("world-has-hud", function()
	local hud = StarterGui:FindFirstChild("WaveHud")
	assert(hud ~= nil, "WaveHud missing from StarterGui")

	local function checkLabel(labelName: string)
		local label = hud:FindFirstChild(labelName, true)
		assert(label ~= nil and label:IsA("TextLabel"), labelName .. " TextLabel missing")
		local size = label.Size
		local hasNonZeroX = size.X.Offset > 0 or size.X.Scale > 0
		local hasNonZeroY = size.Y.Offset > 0 or size.Y.Scale > 0
		assert(hasNonZeroX and hasNonZeroY, labelName .. " has zero size")
	end

	checkLabel("WaveLabel")
	checkLabel("EnemiesLabel")
	checkLabel("StatusLabel")
end)

Workspace:SetAttribute("TestDone_WorldTest", true)
print("PIPELINE_DONE")
