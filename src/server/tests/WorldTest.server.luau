--!strict
--[[
FILE: src/server/tests/WorldTest.server.luau
OWNER TASK: world-build-v2
KIND: test
PURPOSE: Provides the Studio build script and playtest verification script for lobby and arena construction, ensuring the built world matches Config and Catalog values.
USES: Config, Catalog/Arenas, Catalog/Weapons
VALUES USED: LOBBY_NAME, LOBBY_SPAWN_NAME, LOBBY_SIZE_X, LOBBY_SIZE_Z, ARENAS_FOLDER_NAME, ARENA_SPACING, PLAYER_SPAWN_NAME, ENEMY_SPAWNS_NAME, TAG_ENEMY_SPAWN, WEAPONS_FOLDER_NAME, WAVE_HUD_NAME, WAVE_LABEL_NAME, ENEMIES_LABEL_NAME, STATUS_LABEL_NAME, TOOL_GRIP_MAX_OFFSET
HOW TO CHANGE: Update the plain-data constants and ARENA_ENTRIES / WEAPON_TOOL_NAMES tables in studio/build/WorldBuild.luau to stay aligned with Config and Catalog files.
HOW TO ADD: Add a new entry table to ARENA_ENTRIES (with unique id and slot) or tool name to WEAPON_TOOL_NAMES in studio/build/WorldBuild.luau matching the new catalog file.
]]
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")
local StarterGui = game:GetService("StarterGui")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local ArenaCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Arenas"))
local WeaponCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Weapons"))

if not Workspace:GetAttribute("PipelineTestMode") then
	return
end

-- Names come from Config; the fallbacks only guard against a Config file that is missing a key.
local LOBBY_NAME: string = Config.LOBBY_NAME or "Lobby"
local LOBBY_SPAWN_NAME: string = Config.LOBBY_SPAWN_NAME or "LobbySpawn"
local LOBBY_SIZE_X: number = Config.LOBBY_SIZE_X or 80
local LOBBY_SIZE_Z: number = Config.LOBBY_SIZE_Z or 80
local ARENAS_FOLDER_NAME: string = Config.ARENAS_FOLDER_NAME or "Arenas"
local ARENA_SPACING: number = Config.ARENA_SPACING or 400
local PLAYER_SPAWN_NAME: string = Config.PLAYER_SPAWN_NAME or "PlayerSpawn"
local ENEMY_SPAWNS_NAME: string = Config.ENEMY_SPAWNS_NAME or "EnemySpawns"
local TAG_ENEMY_SPAWN: string = Config.TAG_ENEMY_SPAWN or "EnemySpawn"
local WEAPONS_FOLDER_NAME: string = Config.WEAPONS_FOLDER_NAME or "Weapons"
local WAVE_HUD_NAME: string = Config.WAVE_HUD_NAME or "WaveHud"
local WAVE_LABEL_NAME: string = Config.WAVE_LABEL_NAME or "WaveLabel"
local ENEMIES_LABEL_NAME: string = Config.ENEMIES_LABEL_NAME or "EnemiesLabel"
local STATUS_LABEL_NAME: string = Config.STATUS_LABEL_NAME or "StatusLabel"

local SIZE_TOLERANCE: number = 0.1
local POSITION_TOLERANCE: number = 0.5
local TOOL_GRIP_MAX_OFFSET: number = Config.TOOL_GRIP_MAX_OFFSET or 10

-- WeaponCatalog.all() may include the module's own functions; keep only real entries.
local function getWeaponEntries(): { any }
	local ok, list = pcall(function()
		return WeaponCatalog.all()
	end)
	if ok and type(list) == "table" then
		local clean: { any } = {}
		for _, entry in ipairs(list) do
			if type(entry) == "table" and type(entry.toolName) == "string" then
				table.insert(clean, entry)
			end
		end
		if #clean > 0 then
			return clean
		end
	end
	local result: { any } = {}
	local catalog = Shared:FindFirstChild("Catalog")
	local folder = catalog and catalog:FindFirstChild("Weapons")
	if folder then
		for _, child in ipairs(folder:GetChildren()) do
			if child:IsA("ModuleScript") and child.Name ~= "init" then
				local okEntry, entry = pcall(require, child)
				if okEntry and type(entry) == "table" and type(entry.toolName) == "string" then
					table.insert(result, entry)
				end
			end
		end
	end
	return result
