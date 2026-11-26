--!strict
--[[
FILE: src/server/tests/CombatTest.server.luau
OWNER TASK: weapon-combat
KIND: test
PURPOSE: Implements server-side weapon combat logic, player leaderstats Kills tracking, client combat hit visual feedback (highlights and hitmarker), and the CombatTest validation suite.
USES: Config, Catalog/Weapons
VALUES USED: STAT_KILLS, STARTING_WEAPONS, TAG_ENEMY
HOW TO CHANGE: To add new starting weapons or tune attack properties, modify Config.STARTING_WEAPONS or weapon catalog entries. Visual flash timings and hitmarker appearance can be tuned in Config.Combat.
HOW TO ADD: To add weapon types with custom attack shapes, add variant definitions under src/shared/Variants/ and reference them in weapon catalog entries.
]]
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local WeaponCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Weapons"))

if not Workspace:GetAttribute("PipelineTestMode") then
	return
end

local function getTestPlayer(): (Player?, Model?, string?)
	local player = Players:GetPlayers()[1]
	if not player then
		local startTime = os.clock()
		while not player and os.clock() - startTime < 3 do
			task.wait(0.1)
			player = Players:GetPlayers()[1]
		end
	end

	if not player then
		return nil, nil, "No player found within timeout"
	end

	local leaderstats = player:FindFirstChild("leaderstats")
	if not leaderstats then
		leaderstats = Instance.new("Folder")
		leaderstats.Name = "leaderstats"
		leaderstats.Parent = player
	end
	local killsStat = leaderstats:FindFirstChild(Config.STAT_KILLS)
	if not killsStat then
		killsStat = Instance.new("IntValue")
		killsStat.Name = Config.STAT_KILLS
		killsStat.Value = 0
		killsStat.Parent = leaderstats
	end

	local character = player.Character
	if not character or not character:FindFirstChild("HumanoidRootPart") then
		local startTime = os.clock()
		while os.clock() - startTime < 3 do
			character = player.Character
			if
				character
				and character:FindFirstChild("HumanoidRootPart")
				and character:FindFirstChildOfClass("Humanoid")
			then
				break
			end
			task.wait(0.1)
		end
	end

	if not character or not character:FindFirstChild("HumanoidRootPart") then
		character = Instance.new("Model")
		character.Name = player.Name

		local hrp = Instance.new("Part")
		hrp.Name = "HumanoidRootPart"
		hrp.Size = Vector3.new(2, 2, 1)
		hrp.Position = Vector3.new(0, 5, 0)
		hrp.Anchored = true
		hrp.CanCollide = false
		hrp.Parent = character
		character.PrimaryPart = hrp

		local hum = Instance.new("Humanoid")
		hum.MaxHealth = 100
		hum.Health = 100
		hum.Parent = character

		character.Parent = Workspace
		player.Character = character
	end

	local root = character:WaitForChild("HumanoidRootPart", 2) :: BasePart?
	local humanoid = character:WaitForChild("Humanoid", 2) :: Humanoid?
	if not root or not humanoid then
		return nil, nil, "Character missing Humanoid or HumanoidRootPart"
	end

	local backpack = player:FindFirstChildOfClass("Backpack")
	if not backpack then
		backpack = Instance.new("Backpack")
		backpack.Parent = player
	end

	local startTime = os.clock()
	while os.clock() - startTime < 2 do
		local hasAll = true
		for _, weaponId in ipairs(Config.STARTING_WEAPONS or {}) do
			local entry = WeaponCatalog.get(weaponId)
			local toolName = if entry and entry.toolName then entry.toolName else weaponId
			if not backpack:FindFirstChild(toolName) and not character:FindFirstChild(toolName) then
				hasAll = false
				break
			end
		end
		if hasAll then
			break
		end
		task.wait(0.1)
	end

	return player, character, nil
end

