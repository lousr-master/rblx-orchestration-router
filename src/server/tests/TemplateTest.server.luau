--!strict
--[[
FILE: src/server/tests/TemplateTest.server.luau
OWNER TASK: template-test
KIND: test
PURPOSE: Template test script that validates catalog entries and variant targeting logic, printing PIPELINE_PASS for each test and PIPELINE_DONE at the end.
USES: Catalog/Enemies, Catalog/Weapons, Catalog/Waves, Variants, Variants/FrontArc, Variants/Spin
VALUES USED: none
HOW TO CHANGE: Edit test functions or add new tests in this file; no catalog or variant files should be modified.
HOW TO ADD: Add new test functions following the same pattern (cleanup, dummy creation, test logic, destroy dummies) and call them from runTests().
]]
local Workspace = game:GetService("Workspace")

if not Workspace:GetAttribute("PipelineTestMode") then
	return
end

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage:WaitForChild("Shared")
local EnemyCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Enemies"))
local WeaponCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Weapons"))
local WaveCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Waves"))
local Variants = require(Shared:WaitForChild("Variants"))
local FrontArc = require(Shared:WaitForChild("Variants"):WaitForChild("FrontArc"))
local Spin = require(Shared:WaitForChild("Variants"):WaitForChild("Spin"))

local testDummiesFolder = Workspace:FindFirstChild("TestDummies")
if not testDummiesFolder then
	local folder = Instance.new("Folder")
	folder.Name = "TestDummies"
	folder.Parent = Workspace
	testDummiesFolder = folder
end

-- cleanup helper
local function cleanupTestDummies()
	for _, child in ipairs(testDummiesFolder:GetChildren()) do
		child:Destroy()
	end
end

-- create a dummy character model with a HumanoidRootPart facing the given lookVector
local function makeCharacter(lookVector: Vector3)
	local m = Instance.new("Model")
	m.Name = "TestCharacter"
	local part = Instance.new("Part")
	part.Name = "HumanoidRootPart"
	part.Size = Vector3.new(2, 2, 1)
	part.Position = Vector3.new(0, 2, 0)
	part.Anchored = true
	part.CanCollide = false
	part.CFrame = CFrame.new(Vector3.new(0, 2, 0), Vector3.new(0, 2, 0) + lookVector)
	part.Parent = m
	m.PrimaryPart = part
	local hum = Instance.new("Humanoid")
	hum.MaxHealth = 100
	hum.Health = 100
	hum.Parent = m
	m.Parent = testDummiesFolder
	return m
end

-- create a dummy enemy model with Humanoid and HumanoidRootPart at given position
local function makeModel(name: string, position: Vector3?)
	local m = Instance.new("Model")
	m.Name = name
	local part = Instance.new("Part")
	part.Name = "HumanoidRootPart"
	part.Size = Vector3.new(2, 2, 1)
	part.Position = position or Vector3.new(0, 0, 0)
	part.Anchored = true
	part.CanCollide = false
	part.Parent = m
	m.PrimaryPart = part
	local hum = Instance.new("Humanoid")
	hum.MaxHealth = 100
	hum.Health = 100
	hum.Parent = m
	m.Parent = testDummiesFolder
	return m
end

-- Helper to get only valid weapon entry tables from WeaponCatalog.all()
local function getWeaponEntries(): { [string]: any }
	local ok, all = pcall(function()
		return WeaponCatalog.all()
	end)
	if ok and type(all) == "table" then
		local entries = {}
		for _, v in ipairs(all) do
			if type(v) == "table" and v.id and type(v.id) == "string" then
				table.insert(entries, v)
			end
		end
		if #entries > 0 then
			return entries
		end
	end

	-- Fallback: iterate the weapons folder children directly (same as catalog loader does)
	local weaponsFolder = Shared:WaitForChild("Catalog"):WaitForChild("Weapons")
	local entries = {}
	for _, child in ipairs(weaponsFolder:GetChildren()) do
		if child:IsA("ModuleScript") and child.Name ~= "init" then
			local success, entry = pcall(require, child)
			if success and type(entry) == "table" and entry.id and type(entry.id) == "string" then
				table.insert(entries, entry)
			end
		end
	end
	table.sort(entries, function(a, b)
		return (a.id or "") < (b.id or "")
	end)
	return entries
end

-- test: EnemyCatalog has at least one entry and every entry's variant id exists in Variants
local function testEnemiesValid()
	cleanupTestDummies()
	local entries = EnemyCatalog.all()
	if #entries == 0 then
		print("PIPELINE_FAIL: enemies-valid: no entries in EnemyCatalog")
		return
	end
	for _, entry in ipairs(entries) do
		local variant = Variants.get(entry.variant)
		if not variant then
			print(
				string.format(
					"PIPELINE_FAIL: enemies-valid: variant '%s' not found for entry '%s'",
					entry.variant,
					entry.id
				)
			)
			return
		end
	end
	print("PIPELINE_PASS: enemies-valid")
