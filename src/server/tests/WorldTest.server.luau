--!strict
--[[
FILE: src/server/tests/WorldTest.server.luau
OWNER TASK: world-build-v2
KIND: test
PURPOSE: Generated module.
USES: Config
VALUES USED: LOBBY_NAME, LOBBY_SPAWN_NAME, ARENAS_FOLDER_NAME, DEFAULT_ARENA, PLAYER_SPAWN_NAME, ENEMY_SPAWNS_NAME, TAG_ENEMY_SPAWN, WEAPONS_FOLDER_NAME, WAVE_HUD_NAME, WAVE_LABEL_NAME, ENEMIES_LABEL_NAME, STATUS_LABEL_NAME
HOW TO CHANGE: Edit this file or its Config values.
HOW TO ADD: none
]]
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")
local StarterGui = game:GetService("StarterGui")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))

if not Workspace:GetAttribute("PipelineTestMode") then
	return
end

local function testWorldHasLobby(): (boolean, string?)
	local lobby = Workspace:FindFirstChild(Config.LOBBY_NAME)
	if not lobby then
		return false, "Lobby model not found in Workspace"
	end
	local floor = lobby:FindFirstChild("Floor")
	if not floor then
		return false, "Lobby missing Floor"
	end
	local spawn = lobby:FindFirstChild(Config.LOBBY_SPAWN_NAME)
	if not spawn or not spawn:IsA("SpawnLocation") then
		return false, "Lobby missing LobbySpawn SpawnLocation"
	end
	return true, nil
end

local function testWorldHasArenas(): (boolean, string?)
	local arenasFolder = Workspace:FindFirstChild(Config.ARENAS_FOLDER_NAME)
	if not arenasFolder then
		return false, "Arenas folder not found in Workspace"
	end
	local arena = arenasFolder:FindFirstChild(Config.DEFAULT_ARENA)
	if not arena then
		return false, "Default arena model not found in Arenas folder"
	end
	local playerSpawn = arena:FindFirstChild(Config.PLAYER_SPAWN_NAME)
	if not playerSpawn or not playerSpawn:IsA("SpawnLocation") then
		return false, "Arena missing PlayerSpawn SpawnLocation"
	end
	local spawnsFolder = arena:FindFirstChild(Config.ENEMY_SPAWNS_NAME)
	if not spawnsFolder then
		return false, "Arena missing EnemySpawns folder"
	end
	return true, nil
end

local function testWorldHasSpawns(): (boolean, string?)
	local arenasFolder = Workspace:FindFirstChild(Config.ARENAS_FOLDER_NAME)
	if not arenasFolder then
		return false, "Arenas folder not found"
	end
	local arena = arenasFolder:FindFirstChild(Config.DEFAULT_ARENA)
	if not arena then
		return false, "Arena not found"
	end
	local spawnsFolder = arena:FindFirstChild(Config.ENEMY_SPAWNS_NAME)
	if not spawnsFolder then
		return false, "EnemySpawns folder not found"
	end
	local count = 0
	for _, child in ipairs(spawnsFolder:GetChildren()) do
		if child:IsA("BasePart") and CollectionService:HasTag(child, Config.TAG_ENEMY_SPAWN) then
			count += 1
		end
	end
	if count < 6 then
		return false, string.format("Expected at least 6 enemy spawns, found %d", count)
	end
	return true, nil
end

local function testWorldHasWeaponTools(): (boolean, string?)
	local weaponsFolder = ServerStorage:FindFirstChild(Config.WEAPONS_FOLDER_NAME)
	if not weaponsFolder then
		return false, "Weapons folder not found"
	end
	local sword = weaponsFolder:FindFirstChild("Sword")
	if not sword or not sword:IsA("Tool") then
		return false, "Sword tool not found in ServerStorage.Weapons"
	end
	local handle = sword:FindFirstChild("Handle")
	if not handle or not handle:IsA("BasePart") then
		return false, "Sword missing Handle part"
	end
	return true, nil
end

local function testWorldHasHud(): (boolean, string?)
	local hud = StarterGui:FindFirstChild(Config.WAVE_HUD_NAME)
	if not hud or not hud:IsA("ScreenGui") then
		return false, "WaveHud not found in StarterGui"
	end
	if not hud:FindFirstChild(Config.WAVE_LABEL_NAME, true) then
		return false, "WaveHud missing WaveLabel"
	end
	if not hud:FindFirstChild(Config.ENEMIES_LABEL_NAME, true) then
		return false, "WaveHud missing EnemiesLabel"
	end
	if not hud:FindFirstChild(Config.STATUS_LABEL_NAME, true) then
		return false, "WaveHud missing StatusLabel"
	end
	return true, nil
end

local function runTests()
	local tests = {
		{ name = "world-has-lobby", func = testWorldHasLobby },
		{ name = "world-has-arenas", func = testWorldHasArenas },
		{ name = "world-has-spawns", func = testWorldHasSpawns },
		{ name = "world-has-weapon-tools", func = testWorldHasWeaponTools },
		{ name = "world-has-hud", func = testWorldHasHud },
	}

	for _, test in ipairs(tests) do
		local success, passed, errMsg = pcall(test.func)
		if success and passed == true then
			print(string.format("PIPELINE_PASS: %s", test.name))
		else
			print(
				string.format(
					"PIPELINE_FAIL: %s: %s",
					test.name,
					tostring(errMsg or passed or "error")
				)
			)
		end
	end

	Workspace:SetAttribute("TestDone_WorldTest", true)
	print("PIPELINE_DONE")
end

runTests()