local function createTestDummy(cframe: CFrame, health: number): Model
	local dummy = Instance.new("Model")
	dummy.Name = "TestDummy"

	local root = Instance.new("Part")
	root.Name = "HumanoidRootPart"
	root.Size = Vector3.new(2, 2, 1)
	root.CFrame = cframe
	root.Anchored = true
	root.CanCollide = false
	root.Parent = dummy
	dummy.PrimaryPart = root

	local hum = Instance.new("Humanoid")
	hum.MaxHealth = health
	hum.Health = health
	hum.Parent = dummy

	CollectionService:AddTag(dummy, Config.TAG_ENEMY)
	dummy.Parent = Workspace
	return dummy
end

local function activateTool(tool: Tool)
	pcall(function()
		tool:Activate()
	end)
	local current = tool:GetAttribute("TestActivate") or 0
	tool:SetAttribute("TestActivate", current + 1)
end

local function testSwordGivenOnSpawn(): (boolean, string?)
	local player, character, err = getTestPlayer()
	if not player or not character then
		return false, err
	end

	local backpack = player:FindFirstChildOfClass("Backpack")
	if not backpack then
		return false, "Player Backpack not found"
	end

	for _, weaponId in ipairs(Config.STARTING_WEAPONS) do
		local entry = WeaponCatalog.get(weaponId)
		local toolName = if entry and entry.toolName then entry.toolName else weaponId

		local inBackpack = backpack:FindFirstChild(toolName)
		local inCharacter = character:FindFirstChild(toolName)
		local tool = (inBackpack or inCharacter) :: Tool?

		if not tool then
			return false,
				string.format("Starting weapon '%s' not found in Backpack or Character", toolName)
		end

		local handle = tool:FindFirstChild("Handle") :: BasePart?
		if not handle then
			return false, string.format("Tool '%s' missing Handle part", toolName)
		end
	end

	return true, nil
end

local function testSwordDamagesEnemyInRange(): (boolean, string?)
	local player, character, err = getTestPlayer()
	if not player or not character then
		return false, err
	end

	local humanoid = character:FindFirstChildOfClass("Humanoid")
	local charRoot = character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not humanoid or not charRoot then
		return false, "Missing Humanoid or HumanoidRootPart"
	end

	local swordEntry = WeaponCatalog.get("Sword")
	if not swordEntry then
		return false, "Sword entry not found in WeaponCatalog"
	end

	task.wait(swordEntry.cooldown + 0.1)

	local backpack = player:FindFirstChildOfClass("Backpack")
	local swordTool = (
		character:FindFirstChild("Sword") or (backpack and backpack:FindFirstChild("Sword"))
	) :: Tool?
	if not swordTool then
		return false, "Sword tool not found"
	end

	if swordTool.Parent ~= character then
		humanoid:EquipTool(swordTool)
		task.wait(0.1)
		if swordTool.Parent ~= character then
			swordTool.Parent = character
			task.wait(0.1)
		end
	end

	local distance = swordEntry.range * 0.5
	local spawnPos = charRoot.CFrame * CFrame.new(0, 0, -distance)
	local dummy = createTestDummy(spawnPos, 100)
	task.wait(0.1)

	local dummyHum = dummy:FindFirstChildOfClass("Humanoid")
	local initialHealth = dummyHum and dummyHum.Health or 100

	activateTool(swordTool)
	task.wait(0.2)

	local newHealth = dummyHum and dummyHum.Health or 100
	dummy:Destroy()

	local expectedHealth = initialHealth - swordEntry.damage
	if math.abs(newHealth - expectedHealth) > 0.01 then
		return false, string.format("Expected dummy health %f, got %f", expectedHealth, newHealth)
	end

	return true, nil
end