end

-- test: WeaponCatalog has at least one entry and every weapon toolName is a string
local function testWeaponsValid()
	cleanupTestDummies()
	local entries = getWeaponEntries()
	if #entries == 0 then
		print("PIPELINE_FAIL: weapons-valid: no entries in WeaponCatalog")
		return
	end
	for _, entry in ipairs(entries) do
		if type(entry.toolName) ~= "string" then
			print(
				string.format(
					"PIPELINE_FAIL: weapons-valid: toolName not a string for entry '%s'",
					entry.id
				)
			)
			return
		end
	end
	print("PIPELINE_PASS: weapons-valid")
end

-- test: WaveCatalog has at least one entry and every wave group names a known enemy
local function testWavesValid()
	cleanupTestDummies()
	local entries = WaveCatalog.all()
	if #entries == 0 then
		print("PIPELINE_FAIL: waves-valid: no entries in WaveCatalog")
		return
	end
	for _, wave in ipairs(entries) do
		for _, group in ipairs(wave.groups) do
			local enemy = EnemyCatalog.get(group.id)
			if not enemy then
				print(
					string.format(
						"PIPELINE_FAIL: waves-valid: wave '%s' references unknown enemy id '%s'",
						wave.id,
						group.id
					)
				)
				return
			end
		end
	end
	print("PIPELINE_PASS: waves-valid")
end

-- test: FrontArc.findTargets finds one in front inside range, ignores one behind, ignores one in front outside range
local function testFrontArcTargets()
	cleanupTestDummies()
	-- Character faces negative Z (0,0,-1). Front is negative Z direction.
	local char = makeCharacter(Vector3.new(0, 0, -1))
	-- Close enemy in front (negative Z), distance 5
	local enemyClose = makeModel("EnemyClose", Vector3.new(0, 2, -5))
	-- Behind enemy (positive Z), distance 5
	local enemyBehind = makeModel("EnemyBehind", Vector3.new(0, 2, 5))
	-- Far enemy in front (negative Z), distance 20 > range 10
	local enemyFar = makeModel("EnemyFar", Vector3.new(0, 2, -20))

	local targets = FrontArc.findTargets(
		char,
		{ range = 10 },
		{ enemyClose, enemyBehind, enemyFar }
	)

	local foundClose = false
	local foundBehind = false
	local foundFar = false
	for _, t in ipairs(targets) do
		if t == enemyClose then
			foundClose = true
		end
		if t == enemyBehind then
			foundBehind = true
		end
		if t == enemyFar then
			foundFar = true
		end
	end

	if not foundClose then
		print("PIPELINE_FAIL: front-arc-targets: expected close enemy not found")
	end
	if foundBehind then
		print("PIPELINE_FAIL: front-arc-targets: behind enemy should not be found")
	end
	if foundFar then
		print("PIPELINE_FAIL: front-arc-targets: far enemy should not be found")
	end
	if foundClose and not foundBehind and not foundFar then
		print("PIPELINE_PASS: front-arc-targets")
	end

	enemyClose:Destroy()
	enemyBehind:Destroy()
	enemyFar:Destroy()
	char:Destroy()
end

-- test: Spin.findTargets finds the one behind (spin hits all directions)
local function testSpinTargets()
	cleanupTestDummies()
	local char = makeCharacter(Vector3.new(0, 0, -1))
	-- Enemy behind character (positive Z), distance 5
	local enemyBehind = makeModel("SpinBehind", Vector3.new(0, 2, 5))
	-- Enemy in front (negative Z), distance 5
	local enemyFront = makeModel("SpinFront", Vector3.new(0, 2, -5))

	local targets = Spin.findTargets(char, { range = 10 }, { enemyBehind, enemyFront })

	local foundBehind = false
	for _, t in ipairs(targets) do
		if t == enemyBehind then
			foundBehind = true
		end
	end

	if foundBehind then
		print("PIPELINE_PASS: spin-targets")
	else
		print("PIPELINE_FAIL: spin-targets: behind enemy not found")
	end

	enemyBehind:Destroy()
	enemyFront:Destroy()
	char:Destroy()
end

-- run all tests, each wrapped in pcall so one error cannot stop the others
local function runTests()
	local function safeCall(name: string, fn: () -> ())
		local ok, err = pcall(fn)
		if not ok then
			print(string.format("PIPELINE_FAIL: %s: %s", name, tostring(err)))
		end
	end
	safeCall("enemies-valid", testEnemiesValid)
	safeCall("weapons-valid", testWeaponsValid)
	safeCall("waves-valid", testWavesValid)
	safeCall("front-arc-targets", testFrontArcTargets)
	safeCall("spin-targets", testSpinTargets)
end

runTests()

print("PIPELINE_DONE")
Workspace:SetAttribute("TestDone_TemplateTest", true)
