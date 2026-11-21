--!strict
local Players = game:GetService("Players")
local TweenService = game:GetService("TweenService")
local Debris = game:GetService("Debris")
local Workspace = game:GetService("Workspace")
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))

local player = Players.LocalPlayer
local boundTools = setmetatable({}, { __mode = "k" }) :: { [Tool]: boolean }
local originalGrips = setmetatable({}, { __mode = "k" }) :: { [Tool]: CFrame }

local function createSlashArc(character: Model, slashSign: number)
	local root = character.PrimaryPart or character:FindFirstChild("HumanoidRootPart")
	if not root or not root:IsA("BasePart") then
		return
	end

	local arc = Instance.new("Part")
	arc.Name = "SlashArc"
	arc.Transparency = 0.4
	arc.Color = Config.Animation.SlashArcColor
	arc.Material = Enum.Material.Neon
	arc.Size = Config.Animation.SlashArcSize
	arc.Anchored = true
	arc.CanCollide = false
	arc.CFrame = root.CFrame
		* CFrame.new(0, 0, -3)
		* CFrame.Angles(0, math.rad(90), math.rad(18 * slashSign))
	arc.Parent = Workspace

	local info = TweenInfo.new(
		Config.Animation.SlashArcDuration,
		Enum.EasingStyle.Quad,
		Enum.EasingDirection.Out
	)
	local tween = TweenService:Create(arc, info, {
		Transparency = 1,
		CFrame = arc.CFrame * CFrame.new(-1, 0, 0),
	})
	tween:Play()
	Debris:AddItem(arc, Config.Animation.SlashArcDuration)
end

local function bindTool(tool: Tool)
	if boundTools[tool] then
		return
	end
	boundTools[tool] = true
	originalGrips[tool] = tool.Grip

	local slashSign = 1
	local isSwinging = false

	tool.AncestryChanged:Connect(function()
		local parent = tool.Parent
		if not parent or not parent:IsA("Model") then
			isSwinging = false
			local restGrip = originalGrips[tool]
			if restGrip then
				tool.Grip = restGrip
			end
		end
	end)

	tool.Activated:Connect(function()
		local char = tool.Parent
		if isSwinging or not char or not char:IsA("Model") then
			return
		end
		isSwinging = true

		local currentSign = slashSign
		slashSign = -slashSign

		local restGrip = originalGrips[tool]
		local windupGrip = restGrip
			* CFrame.Angles(
				math.rad(Config.Animation.SwordWindupAngle),
				0,
				math.rad(25 * currentSign)
			)
		local slashGrip = restGrip
			* CFrame.Angles(
				math.rad(Config.Animation.SwordSlashAngle),
				0,
				math.rad(-25 * currentSign)
			)
		local returnGrip = restGrip
			* CFrame.Angles(math.rad(Config.Animation.SwordReturnAngle), 0, 0)

		local infoWindup = TweenInfo.new(
			Config.Animation.SwordWindupTime,
			Enum.EasingStyle.Back,
			Enum.EasingDirection.Out
		)
		local infoSlash = TweenInfo.new(
			Config.Animation.SwordSlashTime,
			Enum.EasingStyle.Quad,
			Enum.EasingDirection.In
		)
		local infoReturn = TweenInfo.new(
			Config.Animation.SwordReturnTime,
			Enum.EasingStyle.Quad,
			Enum.EasingDirection.Out
		)

		local twWindup = TweenService:Create(tool, infoWindup, { Grip = windupGrip })
		local twSlash = TweenService:Create(tool, infoSlash, { Grip = slashGrip })
		local twReturn = TweenService:Create(tool, infoReturn, { Grip = returnGrip })

		twWindup:Play()
		twWindup.Completed:Once(function()
			if tool.Parent ~= char then
				isSwinging = false
				return
			end
			createSlashArc(char, currentSign)
			twSlash:Play()
			twSlash.Completed:Once(function()
				if tool.Parent ~= char then
					isSwinging = false
					return
				end
				twReturn:Play()
				twReturn.Completed:Once(function()
					isSwinging = false
				end)
			end)
		end)
	end)
end

local function onCharacter(char: Model)
	char.ChildAdded:Connect(function(child)
		if child:IsA("Tool") and child.Name == Config.Templates.Sword then
			bindTool(child)
		end
	end)
	for _, child in ipairs(char:GetChildren()) do
		if child:IsA("Tool") and child.Name == Config.Templates.Sword then
			bindTool(child)
		end
	end
end

player.CharacterAdded:Connect(onCharacter)
if player.Character then
	onCharacter(player.Character)
end
