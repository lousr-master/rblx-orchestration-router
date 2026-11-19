--!strict
local Players = game:GetService("Players")
local TweenService = game:GetService("TweenService")
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))

local player = Players.LocalPlayer
local gripNormal = CFrame.new(0, -1.2, 0)
local gripSlash = CFrame.new(0, -1.2, 0) * CFrame.Angles(math.rad(-60), 0, 0)

local function setupSword(tool: Tool)
	local connection
	connection = tool.Activated:Connect(function()
		if not tool.Parent or not tool.Parent:IsA("Model") then
			return
		end

		local info = TweenInfo.new(0.1, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
		local tweenOut = TweenService:Create(tool, info, { Grip = gripSlash })

		local infoBack = TweenInfo.new(0.2, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		local tweenIn = TweenService:Create(tool, infoBack, { Grip = gripNormal })

		tweenOut:Play()
		tweenOut.Completed:Connect(function()
			tweenIn:Play()
		end)
	end)

	tool.Destroying:Connect(function()
		if connection then
			connection:Disconnect()
		end
	end)
end

player.CharacterAdded:Connect(function(char)
	char.ChildAdded:Connect(function(child)
		if child:IsA("Tool") and child.Name == Config.SWORD_NAME then
			setupSword(child)
		end
	end)
end)

-- Check current character
if player.Character then
	for _, child in ipairs(player.Character:GetChildren()) do
		if child:IsA("Tool") and child.Name == Config.SWORD_NAME then
			setupSword(child)
		end
	end
end

-- Check backpack
player.Backpack.ChildAdded:Connect(function(child)
	if child:IsA("Tool") and child.Name == Config.SWORD_NAME then
		setupSword(child)
	end
end)

for _, child in ipairs(player.Backpack:GetChildren()) do
	if child:IsA("Tool") and child.Name == Config.SWORD_NAME then
		setupSword(child)
	end
end