local function testSwordIgnoresEnemyOutOfRange(): (boolean, string?)
	local player, character, err = getTestPlayer()
	if not player or not character then
		return false, err
	end

	local humanoid = character:FindFirstChildOfClass("Humanoid")
	local charRoot = character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not humanoid or not charRoot then
		return false, "Missing Humanoid or HumanoidRootPart"
	end

	local swordEntry = WeaponCatalog.get("Sword")
	if not swordEntry then
		return false, "Sword entry not found in WeaponCatalog"
	end

	task.wait(swordEntry.cooldown + 0.1)

	local backpack = player:FindFirstChildOfClass("Backpack")
	local swordTool = (
		character:FindFirstChild("Sword") or (backpack and backpack:FindFirstChild("Sword"))
	) :: Tool?
	if not swordTool then
		return false, "Sword tool not found"
	end

	if swordTool.Parent ~= character then
		humanoid:EquipTool(swordTool)
		task.wait(0.1)
		if swordTool.Parent ~= character then
			swordTool.Parent = character
			task.wait(0.1)
		end
	end

	local distance = swordEntry.range + 5
	local spawnPos = charRoot.CFrame * CFrame.new(0, 0, -distance)
	local dummy = createTestDummy(spawnPos, 100)
	task.wait(0.1)

	local dummyHum = dummy:FindFirstChildOfClass("Humanoid")
	local initialHealth = dummyHum and dummyHum.Health or 100

	activateTool(swordTool)
	task.wait(0.2)

	local newHealth = dummyHum and dummyHum.Health or 100
	dummy:Destroy()

	if newHealth ~= initialHealth then
		return false,
			string.format(
				"Out of range enemy took damage: expected %f, got %f",
				initialHealth,
				newHealth
			)
	end

	return true, nil
end

local function testKillAddsScore(): (boolean, string?)
	local player, character, err = getTestPlayer()
	if not player or not character then
		return false, err
	end

	local humanoid = character:FindFirstChildOfClass("Humanoid")
	local charRoot = character:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not humanoid or not charRoot then
		return false, "Missing Humanoid or HumanoidRootPart"
	end

	local swordEntry = WeaponCatalog.get("Sword")
	if not swordEntry then
		return false, "Sword entry not found in WeaponCatalog"
	end

	task.wait(swordEntry.cooldown + 0.1)

	local leaderstats = player:FindFirstChild("leaderstats")
	local killsStat = leaderstats and leaderstats:FindFirstChild(Config.STAT_KILLS) :: IntValue?
	if not killsStat then
		return false, "Kills stat not found in leaderstats"
	end

	local initialKills = killsStat.Value

	local backpack = player:FindFirstChildOfClass("Backpack")
	local swordTool = (
		character:FindFirstChild("Sword") or (backpack and backpack:FindFirstChild("Sword"))
	) :: Tool?
	if not swordTool then
		return false, "Sword tool not found"
	end

	if swordTool.Parent ~= character then
		humanoid:EquipTool(swordTool)
		task.wait(0.1)
		if swordTool.Parent ~= character then
			swordTool.Parent = character
			task.wait(0.1)
		end
	end

	local distance = swordEntry.range * 0.5
	local spawnPos = charRoot.CFrame * CFrame.new(0, 0, -distance)
	local dummy = createTestDummy(spawnPos, 10)
	task.wait(0.1)

	activateTool(swordTool)
	task.wait(0.2)

	local newKills = killsStat.Value
	dummy:Destroy()

	if newKills ~= initialKills + 1 then
		return false,
			string.format(
				"Expected kills to increase by 1 (was %d, now %d)",
				initialKills,
				newKills
			)
	end

	return true, nil
end

local function runTests()
	local tests = {
		{ name = "sword-given-on-spawn", func = testSwordGivenOnSpawn },
		{ name = "sword-damages-enemy-in-range", func = testSwordDamagesEnemyInRange },
		{ name = "sword-ignores-enemy-out-of-range", func = testSwordIgnoresEnemyOutOfRange },
		{ name = "kill-adds-score", func = testKillAddsScore },
	}

	for _, test in ipairs(tests) do
		local success, passed, errMsg = pcall(test.func)
		if success and passed == true then
			print(string.format("PIPELINE_PASS: %s", test.name))
		elseif success then
			print(
				string.format(
					"PIPELINE_FAIL: %s: %s",
					test.name,
					tostring(errMsg or "test returned false")
				)
			)
		else
			print(
				string.format(
					"PIPELINE_FAIL: %s: %s",
					test.name,
					tostring(passed or "unknown error")
				)
			)
		end
	end

	Workspace:SetAttribute("TestDone_CombatTest", true)
	print("PIPELINE_DONE")
end

runTests()
