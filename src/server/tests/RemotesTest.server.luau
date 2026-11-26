--!strict
--[[
FILE: src/server/tests/RemotesTest.server.luau
OWNER TASK: remotes
KIND: test
PURPOSE: Implements the Remotes module for server-side communication handling, including initialization, validation, rate-limiting, and dispatching.
USES: Remotes, Config
VALUES USED: REMOTES_FOLDER_NAME, REMOTE_READY, REMOTE_SELECT_MODE, REMOTE_SELECT_ARENA, REMOTE_BUY_UPGRADE, REMOTE_NOTIFY, REMOTE_MIN_INTERVAL
HOW TO CHANGE: Modify Config.REMOTE_MIN_INTERVAL to adjust the anti-spam cooldown; add new names to the Remotes.init function's 'names' list.
HOW TO ADD: Invoke Remotes.on(name, validator, handler) from other server modules to register behavior for new remote communication.
]]
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerScriptService = game:GetService("ServerScriptService")

if not game:GetService("Workspace"):GetAttribute("PipelineTestMode") then
	return
end

local Modules = ServerScriptService:WaitForChild("Server"):WaitForChild("Modules")
local Remotes = require(Modules:WaitForChild("Remotes"))

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))

local function test_remotes_exist()
	Remotes.init()
	local folder = ReplicatedStorage:FindFirstChild(Config.REMOTES_FOLDER_NAME)
	if not folder then
		error("Remotes folder missing")
	end

	local expected = {
		Config.REMOTE_READY,
		Config.REMOTE_SELECT_MODE,
		Config.REMOTE_SELECT_ARENA,
		Config.REMOTE_BUY_UPGRADE,
		Config.REMOTE_NOTIFY,
	}

	for _, name in expected do
		local remote = folder:FindFirstChild(name)
		if not remote or not remote:IsA("RemoteEvent") then
			error("RemoteEvent missing: " .. name)
		end
	end
	print("PIPELINE_PASS: remotes-exist")
end

local function test_remote_ignores_bad_payload()
	local ranCount = 0
	local testRemote = Config.REMOTE_READY

	-- Reset state for test
	Remotes.on(testRemote, function(payload)
		return type(payload) == "boolean"
	end, function(_player, _payload)
		ranCount += 1
	end)

	-- We need a "player" object for dispatch. A table works as a key in Remotes registry.
	-- Using a mock folder as a player instance for the registry keys.
	local mockPlayer = Instance.new("Folder")

	-- Test 1: Bad payload (string instead of boolean)
	Remotes.dispatch(mockPlayer :: any, testRemote, "not a boolean")
	if ranCount ~= 0 then
		error("Handler ran with invalid payload type")
	end

	-- Test 2: Good payload (wait for cooldown if any)
	task.wait(Config.REMOTE_MIN_INTERVAL + 0.1)
	Remotes.dispatch(mockPlayer :: any, testRemote, true)
	if ranCount ~= 1 then
		error("Handler failed to run with valid payload")
	end

	mockPlayer:Destroy()
	print("PIPELINE_PASS: remote-ignores-bad-payload")
end

-- Run tests
local function run()
	local success, err

	success, err = pcall(test_remotes_exist)
	if not success then
		print("PIPELINE_FAIL: remotes-exist: " .. tostring(err))
	end

	success, err = pcall(test_remote_ignores_bad_payload)
	if not success then
		print("PIPELINE_FAIL: remote-ignores-bad-payload: " .. tostring(err))
	end

	game:GetService("Workspace"):SetAttribute("TestDone_RemotesTest", true)
	print("PIPELINE_DONE")
end

task.spawn(run)
