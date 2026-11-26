--!strict
--[[
FILE: src/server/tests/MatchTest.server.luau
OWNER TASK: match-service
KIND: test
PURPOSE: Implements the server-side match flow (Lobby, Starting countdown, Round, Results) with remote voting/ready handlers and a playtest suite for match startup and mode/arena catalog validation.
USES: Config, Catalog/Modes, Catalog/Arenas, Catalog/Waves
VALUES USED: ATTR_MATCH_STATE, MATCH_ROUND, DEFAULT_MODE, DEFAULT_ARENA, ATTR_MODE_ID, ATTR_ARENA_ID
HOW TO CHANGE: Adjust lobby autostart, countdown, results timings, default mode/arena IDs, or state/attribute names in src/shared/Config/Match.luau.
HOW TO ADD: Add new modes in src/shared/Catalog/Modes/ or arenas in src/shared/Catalog/Arenas/; MatchService vote resolution and MatchTest catalog checks will pick them up automatically.
]]
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local ModeCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Modes"))
local ArenaCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Arenas"))
local WaveCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Waves"))

if not Workspace:GetAttribute("PipelineTestMode") then
	return
end

local ROUND_WAIT_SECONDS: number = 10
local POLL_SECONDS: number = 0.2

local function waitForRound(timeoutSeconds: number): boolean
	local deadline = os.clock() + timeoutSeconds
	while os.clock() < deadline do
		if Workspace:GetAttribute(Config.ATTR_MATCH_STATE) == Config.MATCH_ROUND then
			return true
		end
		task.wait(POLL_SECONDS)
	end
	return Workspace:GetAttribute(Config.ATTR_MATCH_STATE) == Config.MATCH_ROUND
end

local function countCatalogModules(folder: Instance): number
	local count = 0
	for _, child in ipairs(folder:GetChildren()) do
		if child:IsA("ModuleScript") and child.Name ~= "init" then
			count += 1
		end
	end
	return count
end

local function testMatchReachesRound()
	if not waitForRound(ROUND_WAIT_SECONDS) then
		error(
			string.format(
				"MatchState did not reach %s within %ds (got %s)",
				Config.MATCH_ROUND,
				ROUND_WAIT_SECONDS,
				tostring(Workspace:GetAttribute(Config.ATTR_MATCH_STATE))
			)
		)
	end
	print("PIPELINE_PASS: match-reaches-round")
end

