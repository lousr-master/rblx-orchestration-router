--!strict
local Players = game:GetService("Players")
local ServerStorage = game:GetService("ServerStorage")
local CollectionService = game:GetService("CollectionService")
local Debris = game:GetService("Debris")
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))

local lastSwingTime: { [number]: number } = {}

local function createLeaderstats(player: Player)
	local leaderstats = Instance.new("Folder")
	leaderstats.Name = "leaderstats"
	leaderstats.Parent = player

	local kills = Instance.new("IntValue")
	kills.Name = Config.KILL_STAT_NAME
	kills.Value = 0
	kills.Parent = leaderstats
end

local function giveSword(player: Player, character: Model)
	-- Remove existing sword from Backpack or Character
	local existingInBackpack = player.Backpack:FindFirstChild(Config.SWORD_NAME)
	if existingInBackpack then
		existingInBackpack:Destroy()
	end
	local existingInChar = character:FindFirstChild(Config.SWORD_NAME)
	if existingInChar then
		existingInChar:Destroy()
	end

	local weaponsFolder = ServerStorage:FindFirstChild(Config.WEAPONS_FOLDER_NAME)
	if not weaponsFolder then
		return
	end

	local swordTemplate = weaponsFolder:FindFirstChild(Config.SWORD_NAME)
	if not swordTemplate then
		return
	end

	local sword = swordTemplate:Clone()
	sword.Parent = player.Backpack
end

local function spawnHitVFX(position: Vector3)
	local spark = Instance.new("Part")
	spark.Name = "HitSpark"
	spark.Anchored = true
	spark.CanCollide = false
	spark.Material = Enum.Material.Neon
	spark.Color = Color3.fromRGB(255, 255, 255)
	spark.Size = Vector3.new(0.5, 0.5, 0.5)
	spark.Position = position
	spark.Parent = workspace
	Debris:AddItem(spark, 0.18)
end

local function flashEnemy(enemy: Model)
	local originalColors: { [BasePart]: Color3 } = {}
	for _, part in ipairs(enemy:GetDescendants()) do
		if part:IsA("BasePart") then
			originalColors[part] = part.Color
			part.Color = Color3.fromRGB(255, 255, 255)
		end
	end

	task.delay(0.12, function()
		if not enemy.Parent then
			return
		end
		for part, color in pairs(originalColors) do
			if part.Parent then
				part.Color = color
			end
		end
	end)
end

local function handleSwordActivation(player: Player)
	local now = tick()
	local userId = player.UserId
	if lastSwingTime[userId] and (now - lastSwingTime[userId]) < Config.SWORD_COOLDOWN then
		return
	end
	lastSwingTime[userId] = now

	local character = player.Character
	if not character or not character.PrimaryPart then
		return
	end

	local charPos = character.PrimaryPart.Position
	local charLook = character.PrimaryPart.CFrame.LookVector

	-- Scan for enemies
	for _, enemy in ipairs(CollectionService:GetTagged(Config.ENEMY_TAG)) do
		local enemyRoot = enemy:FindFirstChild("HumanoidRootPart") :: BasePart
		local enemyHum = enemy:FindFirstChild("Humanoid") :: Humanoid

		if enemyRoot and enemyHum and enemyHum.Health > 0 then
			local toEnemy = (enemyRoot.Position - charPos)
			local dist = toEnemy.Magnitude

			if dist <= Config.SWORD_RANGE then
				local dot = charLook:Dot(toEnemy.Unit)
				if dot > 0 then
					-- Hit validated
					enemyHum:TakeDamage(Config.SWORD_DAMAGE)
					spawnHitVFX(enemyRoot.Position)
					flashEnemy(enemy)

					if enemyHum.Health <= 0 then
						local ls = player:FindFirstChild("leaderstats")
						if ls then
							local kills = ls:FindFirstChild(Config.KILL_STAT_NAME) :: IntValue
							if kills then
								kills.Value += 1
							end
						end
					end
				end
			end
		end
	end
end

Players.PlayerAdded:Connect(function(player)
	createLeaderstats(player)
	player.CharacterAdded:Connect(function(character)
		giveSword(player, character)
	end)
	if player.Character then
		giveSword(player, player.Character)
	end
end)

Players.PlayerRemoving:Connect(function(player)
	lastSwingTime[player.UserId] = nil
end)

-- Global listener for tool activation on server
workspace.DescendantAdded:Connect(function(descendant)
	if descendant:IsA("Tool") and descendant.Name == Config.SWORD_NAME then
		descendant.Activated:Connect(function()
			local character = descendant.Parent
			if character and character:IsA("Model") then
				local player = Players:GetPlayerFromCharacter(character)
				if player then
					handleSwordActivation(player)
				end
			end
		end)
	end
end)

-- Handle existing tools if script starts late
for _, tool in ipairs(workspace:GetDescendants()) do
	if tool:IsA("Tool") and tool.Name == Config.SWORD_NAME then
		tool.Activated:Connect(function()
			local character = tool.Parent
			if character and character:IsA("Model") then
				local player = Players:GetPlayerFromCharacter(character)
				if player then
					handleSwordActivation(player)
				end
			end
		end)
	end
end
