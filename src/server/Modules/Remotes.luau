--!strict
--[[
FILE: src/server/Modules/Remotes.luau
OWNER TASK: remotes
KIND: core
PURPOSE: Implements the Remotes module for server-side communication handling, including initialization, validation, rate-limiting, and dispatching.
USES: Config
VALUES USED: REMOTES_FOLDER_NAME, REMOTE_READY, REMOTE_SELECT_MODE, REMOTE_SELECT_ARENA, REMOTE_BUY_UPGRADE, REMOTE_NOTIFY, REMOTE_MIN_INTERVAL
HOW TO CHANGE: Modify Config.REMOTE_MIN_INTERVAL to adjust the anti-spam cooldown; add new names to the Remotes.init function's 'names' list.
HOW TO ADD: Invoke Remotes.on(name, validator, handler) from other server modules to register behavior for new remote communication.
]]
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Players = game:GetService("Players")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))

type Validator = (payload: any) -> boolean
type Handler = (player: Player, payload: any) -> ()

type RemoteRegistry = {
	validate: Validator,
	handler: Handler,
}

local Remotes = {}

local registry: { [string]: RemoteRegistry } = {}
local connections: { [string]: RBXScriptConnection } = {}
local playerLastUse: { [Player]: { [string]: number } } = {}

-- Clean up player data when they leave
Players.PlayerRemoving:Connect(function(player)
	playerLastUse[player] = nil
end)

function Remotes.init()
	local folder = ReplicatedStorage:FindFirstChild(Config.REMOTES_FOLDER_NAME)
	if not folder then
		folder = Instance.new("Folder")
		folder.Name = Config.REMOTES_FOLDER_NAME
		folder.Parent = ReplicatedStorage
	end

	local names = {
		Config.REMOTE_READY,
		Config.REMOTE_SELECT_MODE,
		Config.REMOTE_SELECT_ARENA,
		Config.REMOTE_BUY_UPGRADE,
		Config.REMOTE_NOTIFY,
	}

	for _, name in names do
		local remote = folder:FindFirstChild(name)
		if not remote then
			remote = Instance.new("RemoteEvent")
			remote.Name = name
			remote.Parent = folder
		end

		if not connections[name] then
			connections[name] = (remote :: RemoteEvent).OnServerEvent:Connect(
				function(player: Player, payload: any)
					Remotes.dispatch(player, name, payload)
				end
			)
		end
	end
end

function Remotes.on(name: string, validate: Validator, handler: Handler)
	registry[name] = {
		validate = validate,
		handler = handler,
	}
end

function Remotes.dispatch(player: Player, name: string, payload: any)
	-- Cooldown check
	local now = os.clock()
	local pData = playerLastUse[player]
	if not pData then
		pData = {}
		playerLastUse[player] = pData
	end

	local last = pData[name] or 0
	if now - last < Config.REMOTE_MIN_INTERVAL then
		return
	end
	pData[name] = now

	-- Registry check
	local entry = registry[name]
	if not entry then
		return
	end

	-- Validation check
	local success, isValid = pcall(entry.validate, payload)
	if not success or not isValid then
		return
	end

	-- Execute handler
	pcall(entry.handler, player, payload)
end

function Remotes.notify(player: Player, text: string)
	local folder = ReplicatedStorage:FindFirstChild(Config.REMOTES_FOLDER_NAME)
	if not folder then
		return
	end
	local remote = folder:FindFirstChild(Config.REMOTE_NOTIFY)
	if remote and remote:IsA("RemoteEvent") then
		remote:FireClient(player, text)
	end
end

return Remotes
