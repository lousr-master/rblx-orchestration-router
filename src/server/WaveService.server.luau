--!strict
local Players = game:GetService("Players")
local Workspace = game:GetService("Workspace")
local CollectionService = game:GetService("CollectionService")
local ServerScriptService = game:GetService("ServerScriptService")

local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local WaveMath = require(Shared:WaitForChild("WaveMath"))

Players.CharacterAutoLoads = false

-- Init State
Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_WAITING)
Workspace:SetAttribute(Config.ATTR_WAVE, 0)
Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, 0)

local enemyFolder = Instance.new("Folder")
enemyFolder.Name = Config.ENEMY_FOLDER_NAME
enemyFolder.Parent = Workspace

local lastAttackTimes: { [Model]: number } = {}

local function isPlayerAlive(player: Player): boolean
	local char = player.Character
	if not char then
		return false
	end
	local hum = char:FindFirstChild("Humanoid") :: Humanoid?
	return hum ~= nil and hum.Health > 0
end

local function loadDeadPlayers()
	for _, player in ipairs(Players:GetPlayers()) do
		if not isPlayerAlive(player) then
			player:LoadCharacter()
		end
	end
end

local function cleanupEnemies()
	for _, enemy in ipairs(enemyFolder:GetChildren()) do
		enemy:Destroy()
	end
	table.clear(lastAttackTimes)
end

local function createEnemy(wave: number, spawnPos: Vector3, offsetIndex: number): Model
	local enemy = Instance.new("Model")
	enemy.Name = Config.ENEMY_TAG
	CollectionService:AddTag(enemy, Config.ENEMY_TAG)

	local hrp = Instance.new("Part")
	hrp.Name = "HumanoidRootPart"
	hrp.Size = Vector3.new(2.2, 2.4, 1.4)
	hrp.Color = Color3.fromRGB(155, 40, 40)
	hrp.Material = Enum.Material.SmoothPlastic
	hrp.CanCollide = true
	hrp.CFrame = CFrame.new(spawnPos + Vector3.new(offsetIndex * 3, 1.8, 0))
	hrp.Parent = enemy
	enemy.PrimaryPart = hrp

	local head = Instance.new("Part")
	head.Name = "Head"
	head.Size = Vector3.new(1.5, 1.3, 1.3)
	head.Color = Color3.fromRGB(205, 65, 65)
	head.Material = Enum.Material.SmoothPlastic
	head.CFrame = hrp.CFrame * CFrame.new(0, 1.85, 0)
	head.Parent = enemy

	local headWeld = Instance.new("WeldConstraint")
	headWeld.Part0 = hrp
	headWeld.Part1 = head
	headWeld.Parent = head

	local function addEye(offsetX: number)
		local eye = Instance.new("Part")
		eye.Size = Vector3.new(0.3, 0.3, 0.3)
		eye.Color = Color3.fromRGB(255, 220, 90)
		eye.Material = Enum.Material.Neon
		eye.CanCollide = false
		eye.CFrame = head.CFrame * CFrame.new(offsetX, 0.2, -0.6)
		eye.Parent = enemy
		local w = Instance.new("WeldConstraint")
		w.Part0 = head
		w.Part1 = eye
		w.Parent = eye
	end
	addEye(-0.35)
	addEye(0.35)

	local function addArm(offsetX: number)
		local arm = Instance.new("Part")
		arm.Size = Vector3.new(0.8, 2.2, 0.8)
		arm.Color = Color3.fromRGB(155, 40, 40)
		arm.Material = Enum.Material.SmoothPlastic
		arm.CanCollide = false
		arm.CFrame = hrp.CFrame * CFrame.new(offsetX, 0, 0)
		arm.Parent = enemy
		local w = Instance.new("WeldConstraint")
		w.Part0 = hrp
		w.Part1 = arm
		w.Parent = arm
	end
	addArm(-1.5)
	addArm(1.5)

	local humanoid = Instance.new("Humanoid")
	humanoid.MaxHealth = WaveMath.enemyHealth(wave)
	humanoid.Health = humanoid.MaxHealth
	humanoid.WalkSpeed = WaveMath.enemySpeed(wave)
	humanoid.HipHeight = 0.6
	humanoid.RequiresNeck = false
	humanoid.Parent = enemy

	local bb = Instance.new("BillboardGui")
	bb.Name = "HealthBarGui"
	bb.Size = UDim2.fromOffset(76, 10)
	bb.StudsOffset = Vector3.new(0, 1.5, 0)
	bb.AlwaysOnTop = true
	bb.Parent = head

	local bg = Instance.new("Frame")
	bg.Size = UDim2.fromScale(1, 1)
	bg.BackgroundColor3 = Color3.new(0, 0, 0)
	bg.BorderSizePixel = 0
	bg.Parent = bb

	local fill = Instance.new("Frame")
	fill.Name = "Fill"
	fill.Size = UDim2.fromScale(1, 1)
	fill.BackgroundColor3 = Color3.fromRGB(220, 40, 40)
	fill.BorderSizePixel = 0
	fill.Parent = bg

	humanoid.HealthChanged:Connect(function(h)
		fill.Size = UDim2.fromScale(math.clamp(h / humanoid.MaxHealth, 0, 1), 1)
	end)

	humanoid.Died:Connect(function()
		local currentVal = Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT)
		local current = if type(currentVal) == "number" then currentVal else 0
		Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, math.max(0, current - 1))
		lastAttackTimes[enemy] = nil
		for _, p in ipairs(enemy:GetDescendants()) do
			if p:IsA("BasePart") then
				p.CanCollide = false
			end
		end
		task.delay(1, function()
			if enemy.Parent then
				enemy:Destroy()
			end
		end)
	end)

	enemy.Parent = enemyFolder
	return enemy
