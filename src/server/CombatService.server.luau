--!strict
local Players = game:GetService("Players")
local ServerStorage = game:GetService("ServerStorage")
local CollectionService = game:GetService("CollectionService")
local Debris = game:GetService("Debris")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))

local lastSwingTime: { [number]: number } = {}

local function createLeaderstats(player: Player)
	local leaderstats = player:FindFirstChild("leaderstats")
	if not leaderstats then
		local folder = Instance.new("Folder")
		folder.Name = "leaderstats"
		folder.Parent = player
		leaderstats = folder
	end

	if leaderstats and not leaderstats:FindFirstChild(Config.KILL_STAT_NAME) then
		local kills = Instance.new("IntValue")
		kills.Name = Config.KILL_STAT_NAME
		kills.Value = 0
		kills.Parent = leaderstats
	end
end

local function createHitSparks(position: Vector3)
	local distance = Config.Sword.SparkSpeed * Config.Sword.SparkDuration
	for _ = 1, Config.Sword.SparkCount do
		local spark = Instance.new("Part")
		spark.Name = "HitSpark"
		spark.Size = Config.Sword.SparkSize
		spark.Color = Config.Sword.SparkColor
		spark.Material = Enum.Material.Neon
		spark.Anchored = true
		spark.CanCollide = false
		spark.CFrame = CFrame.new(position)
			* CFrame.Angles(
				math.rad(math.random(0, 360)),
				math.rad(math.random(0, 360)),
				math.rad(math.random(0, 360))
			)
		spark.Parent = Workspace

		local dir =
			Vector3.new(math.random() * 2 - 1, math.random() * 0.8 + 0.2, math.random() * 2 - 1)
		if dir.Magnitude < 0.001 then
			dir = Vector3.yAxis
		end
		local targetPos = position + dir.Unit * distance

		local info = TweenInfo.new(
			Config.Sword.SparkDuration,
			Enum.EasingStyle.Quad,
			Enum.EasingDirection.Out
		)
		local tween = TweenService:Create(spark, info, {
			Position = targetPos,
			Transparency = 1,
			Size = Vector3.zero,
		})

		tween:Play()
		Debris:AddItem(spark, Config.Sword.SparkDuration)
	end
end

local function flashEnemy(enemy: Model)
	if enemy:GetAttribute("IsFlashing") then
		return
	end
	enemy:SetAttribute("IsFlashing", true)

	local originalStates: { [BasePart]: Color3 } = {}
	for _, part in ipairs(enemy:GetDescendants()) do
		if part:IsA("BasePart") then
			originalStates[part] = part.Color
			part.Color = Config.Sword.HitFlashColor
		end
	end

	task.delay(Config.Sword.HitFlashDuration, function()
		for part, color in pairs(originalStates) do
			if part.Parent then
				part.Color = color
			end
		end
		if enemy.Parent then
			enemy:SetAttribute("IsFlashing", nil)
		end
	end)
end

local function handleHitValidation(player: Player)
	local character = player.Character
	if not character then
		return
	end
	local charRoot = character.PrimaryPart or character:FindFirstChild("HumanoidRootPart")
	if not charRoot or not charRoot:IsA("BasePart") then
		return
	end

	local rayOrigin = charRoot.Position
	local rayDir = charRoot.CFrame.LookVector

	for _, enemy in ipairs(CollectionService:GetTagged(Config.ENEMY_TAG)) do
		if not enemy:IsA("Model") then
			continue
		end
		local root = enemy:FindFirstChild("HumanoidRootPart")
		local hum = enemy:FindFirstChild("Humanoid")

		if root and root:IsA("BasePart") and hum and hum:IsA("Humanoid") and hum.Health > 0 then
			local toEnemy = root.Position - rayOrigin
			local dist = toEnemy.Magnitude

			if dist <= Config.SWORD_RANGE then
				local dot = if dist > 0.001 then rayDir:Dot(toEnemy.Unit) else 1
				if dot > 0 then
					hum:TakeDamage(Config.SWORD_DAMAGE)
					createHitSparks(root.Position)
					flashEnemy(enemy)

					if hum.Health <= 0 then
						local ls = player:FindFirstChild("leaderstats")
						if ls then
							local kills = ls:FindFirstChild(Config.KILL_STAT_NAME)
							if kills and kills:IsA("IntValue") then
								kills.Value += 1
							end
						end
					end
				end
			end
		end
	end
end

local function setupSword(player: Player, sword: Tool)
	sword.Activated:Connect(function()
		local now = os.clock()
		local last = lastSwingTime[player.UserId] or 0
		if now - last < Config.SWORD_COOLDOWN then
			return
		end
		lastSwingTime[player.UserId] = now
		handleHitValidation(player)
	end)
end

local function giveSword(player: Player, character: Model)
	local backpack = player:FindFirstChildOfClass("Backpack") or player:WaitForChild("Backpack", 5)
	if not backpack or not backpack:IsA("Backpack") then
		return
	end
	if player.Character ~= character then
		return
	end

	local weapons = ServerStorage:FindFirstChild(Config.WEAPONS_FOLDER_NAME)
	if not weapons then
		return
	end

	local template = weapons:FindFirstChild(Config.Templates.Sword)
	if not template or not template:IsA("Tool") then
		return
	end

	local oldBackpack = backpack:FindFirstChild(template.Name)
	if oldBackpack then
		oldBackpack:Destroy()
	end
	local oldChar = character:FindFirstChild(template.Name)
	if oldChar then
		oldChar:Destroy()
	end

	local sword = template:Clone()
	setupSword(player, sword)
	sword.Parent = backpack
end

local function onPlayerAdded(player: Player)
	createLeaderstats(player)
	player.CharacterAdded:Connect(function(character)
		giveSword(player, character)
	end)
	if player.Character then
		giveSword(player, player.Character)
	end
end

Players.PlayerAdded:Connect(onPlayerAdded)
for _, player in ipairs(Players:GetPlayers()) do
	onPlayerAdded(player)
end

Players.PlayerRemoving:Connect(function(player)
	lastSwingTime[player.UserId] = nil
end)
