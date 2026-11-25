--!strict
--[[
FILE: src/server/tests/WorldTest.server.luau
OWNER TASK: world-build
KIND: test
PURPOSE: Creates Studio-built world arena with floor, walls, spawn points, weapon tools, and HUD, plus a test script that validates their existence and configuration.
USES: Config, Catalog/Weapons
VALUES USED: STARTING_WEAPONS, ARENA_NAME, PLAYER_SPAWN_NAME, ENEMY_SPAWNS_NAME, TAG_ENEMY_SPAWN, WEAPONS_FOLDER_NAME, WAVE_HUD_NAME, WAVE_LABEL_NAME, ENEMIES_LABEL_NAME, STATUS_LABEL_NAME
HOW TO CHANGE: Edit WorldBuild.luau for arena geometry, tool sizes/colors, and HUD layout; edit Config files for names and timing values. Add new weapon entries to the Catalog and corresponding Tool creation in the build script.
HOW TO ADD: Add new test functions in WorldTest.server.luau following the same pattern; add new arena parts in WorldBuild.luau; add new weapon catalog entries.
]]
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")
local StarterGui = game:GetService("StarterGui")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local WeaponCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Weapons"))

if not Workspace:GetAttribute("PipelineTestMode") then
	return
end

local function isPartWeldedToHandle(handle: BasePart, target: BasePart): boolean
	if target == handle then
		return true
	end

	local visited: { [BasePart]: boolean } = { [handle] = true }
	local queue: { BasePart } = { handle }
	local tool = handle.Parent
	if not tool then
		return false
	end

	local joints: { Instance } = {}
	for _, desc in ipairs(tool:GetDescendants()) do
		if desc:IsA("WeldConstraint") or desc:IsA("JointInstance") then
			table.insert(joints, desc)
		end
	end

	local index: number = 1
	while index <= #queue do
		local current = queue[index]
		index += 1

		for _, joint in ipairs(joints) do
			local p0: BasePart? = nil
			local p1: BasePart? = nil
			if joint:IsA("WeldConstraint") then
				if joint.Enabled then
					p0 = joint.Part0
					p1 = joint.Part1
				end
			elseif joint:IsA("JointInstance") then
				p0 = joint.Part0
				p1 = joint.Part1
			end

			if p0 == current and p1 and not visited[p1] then
				if p1 == target then
					return true
				end
				visited[p1] = true
				table.insert(queue, p1)
			elseif p1 == current and p0 and not visited[p0] then
				if p0 == target then
					return true
				end
				visited[p0] = true
				table.insert(queue, p0)
			end
		end
	end

	return false
end

local function getWeaponEntries(): ({ [string]: any }, string?)
	local okAll, allResult = pcall(WeaponCatalog.all)
	if okAll and type(allResult) == "table" and #allResult > 0 then
		local validEntries: { { [string]: any } } = {}
		for _, entry in ipairs(allResult) do
			if type(entry) == "table" and type(entry.toolName) == "string" then
				table.insert(validEntries, entry)
			end
		end
		if #validEntries > 0 then
			return validEntries, nil
		end
	end

	local seen: { [string]: boolean } = {}
	local entries: { { [string]: any } } = {}

	local weaponsCatalogFolder = Shared:WaitForChild("Catalog"):WaitForChild("Weapons")
	for _, child in ipairs(weaponsCatalogFolder:GetChildren()) do
		if child:IsA("ModuleScript") and child.Name ~= "init" then
			local okGet, entry = pcall(WeaponCatalog.get, child.Name)
			if
				okGet
				and type(entry) == "table"
				and type(entry.id) == "string"
				and not seen[entry.id]
			then
				seen[entry.id] = true
				table.insert(entries, entry)
			end
		end
	end

	if type(Config.STARTING_WEAPONS) == "table" then
		for _, weaponId in ipairs(Config.STARTING_WEAPONS) do
			if type(weaponId) == "string" and not seen[weaponId] then
				local okGet, entry = pcall(WeaponCatalog.get, weaponId)
				if okGet and type(entry) == "table" and type(entry.id) == "string" then
					seen[entry.id] = true
					table.insert(entries, entry)
				end
			end
		end
	end

	if #entries == 0 then
		return entries, "No weapon entries could be loaded from WeaponCatalog"
	end

	return entries, nil
end

local function testWorldHasArena(): (boolean, string?)
	local arena = Workspace:FindFirstChild(Config.ARENA_NAME)
	if not arena then
		return false, "Arena model not found in Workspace"
	end

	local floor = arena:FindFirstChild("Floor")
	if not floor or not floor:IsA("BasePart") then
		return false, "Arena missing Floor BasePart"
	end

	local hasNorthWall = arena:FindFirstChild("WallNorth")
	local hasSouthWall = arena:FindFirstChild("WallSouth")
	local hasEastWall = arena:FindFirstChild("WallEast")
	local hasWestWall = arena:FindFirstChild("WallWest")

	if not (hasNorthWall and hasSouthWall and hasEastWall and hasWestWall) then
		return false, "Arena missing one or more perimeter walls"
	end

	local playerSpawn = arena:FindFirstChild(Config.PLAYER_SPAWN_NAME)
	if not playerSpawn then
		return false, "Arena missing PlayerSpawn SpawnLocation"
	end

	if not playerSpawn:IsA("SpawnLocation") then
		return false, "PlayerSpawn is not a SpawnLocation"
	end

	return true, nil
end

