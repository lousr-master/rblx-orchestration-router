--!strict
--[[
FILE: src/server/Modules/PlayerData.luau
OWNER TASK: player-data
KIND: core
PURPOSE: Implements player profile management with DataStore persistence, attribute mirroring, and safe retry logic.
USES: Config
VALUES USED: START_COINS, ATTR_COINS, ATTR_XP, ATTR_LEVEL, SAVE_ENABLED, DATASTORE_NAME, AUTOSAVE_SECONDS
HOW TO CHANGE: Adjust START_COINS, AUTOSAVE_SECONDS, SAVE_ENABLED, or DATASTORE_NAME in src/shared/Config/Progress.luau.
HOW TO ADD: Use PlayerData.addCoins, PlayerData.addXp, or PlayerData.setUpgradeLevel from other server scripts to modify player progress.
]]
local Players = game:GetService("Players")
local DataStoreService = game:GetService("DataStoreService")
local Workspace = game:GetService("Workspace")
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))

local PlayerData = {}

export type Profile = {
	coins: number,
	xp: number,
	level: number,
	upgrades: { [string]: number },
}

local SAVE_RETRY_COUNT = 3
local SAVE_RETRY_DELAY = 1

local profiles: { [Player]: Profile } = {}
local currentStore: any = nil

-- Memory Store for testing and when saving is disabled
local MemoryStore = {}
MemoryStore.__index = MemoryStore

function MemoryStore.new()
	return setmetatable({ data = {} }, MemoryStore)
end

function MemoryStore:get(key: string)
	return self.data[key]
end

function MemoryStore:set(key: string, value: any)
	self.data[key] = value
	return true
end

-- DataStore Wrapper
local DataStoreWrapper = {}
DataStoreWrapper.__index = DataStoreWrapper

function DataStoreWrapper.new(name: string)
	local self = setmetatable({}, DataStoreWrapper)
	local success, store = pcall(function()
		return DataStoreService:GetDataStore(name)
	end)
	self.store = if success then store else nil
	return self
end

function DataStoreWrapper:get(key: string)
	if not self.store then
		return nil
	end
	local success, result = pcall(function()
		return self.store:GetAsync(key)
	end)
	return if success then result else nil
end

function DataStoreWrapper:set(key: string, value: any)
	if not self.store then
		return false
	end
	local success = pcall(function()
		self.store:SetAsync(key, value)
	end)
	return success
end

local function getDefaultProfile(): Profile
	return {
		coins = Config.START_COINS,
		xp = 0,
		level = 1,
		upgrades = {},
	}
end

local function copyProfile(profile: Profile): Profile
	return {
		coins = profile.coins,
		xp = profile.xp,
		level = profile.level,
		upgrades = table.clone(profile.upgrades),
	}
end

local function updateAttributes(player: Player, profile: Profile)
	player:SetAttribute(Config.ATTR_COINS, profile.coins)
	player:SetAttribute(Config.ATTR_XP, profile.xp)
	player:SetAttribute(Config.ATTR_LEVEL, profile.level)
end

function PlayerData.load(player: Player)
	local key = "Player_" .. tostring(player.UserId)
	local ok, data = pcall(function()
		if not currentStore then
			return nil
		end
		return currentStore:get(key)
	end)

	local profile: Profile
	if ok and type(data) == "table" then
		local loadedUpgrades: { [string]: number } = {}
		if type(data.upgrades) == "table" then
			for k, v in pairs(data.upgrades) do
				if type(k) == "string" and type(v) == "number" then
					loadedUpgrades[k] = v
				end
			end
		end
		profile = {
			coins = if type(data.coins) == "number" then data.coins else Config.START_COINS,
			xp = if type(data.xp) == "number" then data.xp else 0,
			level = if type(data.level) == "number" then data.level else 1,
			upgrades = loadedUpgrades,
		}
	else
		profile = getDefaultProfile()
	end

	profiles[player] = profile
	updateAttributes(player, profile)
end

function PlayerData.save(player: Player)
	local profile = profiles[player]
	if not profile or not currentStore then
		return
	end

	local key = "Player_" .. tostring(player.UserId)
	local payload = copyProfile(profile)

	for _ = 1, SAVE_RETRY_COUNT do
		local ok, saved = pcall(function()
			return currentStore:set(key, payload)
		end)
		if ok and saved ~= false then
			break
		end
		task.wait(SAVE_RETRY_DELAY)
	end
end

function PlayerData.get(player: Player): Profile
	local profile = profiles[player] or getDefaultProfile()
	return copyProfile(profile)
end

function PlayerData.addCoins(player: Player, n: number)
	local profile = profiles[player]
	if not profile then
		return
	end
	profile.coins += n
	updateAttributes(player, profile)
end

function PlayerData.addXp(player: Player, n: number)
	local profile = profiles[player]
	if not profile then
		return
	end
	profile.xp += n
	updateAttributes(player, profile)
end

function PlayerData.setUpgradeLevel(player: Player, id: string, level: number)
	local profile = profiles[player]
	if not profile then
		return
	end
	profile.upgrades[id] = level
end

function PlayerData.setStore(store: any)
	currentStore = store
end

-- Initialize Store
local isTestMode = Workspace:GetAttribute("PipelineTestMode") == true
if not Config.SAVE_ENABLED or isTestMode then
	currentStore = MemoryStore.new()
else
	currentStore = DataStoreWrapper.new(Config.DATASTORE_NAME)
end

-- Connections
Players.PlayerAdded:Connect(PlayerData.load)
Players.PlayerRemoving:Connect(function(player: Player)
	PlayerData.save(player)
	profiles[player] = nil
end)

for _, player in Players:GetPlayers() do
	task.spawn(PlayerData.load, player)
end

task.spawn(function()
	while true do
		task.wait(Config.AUTOSAVE_SECONDS)
		for _, player in Players:GetPlayers() do
			PlayerData.save(player)
		end
	end
end)

game:BindToClose(function()
	for _, player in Players:GetPlayers() do
		PlayerData.save(player)
	end
end)

return PlayerData
