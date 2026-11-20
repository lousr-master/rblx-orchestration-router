--!strict
local Players = game:GetService("Players")
local TweenService = game:GetService("TweenService")
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))

local player = Players.LocalPlayer
local gripNormal = CFrame.new(0, -1.2, 0)
local gripSlash = CFrame.new(0, -1.2, 0) * CFrame.Angles(math.rad(-60), 0, 0)

local boundTools = setmetatable({}, { __mode = "k" }) :: { [Tool]: boolean }

local function setupSword(tool: Tool)
	if boundTools[tool] then
		return
	end
	boundTools[tool] = true

	local isSwinging = false
	tool.Activated:Connect(function()
		if isSwinging or not tool.Parent or not tool.Parent:IsA("Model") then
			return
		end
		isSwinging = true

		local tweenOut = TweenService:Create(
			tool,
			TweenInfo.new(0.1, Enum.EasingStyle.Quad, Enum.EasingDirection.Out),
			{ Grip = gripSlash }
		)
		local tweenIn = TweenService:Create(
			tool,
			TweenInfo.new(0.2, Enum.EasingStyle.Quad, Enum.EasingDirection.In),
			{ Grip = gripNormal }
		)

		tweenOut:Play()
		tweenOut.Completed:Once(function()
			tweenIn:Play()
			tweenIn.Completed:Once(function()
				isSwinging = false
			end)
		end)
	end)
end

local function onCharacterAdded(char: Model)
	char.ChildAdded:Connect(function(child)
		if child:IsA("Tool") and child.Name == Config.SWORD_NAME then
			setupSword(child)
		end
	end)
	for _, child in ipairs(char:GetChildren()) do
		if child:IsA("Tool") and child.Name == Config.SWORD_NAME then
			setupSword(child)
		end
	end
end

player.CharacterAdded:Connect(onCharacterAdded)
if player.Character then
	onCharacterAdded(player.Character)
end