local function testWorldHasSpawns(): (boolean, string?)
	local arena = Workspace:FindFirstChild(Config.ARENA_NAME)
	if not arena then
		return false, "Arena model not found"
	end

	local spawnsFolder = arena:FindFirstChild(Config.ENEMY_SPAWNS_NAME)
	if not spawnsFolder then
		return false, "EnemySpawns folder not found in Arena"
	end

	local spawnParts: { BasePart } = {}
	for _, child in ipairs(spawnsFolder:GetChildren()) do
		if child:IsA("BasePart") and CollectionService:HasTag(child, Config.TAG_ENEMY_SPAWN) then
			table.insert(spawnParts, child)
		end
	end

	if #spawnParts < 6 then
		return false, string.format("Expected 6 enemy spawn parts, found %d", #spawnParts)
	end

	local floor = arena:FindFirstChild("Floor")
	local floorTopY: number? = nil
	if floor and floor:IsA("BasePart") then
		floorTopY = floor.Position.Y + floor.Size.Y / 2
	end

	for i = 1, #spawnParts do
		local partA = spawnParts[i]
		if floorTopY ~= nil then
			local bottomY = partA.Position.Y - partA.Size.Y / 2
			if math.abs(bottomY - floorTopY) > 1 then
				return false,
					string.format(
						"Enemy spawn '%s' is floating or sunk relative to Floor",
						partA.Name
					)
			end
		end

		for j = i + 1, #spawnParts do
			local partB = spawnParts[j]
			local overlapX = math.abs(partA.Position.X - partB.Position.X)
				< (partA.Size.X + partB.Size.X) / 2
			local overlapY = math.abs(partA.Position.Y - partB.Position.Y)
				< (partA.Size.Y + partB.Size.Y) / 2
			local overlapZ = math.abs(partA.Position.Z - partB.Position.Z)
				< (partA.Size.Z + partB.Size.Z) / 2
			if overlapX and overlapY and overlapZ then
				return false,
					string.format("Enemy spawns '%s' and '%s' overlap", partA.Name, partB.Name)
			end
		end
	end

	return true, nil
end

local function testWorldHasWeaponTools(): (boolean, string?)
	local weaponsFolder = ServerStorage:FindFirstChild(Config.WEAPONS_FOLDER_NAME)
	if not weaponsFolder then
		return false, "Weapons folder not found in ServerStorage"
	end

	local entries, loadErr = getWeaponEntries()
	if loadErr then
		return false, loadErr
	end

	local maxGripOffset: number = 5

	for _, entry in ipairs(entries) do
		local toolName = entry.toolName
		if type(toolName) ~= "string" then
			return false,
				string.format("Weapon entry '%s' missing string toolName", tostring(entry.id))
		end

		local tool = weaponsFolder:FindFirstChild(toolName)
		if not tool then
			return false, string.format("Weapon tool '%s' not found in Weapons folder", toolName)
		end

		if not tool:IsA("Tool") then
			return false, string.format("Weapon '%s' is not a Tool", toolName)
		end

		if not tool.RequiresHandle then
			return false, string.format("Weapon '%s' has RequiresHandle disabled", toolName)
		end

		local handle = tool:FindFirstChild("Handle")
		if not handle then
			return false, string.format("Weapon '%s' missing Handle part", toolName)
		end

		if not handle:IsA("BasePart") then
			return false, string.format("Weapon '%s' Handle is not a BasePart", toolName)
		end

		if tool.Grip.Position.Magnitude > maxGripOffset then
			return false, string.format("Weapon '%s' Grip offset exceeds tolerance", toolName)
		end

		for _, desc in ipairs(tool:GetDescendants()) do
			if desc:IsA("BasePart") then
				if desc.CanCollide then
					return false,
						string.format(
							"Weapon '%s' part '%s' has CanCollide enabled",
							toolName,
							desc.Name
						)
				end
				if not isPartWeldedToHandle(handle, desc) then
					return false,
						string.format(
							"Weapon '%s' part '%s' is not welded to Handle",
							toolName,
							desc.Name
						)
				end
			end
		end
	end

	return true, nil
end

local function testWorldHasHud(): (boolean, string?)
	local hud: Instance? = StarterGui:FindFirstChild(Config.WAVE_HUD_NAME)
	if not hud then
		for _, player in ipairs(Players:GetPlayers()) do
			local playerGui = player:FindFirstChild("PlayerGui")
			if playerGui then
				hud = playerGui:FindFirstChild(Config.WAVE_HUD_NAME)
				if hud then
					break
				end
			end
		end
	end

	if not hud then
		return false, "WaveHud ScreenGui not found in StarterGui or PlayerGui"
	end

	if not hud:IsA("ScreenGui") then
		return false, "WaveHud is not a ScreenGui"
	end

	local waveLabel = hud:FindFirstChild(Config.WAVE_LABEL_NAME, true)
	if not waveLabel then
		return false, "WaveHud missing WaveLabel"
	end

	local enemiesLabel = hud:FindFirstChild(Config.ENEMIES_LABEL_NAME, true)
	if not enemiesLabel then
		return false, "WaveHud missing EnemiesLabel"
	end

	local statusLabel = hud:FindFirstChild(Config.STATUS_LABEL_NAME, true)
	if not statusLabel then
		return false, "WaveHud missing StatusLabel"
	end

	return true, nil
end

local function runTests()
	local tests = {
		{ name = "world-has-arena", func = testWorldHasArena },
		{ name = "world-has-spawns", func = testWorldHasSpawns },
		{ name = "world-has-weapon-tools", func = testWorldHasWeaponTools },
		{ name = "world-has-hud", func = testWorldHasHud },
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

	Workspace:SetAttribute("TestDone_WorldTest", true)
	print("PIPELINE_DONE")
end

runTests()
