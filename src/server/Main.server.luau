--!strict

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Config = require(game:GetService("ReplicatedStorage").Shared.Config)

task.spawn(function()
	local RemotesFolder = Instance.new("Folder")
	RemotesFolder.Name = "Remotes"
	RemotesFolder.Parent = ReplicatedStorage

	print(Config.GAME_NAME)
end)
