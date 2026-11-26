--!strict
--[[
FILE: src/server/tests/PlayerDataTest.server.luau
OWNER TASK: player-data
KIND: test
PURPOSE: Implements player profile management with DataStore persistence, attribute mirroring, and safe retry logic.
USES: Config, PlayerData
VALUES USED: ATTR_LEVEL, START_COINS, ATTR_COINS, ATTR_XP
HOW TO CHANGE: Adjust START_COINS, AUTOSAVE_SECONDS, SAVE_ENABLED, or DATASTORE_NAME in src/shared/Config/Progress.luau.
HOW TO ADD: Use PlayerData.addCoins, PlayerData.addXp, or PlayerData.setUpgradeLevel from other server scripts to modify player progress.
]]
local Players = game:GetService("Players")
local ServerScriptService = game:GetService("ServerScriptService")
local Workspace = game:GetService("Workspace")
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))

if not Workspace:GetAttribute("PipelineTestMode") then
	return
end

local Modules = ServerScriptService:WaitForChild("Server"):WaitForChild("Modules")
local PlayerData = require(Modules:WaitForChild("PlayerData"))

local PLAYER_WAIT_SECONDS = 15
local LOAD_WAIT_SECONDS = 5

local function waitForPlayer(): Player
	local deadline = os.clock() + PLAYER_WAIT_SECONDS
	while os.clock() < deadline do
		local list = Players:GetPlayers()
		if #list > 0 then
			local player = list[1]
			local loadDeadline = os.clock() + LOAD_WAIT_SECONDS
			while os.clock() < loadDeadline and player:GetAttribute(Config.ATTR_LEVEL) == nil do
				task.wait(0.1)
			end
			return player
		end
		task.wait(0.1)
	end
	error("Timed out waiting for a Player in Players")
end

local function test_defaults()
	local player = waitForPlayer()
	local profile = PlayerData.get(player)

	assert(profile.coins == Config.START_COINS, "Default coins incorrect")
	assert(profile.xp == 0, "Default XP incorrect")
	assert(profile.level == 1, "Default level incorrect")
	assert(next(profile.upgrades) == nil, "Default upgrades should be empty")

	assert(
		player:GetAttribute(Config.ATTR_COINS) == Config.START_COINS,
		"ATTR_COINS default mismatch"
	)
	assert(player:GetAttribute(Config.ATTR_XP) == 0, "ATTR_XP default mismatch")
	assert(player:GetAttribute(Config.ATTR_LEVEL) == 1, "ATTR_LEVEL default mismatch")

	print("PIPELINE_PASS: player-data-defaults")
end

local function test_roundtrip()
	local player = waitForPlayer()

	local FakeStore = {}
	FakeStore.__index = FakeStore
	function FakeStore.new()
		return setmetatable({ data = {} }, FakeStore)
	end
	function FakeStore:get(key: string)
		return self.data[key]
	end
	function FakeStore:set(key: string, val: any)
		self.data[key] = val
		return true
	end

	local fakeStore = FakeStore.new()
	PlayerData.setStore(fakeStore)
	PlayerData.load(player)

	PlayerData.addCoins(player, 123)
	PlayerData.addXp(player, 456)
	PlayerData.setUpgradeLevel(player, "Speed", 5)

	PlayerData.save(player)

	local storeKey = "Player_" .. tostring(player.UserId)
	local savedData = fakeStore:get(storeKey)
	assert(savedData ~= nil, "Data should be saved in fake store")
	assert(savedData.coins == 123 + Config.START_COINS, "Coins mismatch in store")
	assert(savedData.xp == 456, "XP mismatch in store")
	assert(savedData.level == 1, "Level mismatch in store")
	assert(savedData.upgrades["Speed"] == 5, "Upgrade mismatch in store")

	-- Mutate in-memory state without saving, then reload from fake store to prove load restores saved data
	PlayerData.addCoins(player, 999)
	assert(PlayerData.get(player).coins == 1122 + Config.START_COINS, "In-memory mutation failed")

	PlayerData.load(player)

	local loaded = PlayerData.get(player)
	assert(loaded.coins == 123 + Config.START_COINS, "Loaded coins mismatch")
	assert(loaded.xp == 456, "Loaded XP mismatch")
	assert(loaded.level == 1, "Loaded level mismatch")
	assert(loaded.upgrades["Speed"] == 5, "Loaded upgrade level mismatch")
	assert(
		player:GetAttribute(Config.ATTR_COINS) == 123 + Config.START_COINS,
		"ATTR_COINS reload mismatch"
	)
	assert(player:GetAttribute(Config.ATTR_XP) == 456, "ATTR_XP reload mismatch")

	-- Reset player profile back to clean default state
	fakeStore.data = {}
	PlayerData.load(player)

	print("PIPELINE_PASS: player-data-fake-store-roundtrip")
end

local function run_tests()
	local ok, err = pcall(test_defaults)
	if not ok then
		print("PIPELINE_FAIL: player-data-defaults: " .. tostring(err))
	end

	ok, err = pcall(test_roundtrip)
	if not ok then
		print("PIPELINE_FAIL: player-data-fake-store-roundtrip: " .. tostring(err))
	end

	Workspace:SetAttribute("TestDone_PlayerDataTest", true)
	print("PIPELINE_DONE")
end

task.spawn(run_tests)