end

local function testWorldHasLobby(): (boolean, string?)
	local lobby = Workspace:FindFirstChild(LOBBY_NAME)
	if not lobby or not lobby:IsA("Model") then
		return false, "lobby model not found in Workspace"
	end
	local floor = lobby:FindFirstChild("Floor")
	if not floor or not floor:IsA("BasePart") then
		return false, "lobby floor part not found"
	end
	if
		math.abs(floor.Size.X - LOBBY_SIZE_X) > SIZE_TOLERANCE
		or math.abs(floor.Size.Z - LOBBY_SIZE_Z) > SIZE_TOLERANCE
	then
		return false,
			string.format(
				"lobby floor size is (%.1f, %.1f), expected (%.1f, %.1f)",
				floor.Size.X,
				floor.Size.Z,
				LOBBY_SIZE_X,
				LOBBY_SIZE_Z
			)
	end
	local spawn = lobby:FindFirstChild(LOBBY_SPAWN_NAME)
	if not spawn or not spawn:IsA("SpawnLocation") then
		return false, "lobby spawn location not found"
	end
	return true
end

local function testWorldHasArenas(): (boolean, string?)
	local arenasFolder = Workspace:FindFirstChild(ARENAS_FOLDER_NAME)
	if not arenasFolder or not arenasFolder:IsA("Folder") then
		return false, "arenas folder not found in Workspace"
	end
	local entries = ArenaCatalog.all()
	if #entries == 0 then
		return false, "no arena entries in ArenaCatalog"
	end
	for index, entry in ipairs(entries) do
		local arena = arenasFolder:FindFirstChild(entry.id)
		if not arena or not arena:IsA("Model") then
			return false, "arena model missing: " .. tostring(entry.id)
		end
		local floor = arena:FindFirstChild("Floor")
		if not floor or not floor:IsA("BasePart") then
			return false, "arena floor missing: " .. tostring(entry.id)
		end
		if
			math.abs(floor.Size.X - entry.sizeX) > SIZE_TOLERANCE
			or math.abs(floor.Size.Z - entry.sizeZ) > SIZE_TOLERANCE
		then
			return false,
				string.format(
					"arena %s floor size is (%.1f, %.1f), expected (%.1f, %.1f)",
					entry.id,
					floor.Size.X,
					floor.Size.Z,
					entry.sizeX,
					entry.sizeZ
				)
		end
		local slot = if type(entry.slot) == "number" then entry.slot else index
		local expectedX = slot * ARENA_SPACING
		if math.abs(floor.Position.X - expectedX) > POSITION_TOLERANCE then
			return false,
				string.format(
					"arena %s center X is %.1f, expected %.1f",
					entry.id,
					floor.Position.X,
					expectedX
				)
		end
		for _, wallName in ipairs({ "WallLeft", "WallRight", "WallFront", "WallBack" }) do
			local wall = arena:FindFirstChild(wallName)
			if not wall or not wall:IsA("BasePart") then
				return false, string.format("arena %s is missing %s", entry.id, wallName)
			end
		end
	end
	return true
end

local function areasOverlap2D(first: BasePart, second: BasePart): boolean
	local firstMinX = first.Position.X - first.Size.X / 2
	local firstMaxX = first.Position.X + first.Size.X / 2
	local firstMinZ = first.Position.Z - first.Size.Z / 2
	local firstMaxZ = first.Position.Z + first.Size.Z / 2

	local secondMinX = second.Position.X - second.Size.X / 2
	local secondMaxX = second.Position.X + second.Size.X / 2
	local secondMinZ = second.Position.Z - second.Size.Z / 2
	local secondMaxZ = second.Position.Z + second.Size.Z / 2

	return firstMinX < secondMaxX
		and firstMaxX > secondMinX
		and firstMinZ < secondMaxZ
		and firstMaxZ > secondMinZ