local function testModesValid()
	local modesFolder = Shared:WaitForChild("Catalog"):WaitForChild("Modes")
	local moduleCount = countCatalogModules(modesFolder)
	local entries = ModeCatalog.all()

	assert(#entries >= 1, "ModeCatalog must contain at least one entry")
	assert(
		#entries == moduleCount,
		string.format("ModeCatalog loaded %d of %d mode modules", #entries, moduleCount)
	)
	assert(ModeCatalog.get(Config.DEFAULT_MODE) ~= nil, "DEFAULT_MODE missing from ModeCatalog")

	for _, entry in ipairs(entries) do
		assert(type(entry.id) == "string" and #entry.id > 0, "Invalid mode id")
		assert(
			type(entry.displayName) == "string" and #entry.displayName > 0,
			entry.id .. ": invalid displayName"
		)
		assert(
			type(entry.healthMultiplier) == "number" and entry.healthMultiplier > 0,
			entry.id .. ": invalid healthMultiplier"
		)
		assert(
			type(entry.speedMultiplier) == "number" and entry.speedMultiplier > 0,
			entry.id .. ": invalid speedMultiplier"
		)
		assert(
			type(entry.damageMultiplier) == "number" and entry.damageMultiplier > 0,
			entry.id .. ": invalid damageMultiplier"
		)
		assert(
			type(entry.coinMultiplier) == "number" and entry.coinMultiplier >= 0,
			entry.id .. ": invalid coinMultiplier"
		)
		assert(
			type(entry.waveIds) == "table" and #entry.waveIds > 0,
			entry.id .. ": invalid waveIds"
		)
		for _, waveId in ipairs(entry.waveIds) do
			assert(
				type(waveId) == "string" and WaveCatalog.get(waveId) ~= nil,
				entry.id .. ": unknown waveId " .. tostring(waveId)
			)
		end
		assert(type(entry.endless) == "boolean", entry.id .. ": invalid endless")
		assert(
			type(entry.endlessGrowth) == "number" and entry.endlessGrowth >= 0,
			entry.id .. ": invalid endlessGrowth"
		)
		assert(ModeCatalog.get(entry.id) ~= nil, entry.id .. ": ModeCatalog.get failed")
	end

	print("PIPELINE_PASS: modes-valid")
end

local function testArenasValid()
	local arenasFolder = Shared:WaitForChild("Catalog"):WaitForChild("Arenas")
	local moduleCount = countCatalogModules(arenasFolder)
	local entries = ArenaCatalog.all()

	assert(#entries >= 1, "ArenaCatalog must contain at least one entry")
	assert(
		#entries == moduleCount,
		string.format("ArenaCatalog loaded %d of %d arena modules", #entries, moduleCount)
	)
	assert(ArenaCatalog.get(Config.DEFAULT_ARENA) ~= nil, "DEFAULT_ARENA missing from ArenaCatalog")

	for _, entry in ipairs(entries) do
		assert(type(entry.id) == "string" and #entry.id > 0, "Invalid arena id")
		assert(
			type(entry.displayName) == "string" and #entry.displayName > 0,
			entry.id .. ": invalid displayName"
		)
		assert(type(entry.sizeX) == "number" and entry.sizeX > 0, entry.id .. ": invalid sizeX")
		assert(type(entry.sizeZ) == "number" and entry.sizeZ > 0, entry.id .. ": invalid sizeZ")
		assert(
			type(entry.wallHeight) == "number" and entry.wallHeight > 0,
			entry.id .. ": invalid wallHeight"
		)
		assert(typeof(entry.floorColor) == "Color3", entry.id .. ": invalid floorColor")
		assert(typeof(entry.wallColor) == "Color3", entry.id .. ": invalid wallColor")
		assert(
			type(entry.enemySpawnCount) == "number"
				and math.floor(entry.enemySpawnCount) == entry.enemySpawnCount
				and entry.enemySpawnCount >= 1
				and entry.enemySpawnCount <= 12,
			entry.id .. ": invalid enemySpawnCount"
		)
		assert(type(entry.props) == "table", entry.id .. ": invalid props")
		assert(ArenaCatalog.get(entry.id) ~= nil, entry.id .. ": ArenaCatalog.get failed")
	end

	print("PIPELINE_PASS: arenas-valid")
end

local function testMatchUsesDefaultIds()
	if not waitForRound(ROUND_WAIT_SECONDS) then
		error("MatchState did not reach Round before checking default ids")
	end

	local modeId = Workspace:GetAttribute(Config.ATTR_MODE_ID)
	local arenaId = Workspace:GetAttribute(Config.ATTR_ARENA_ID)

	assert(
		modeId == Config.DEFAULT_MODE,
		string.format("Expected ModeId %s, got %s", Config.DEFAULT_MODE, tostring(modeId))
	)
	assert(
		arenaId == Config.DEFAULT_ARENA,
		string.format("Expected ArenaId %s, got %s", Config.DEFAULT_ARENA, tostring(arenaId))
	)

	print("PIPELINE_PASS: match-uses-default-ids")
end

local function runTests()
	local tests = {
		{ name = "match-reaches-round", func = testMatchReachesRound },
		{ name = "modes-valid", func = testModesValid },
		{ name = "arenas-valid", func = testArenasValid },
		{ name = "match-uses-default-ids", func = testMatchUsesDefaultIds },
	}

	for _, test in ipairs(tests) do
		local ok, err = pcall(test.func)
		if not ok then
			print(string.format("PIPELINE_FAIL: %s: %s", test.name, tostring(err)))
		end
	end

	Workspace:SetAttribute("TestDone_MatchTest", true)
	print("PIPELINE_DONE")
end

task.spawn(runTests)