end

Players.PlayerAdded:Connect(function(player)
	local state = Workspace:GetAttribute(Config.ATTR_STATE)
	if state ~= Config.STATE_IN_WAVE then
		player:LoadCharacter()
	end
end)

task.spawn(function()
	if #Players:GetPlayers() == 0 then
		Players.PlayerAdded:Wait()
	end
	loadDeadPlayers()

	if Workspace:GetAttribute("PipelineTestMode") then
		local tests = ServerScriptService:FindFirstChild("tests", true)
		if tests and tests:FindFirstChild("CombatTest") then
			local start = os.clock()
			while not Workspace:GetAttribute("TestDone_CombatTest") and os.clock() - start < 15 do
				task.wait(0.5)
			end
		end
	end

	task.wait(Config.FIRST_WAVE_DELAY)

	while true do
		for waveNum = 1, Config.TOTAL_WAVES do
			loadDeadPlayers()

			local spawns = CollectionService:GetTagged(Config.ENEMY_SPAWN_TAG)
			table.sort(spawns, function(a, b)
				return a.Name < b.Name
			end)

			local count = WaveMath.enemyCount(waveNum)
			if #spawns > 0 then
				for i = 1, count do
					local spawnIdx = ((i - 1) % #spawns) + 1
					local offsetIndex = math.floor((i - 1) / #spawns)
					local sp = spawns[spawnIdx]
					createEnemy(waveNum, (sp :: BasePart).Position, offsetIndex)
				end
			end

			Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, count)
			Workspace:SetAttribute(Config.ATTR_WAVE, waveNum)
			Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_IN_WAVE)

			-- Wave monitoring
			while (Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT) :: number) > 0 do
				local anyAlive = false
				local players = Players:GetPlayers()
				for _, p in ipairs(players) do
					if isPlayerAlive(p) then
						anyAlive = true
						break
					end
				end

				if not anyAlive then
					Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_LOST)
					break
				end

				for _, enemy in ipairs(enemyFolder:GetChildren()) do
					if not enemy:IsA("Model") then
						continue
					end
					pcall(function()
						local hum = enemy:FindFirstChild("Humanoid") :: Humanoid?
						local root = enemy.PrimaryPart
						if not hum or hum.Health <= 0 or not root then
							return
						end

						local nearest: Player? = nil
						local minDist = math.huge
						for _, p in ipairs(players) do
							if isPlayerAlive(p) and p.Character and p.Character.PrimaryPart then
								local dist = (p.Character.PrimaryPart.Position - root.Position).Magnitude
								if dist < minDist then
									minDist = dist
									nearest = p
								end
							end
						end

						if nearest and nearest.Character and nearest.Character.PrimaryPart then
							hum:MoveTo(nearest.Character.PrimaryPart.Position)
							if minDist <= Config.ENEMY_REACH then
								local now = os.clock()
								local last = lastAttackTimes[enemy] or 0
								if now - last >= Config.ENEMY_ATTACK_COOLDOWN then
									lastAttackTimes[enemy] = now
									local targetHum =
										nearest.Character:FindFirstChild("Humanoid") :: Humanoid?
									if targetHum then
										targetHum:TakeDamage(Config.ENEMY_DAMAGE)
									end
								end
							end
						end
					end)
				end
				task.wait(0.2)
			end

			local finalState = Workspace:GetAttribute(Config.ATTR_STATE)
			if finalState == Config.STATE_LOST then
				cleanupEnemies()
				Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, 0)
				break
			elseif waveNum == Config.TOTAL_WAVES then
				Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_WON)
			else
				Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_INTERMISSION)
				task.wait(Config.INTERMISSION_SECONDS)
			end
		end

		task.wait(Config.RESTART_SECONDS)
		cleanupEnemies()
		Workspace:SetAttribute(Config.ATTR_WAVE, 0)
		Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, 0)
		Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_WAITING)
		loadDeadPlayers()
		task.wait(Config.FIRST_WAVE_DELAY)
	end
end)