end

local function testWorldAreasDoNotOverlap(): (boolean, string?)
	local lobby = Workspace:FindFirstChild(LOBBY_NAME)
	if not lobby or not lobby:IsA("Model") then
		return false, "lobby model not found in Workspace"
	end
	local lobbyFloor = lobby:FindFirstChild("Floor")
	if not lobbyFloor or not lobbyFloor:IsA("BasePart") then
		return false, "lobby floor part not found"
	end

	local arenasFolder = Workspace:FindFirstChild(ARENAS_FOLDER_NAME)
	if not arenasFolder or not arenasFolder:IsA("Folder") then
		return false, "arenas folder not found in Workspace"
	end

	local entries = ArenaCatalog.all()
	for _, entry in ipairs(entries) do
		local arena = arenasFolder:FindFirstChild(entry.id)
		if not arena or not arena:IsA("Model") then
			return false, "arena model missing: " .. tostring(entry.id)
		end
		local floor = arena:FindFirstChild("Floor")
		if not floor or not floor:IsA("BasePart") then
			return false, "arena floor missing: " .. tostring(entry.id)
		end
		if areasOverlap2D(lobbyFloor, floor) then
			return false, "lobby overlaps arena " .. tostring(entry.id)
		end
	end

	local arenas = arenasFolder:GetChildren()
	for i = 1, #arenas do
		for j = i + 1, #arenas do
			local first = arenas[i]
			local second = arenas[j]
			local firstFloor = first:FindFirstChild("Floor")
			local secondFloor = second:FindFirstChild("Floor")
			if
				firstFloor
				and secondFloor
				and firstFloor:IsA("BasePart")
				and secondFloor:IsA("BasePart")
			then
				if areasOverlap2D(firstFloor, secondFloor) then
					return false,
						string.format("arena %s overlaps arena %s", first.Name, second.Name)
				end
			end
		end
	end
	return true
end

local function testWorldHasSpawns(): (boolean, string?)
	local lobby = Workspace:FindFirstChild(LOBBY_NAME)
	if not lobby or not lobby:IsA("Model") then
		return false, "lobby model not found in Workspace"
	end
	local lobbySpawn = lobby:FindFirstChild(LOBBY_SPAWN_NAME)
	if not lobbySpawn or not lobbySpawn:IsA("SpawnLocation") then
		return false, "lobby spawn location not found"
	end

	local arenasFolder = Workspace:FindFirstChild(ARENAS_FOLDER_NAME)
	if not arenasFolder or not arenasFolder:IsA("Folder") then
		return false, "arenas folder not found in Workspace"
	end

	for _, entry in ipairs(ArenaCatalog.all()) do
		local arena = arenasFolder:FindFirstChild(entry.id)
		if not arena or not arena:IsA("Model") then
			return false, "arena model missing: " .. tostring(entry.id)
		end
		local playerSpawn = arena:FindFirstChild(PLAYER_SPAWN_NAME)
		if not playerSpawn or not playerSpawn:IsA("SpawnLocation") then
			return false, "player spawn missing in arena " .. tostring(entry.id)
		end
		local enemySpawns = arena:FindFirstChild(ENEMY_SPAWNS_NAME)
		if not enemySpawns or not enemySpawns:IsA("Folder") then
			return false, "enemy spawns folder missing in arena " .. tostring(entry.id)
		end
		local parts = enemySpawns:GetChildren()
		if #parts ~= entry.enemySpawnCount then
			return false,
				string.format(
					"arena %s has %d enemy spawns, expected %d",
					entry.id,
					#parts,
					entry.enemySpawnCount
				)
		end
		for _, part in ipairs(parts) do
			if not CollectionService:HasTag(part, TAG_ENEMY_SPAWN) then
				return false,
					string.format(
						"enemy spawn %s in arena %s is missing tag %s",
						part.Name,
						entry.id,
						TAG_ENEMY_SPAWN
					)
			end
		end
	end
	return true
end

local function checkToolGeometry(tool: Tool, handle: BasePart): (boolean, string?)
	if tool.Grip.Position.Magnitude > TOOL_GRIP_MAX_OFFSET then
		return false, string.format("tool %s Grip offset exceeds tolerance", tool.Name)
	end
	for _, descendant in ipairs(tool:GetDescendants()) do
		if descendant:IsA("BasePart") and descendant ~= handle then
			if descendant.CanCollide then
				return false,
					string.format("tool %s part %s has CanCollide true", tool.Name, descendant.Name)
			end
			local welded = false
			for _, joint in ipairs(tool:GetDescendants()) do
				if joint:IsA("WeldConstraint") then
					if
						(joint.Part0 == handle and joint.Part1 == descendant)
						or (joint.Part1 == handle and joint.Part0 == descendant)
					then
						welded = true
						break
					end
				elseif joint:IsA("JointInstance") then
					if
						(joint.Part0 == handle and joint.Part1 == descendant)
						or (joint.Part1 == handle and joint.Part0 == descendant)
					then
						welded = true
						break
					end
				end
			end
			if not welded then
				return false,
					string.format(
						"tool %s part %s is not welded to Handle",
						tool.Name,
						descendant.Name
					)
			end
		end
	end
	return true
end

local function testWorldHasWeaponTools(): (boolean, string?)
	local weaponsFolder = ServerStorage:FindFirstChild(WEAPONS_FOLDER_NAME)
	if not weaponsFolder or not weaponsFolder:IsA("Folder") then
		return false, "weapons folder missing in ServerStorage"
	end
	local entries = getWeaponEntries()
	if #entries == 0 then
		return false, "no weapon entries found"
	end
	for _, entry in ipairs(entries) do
		local tool = weaponsFolder:FindFirstChild(entry.toolName)
		if not tool or not tool:IsA("Tool") then
			return false, "tool missing: " .. tostring(entry.toolName)
		end
		local handle = tool:FindFirstChild("Handle")
		if not handle or not handle:IsA("BasePart") then
			return false, "tool handle missing: " .. tostring(entry.toolName)
		end
		if not tool.RequiresHandle then
			return false, "tool RequiresHandle is false: " .. tostring(entry.toolName)
		end
		local geomOk, geomReason = checkToolGeometry(tool, handle)
		if not geomOk then
			return false, geomReason
		end
	end
	return true
end

local function testWorldHasHud(): (boolean, string?)
	local hud = StarterGui:FindFirstChild(WAVE_HUD_NAME)
	if not hud or not hud:IsA("ScreenGui") then
		return false, "HUD screen gui missing in StarterGui"
	end
	for _, labelName in ipairs({ WAVE_LABEL_NAME, ENEMIES_LABEL_NAME, STATUS_LABEL_NAME }) do
		local label = hud:FindFirstChild(labelName)
		if not label or not label:IsA("TextLabel") then
			return false, "HUD label missing: " .. tostring(labelName)
		end
	end
	return true
end

local tests: { { name: string, run: () -> (boolean, string?) } } = {
	{ name = "world-has-lobby", run = testWorldHasLobby },
	{ name = "world-has-arenas", run = testWorldHasArenas },
	{ name = "world-areas-do-not-overlap", run = testWorldAreasDoNotOverlap },
	{ name = "world-has-spawns", run = testWorldHasSpawns },
	{ name = "world-has-weapon-tools", run = testWorldHasWeaponTools },
	{ name = "world-has-hud", run = testWorldHasHud },
}

for _, test in ipairs(tests) do
	local ok, passed, reason = pcall(test.run)
	if ok and passed then
		print("PIPELINE_PASS: " .. test.name)
	else
		local message = if ok then tostring(reason or "assertion failed") else tostring(passed)
		print("PIPELINE_FAIL: " .. test.name .. ": " .. message)
	end
end

Workspace:SetAttribute("TestDone_WorldTest", true)
print("PIPELINE_DONE")
