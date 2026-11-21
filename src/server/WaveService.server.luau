--!strict

local Players = game:GetService("Players")
local Workspace = game:GetService("Workspace")
local CollectionService = game:GetService("CollectionService")
local ServerScriptService = game:GetService("ServerScriptService")
local ServerStorage = game:GetService("ServerStorage")
local TweenService = game:GetService("TweenService")

local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local WaveMath = require(Shared:WaitForChild("WaveMath"))

type LimbRef = {
	motor: Motor6D,
	baseC0: CFrame,
}

type EnemyAnimData = {
	leftArm: LimbRef?,
	rightArm: LimbRef?,
	leftLeg: LimbRef?,
	rightLeg: LimbRef?,
	lungeUntil: number,
}

Players.CharacterAutoLoads = false

Workspace:SetAttribute(Config.ATTR_WAVE, 0)
Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, 0)
Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_WAITING)

local enemyFolder = Instance.new("Folder")
enemyFolder.Name = Config.ENEMY_FOLDER_NAME
enemyFolder.Parent = Workspace

local lastAttackTimes: { [Model]: number } = {}
local enemyConnections: { [Model]: { RBXScriptConnection } } = {}
local enemyAnimData: { [Model]: EnemyAnimData } = {}
local deadHandled: { [Model]: boolean } = {}
local loadingPlayers: { [Player]: boolean } = {}

local function resolveMaterial(mat: string | Enum.Material, fallback: Enum.Material): Enum.Material
	if typeof(mat) == "EnumItem" then
		return mat :: Enum.Material
	end
	for _, item in ipairs(Enum.Material:GetEnumItems()) do
		if item.Name == mat then
			return item
		end
	end
	return fallback
end

local function isPlayerAlive(player: Player): boolean
	local char = player.Character
	if not char or not char.Parent then
		return false
	end
	local hum = char:FindFirstChildOfClass("Humanoid")
	if not hum then
		return false
	end
	return hum.Health > 0 and hum:GetState() ~= Enum.HumanoidStateType.Dead
end

local function loadCharacterSafe(player: Player)
	if not player.Parent or isPlayerAlive(player) or loadingPlayers[player] then
		return
	end
	loadingPlayers[player] = true
	player:LoadCharacter()
	loadingPlayers[player] = nil
end

local function loadDeadPlayers()
	for _, player in ipairs(Players:GetPlayers()) do
		if not isPlayerAlive(player) and not loadingPlayers[player] then
			task.spawn(loadCharacterSafe, player)
		end
	end
	-- Wait briefly for any triggered loads so the first wave/tests have active characters
	local waitStart = os.clock()
	while os.clock() - waitStart < 5 do
		local anyLoading = false
		for player, isLoading in pairs(loadingPlayers) do
			if isLoading and player.Parent then
				anyLoading = true
				break
			end
		end
		if not anyLoading then
			break
		end
		task.wait(0.05)
	end
end

local function healLivingPlayers()
	for _, player in ipairs(Players:GetPlayers()) do
		local char = player.Character
		if char and char.Parent then
			local hum = char:FindFirstChildOfClass("Humanoid")
			if hum and hum.Health > 0 then
				hum.Health = hum.MaxHealth
			end
		end
	end
end

local function disconnectEnemy(enemy: Model)
	local conns = enemyConnections[enemy]
	if conns then
		for _, conn in ipairs(conns) do
			conn:Disconnect()
		end
		enemyConnections[enemy] = nil
	end
	lastAttackTimes[enemy] = nil
	enemyAnimData[enemy] = nil
end

local function cleanupEnemies()
	for _, child in ipairs(enemyFolder:GetChildren()) do
		if child:IsA("Model") then
			disconnectEnemy(child)
		end
		child:Destroy()
	end
	table.clear(lastAttackTimes)
	table.clear(enemyConnections)
	table.clear(enemyAnimData)
	table.clear(deadHandled)
end

local function attachHealthBar(
	targetPart: BasePart,
	humanoid: Humanoid,
	conns: { RBXScriptConnection }
)
	local existingGui = targetPart:FindFirstChild("HealthBarGui")
	local fillFrame: Frame? = nil

	if existingGui and existingGui:IsA("BillboardGui") then
		local existingFill = existingGui:FindFirstChild("Fill", true)
		if existingFill and existingFill:IsA("Frame") then
			fillFrame = existingFill
			fillFrame.Size = UDim2.fromScale(1, 1)
		end
	end

	if not fillFrame then
		local bb = Instance.new("BillboardGui")
		bb.Name = "HealthBarGui"
		bb.Size = Config.Enemy.HealthBarSize
		bb.StudsOffset = Config.Enemy.HealthBarOffset
		bb.AlwaysOnTop = true
		bb.Parent = targetPart

		local bg = Instance.new("Frame")
		bg.Size = UDim2.fromScale(1, 1)
		bg.BackgroundColor3 = Config.Enemy.HealthBarBgColor
		bg.BorderSizePixel = 0
		bg.Parent = bb

		local bgCorner = Instance.new("UICorner")
		bgCorner.CornerRadius = UDim.new(0, 4)
		bgCorner.Parent = bg

		local bgStroke = Instance.new("UIStroke")
		bgStroke.Color = Color3.new(0, 0, 0)
		bgStroke.Thickness = 1
		bgStroke.Parent = bg

		local fill = Instance.new("Frame")
		fill.Name = "Fill"
		fill.Size = UDim2.fromScale(1, 1)
		fill.BackgroundColor3 = Config.Enemy.HealthBarFillColor
		fill.BorderSizePixel = 0
		fill.Parent = bg

		local fillCorner = Instance.new("UICorner")
		fillCorner.CornerRadius = UDim.new(0, 4)
		fillCorner.Parent = fill

		fillFrame = fill
	end

	if fillFrame then
		local activeFill = fillFrame
		local healthConn = humanoid.HealthChanged:Connect(function(health: number)
			local ratio = if humanoid.MaxHealth > 0
				then math.clamp(health / humanoid.MaxHealth, 0, 1)
				else 0
			activeFill.Size = UDim2.fromScale(ratio, 1)
		end)
		table.insert(conns, healthConn)
	end
end

local function bindEnemyLifecycle(enemy: Model, humanoid: Humanoid, conns: { RBXScriptConnection })
	local diedConn = humanoid.Died:Connect(function()
		if deadHandled[enemy] then
			return
		end
		deadHandled[enemy] = true

		local currentVal = Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT)
		local current = if type(currentVal) == "number" then currentVal else 0
		Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, math.max(0, current - 1))

		disconnectEnemy(enemy)

		local fadeInfo = TweenInfo.new(
			Config.Animation.EnemyDeathFadeDuration,
			Enum.EasingStyle.Quad,
			Enum.EasingDirection.Out
		)
		for _, desc in ipairs(enemy:GetDescendants()) do
			if desc:IsA("BasePart") then
				desc.CanCollide = false
				TweenService:Create(desc, fadeInfo, { Transparency = 1 }):Play()
			elseif desc:IsA("BillboardGui") then
				desc.Enabled = false
			end
		end

		task.delay(Config.Animation.EnemyCorpseLifetime, function()
			deadHandled[enemy] = nil
			if enemy.Parent then
				enemy:Destroy()
			end
		end)
	end)
	table.insert(conns, diedConn)
end

local function computeSpawnPosition(
	spawnPos: Vector3,
	offsetIndex: number,
	heightOffset: number
): CFrame
	local spacing = Config.Enemy.SpawnOffsetSpacing or Config.ENEMY_SPAWN_OFFSET
	local toCenter = Vector3.new(-spawnPos.X, 0, -spawnPos.Z)
	local dir = if toCenter.Magnitude > 0.01 then toCenter.Unit else Vector3.new(1, 0, 0)
	local pos = spawnPos + dir * (offsetIndex * spacing) + Vector3.new(0, heightOffset, 0)
	local lookTarget = Vector3.new(0, pos.Y, 0)
	if (lookTarget - pos).Magnitude > 0.05 then
		return CFrame.lookAt(pos, lookTarget)
	end
	return CFrame.new(pos)
end

local function buildPlaceholderEnemy(wave: number, spawnPos: Vector3, offsetIndex: number): Model
	local enemy = Instance.new("Model")
	enemy.Name = Config.ENEMY_TAG
	CollectionService:AddTag(enemy, Config.ENEMY_TAG)

	local torsoSize = Config.Enemy.TorsoSize
	local headSize = Config.Enemy.HeadSize
	local armSize = Config.Enemy.ArmSize
	local legSize = Config.Enemy.LegSize
	local eyeSize = Config.Enemy.EyeSize

	local bodyMaterial = resolveMaterial(Config.Enemy.Material, Enum.Material.Neon)
	local eyeMaterial = resolveMaterial(Config.Enemy.EyeMaterial, Enum.Material.Neon)

	local rootCFrame =
		computeSpawnPosition(spawnPos, offsetIndex, legSize.Y + torsoSize.Y * 0.5 + 0.5)

	local hrp = Instance.new("Part")
	hrp.Name = "HumanoidRootPart"
	hrp.Size = torsoSize
	hrp.Transparency = 1
	hrp.CanCollide = true
	hrp.Anchored = false
	hrp.CFrame = rootCFrame
	hrp.Parent = enemy
	enemy.PrimaryPart = hrp

	local torso = Instance.new("Part")
	torso.Name = "Torso"
	torso.Size = torsoSize
	torso.Color = Config.Enemy.Color
	torso.Material = bodyMaterial
	torso.CanCollide = false
	torso.Massless = true
	torso.Anchored = false
	torso.CFrame = rootCFrame
	torso.Parent = enemy

	local rootMotor = Instance.new("Motor6D")
	rootMotor.Name = "RootJoint"
	rootMotor.Part0 = hrp
	rootMotor.Part1 = torso
	rootMotor.C0 = CFrame.identity
	rootMotor.C1 = CFrame.identity
	rootMotor.Parent = torso

	local head = Instance.new("Part")
	head.Name = "Head"
	head.Size = headSize
	head.Color = Config.Enemy.HeadColor
	head.Material = bodyMaterial
	head.CanCollide = false
	head.Massless = true
	head.Anchored = false
	local neckC0 = CFrame.new(0, torsoSize.Y * 0.5, 0)
	local neckC1 = CFrame.new(0, -(headSize.Y * 0.5 + 0.05), 0)
	head.CFrame = torso.CFrame * neckC0 * neckC1:Inverse()
	head.Parent = enemy

	local neck = Instance.new("Motor6D")
	neck.Name = "Neck"
	neck.Part0 = torso
	neck.Part1 = head
	neck.C0 = neckC0
	neck.C1 = neckC1
	neck.Parent = head

	local eyeZ = -(headSize.Z * 0.5 + eyeSize.Z * 0.25)
	local eyeX = headSize.X * 0.24
	local eyeY = headSize.Y * 0.1

	local function addEye(name: string, xOffset: number)
		local eye = Instance.new("Part")
		eye.Name = name
		eye.Size = eyeSize
		eye.Color = Config.Enemy.EyeColor
		eye.Material = eyeMaterial
		eye.CanCollide = false
		eye.Massless = true
		eye.Anchored = false
		eye.CFrame = head.CFrame * CFrame.new(xOffset, eyeY, eyeZ)
		eye.Parent = enemy

		local weld = Instance.new("WeldConstraint")
		weld.Part0 = head
		weld.Part1 = eye
		weld.Parent = eye
	end

	addEye("LeftEye", -eyeX)
	addEye("RightEye", eyeX)

	local function addLimb(name: string, size: Vector3, c0: CFrame, c1: CFrame): LimbRef
		local limb = Instance.new("Part")
		limb.Name = name
		limb.Size = size
		limb.Color = Config.Enemy.LimbColor
		limb.Material = bodyMaterial
		limb.CanCollide = false
		limb.Massless = true
		limb.Anchored = false
		limb.CFrame = torso.CFrame * c0 * c1:Inverse()
		limb.Parent = enemy

		local motor = Instance.new("Motor6D")
		motor.Name = name .. "Motor"
		motor.Part0 = torso
		motor.Part1 = limb
		motor.C0 = c0
		motor.C1 = c1
		motor.Parent = limb

		return {
			motor = motor,
			baseC0 = c0,
		}
	end

	local armOffsetX = torsoSize.X * 0.5 + armSize.X * 0.5 + 0.05
	local armPivotY = torsoSize.Y * 0.5 - 0.25
	local armC1 = CFrame.new(0, armSize.Y * 0.5 - 0.25, 0)

	local leftArm = addLimb("LeftArm", armSize, CFrame.new(-armOffsetX, armPivotY, 0), armC1)
	local rightArm = addLimb("RightArm", armSize, CFrame.new(armOffsetX, armPivotY, 0), armC1)

	local legOffsetX = torsoSize.X * 0.28
	local legPivotY = -torsoSize.Y * 0.5
	local legC1 = CFrame.new(0, legSize.Y * 0.5, 0)

	local leftLeg = addLimb("LeftLeg", legSize, CFrame.new(-legOffsetX, legPivotY, 0), legC1)
	local rightLeg = addLimb("RightLeg", legSize, CFrame.new(legOffsetX, legPivotY, 0), legC1)

	local humanoid = Instance.new("Humanoid")
	humanoid.MaxHealth = WaveMath.enemyHealth(wave)
	humanoid.Health = humanoid.MaxHealth
	humanoid.WalkSpeed = WaveMath.enemySpeed(wave)
	humanoid.HipHeight = legSize.Y
	humanoid.RequiresNeck = false
	humanoid.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
	humanoid.Parent = enemy

	local animator = Instance.new("Animator")
	animator.Parent = humanoid

	local conns: { RBXScriptConnection } = {}
	attachHealthBar(head, humanoid, conns)
	bindEnemyLifecycle(enemy, humanoid, conns)

	enemyConnections[enemy] = conns
	enemyAnimData[enemy] = {
		leftArm = leftArm,
		rightArm = rightArm,
		leftLeg = leftLeg,
		rightLeg = rightLeg,
		lungeUntil = 0,
	}

	enemy.Parent = enemyFolder
	return enemy
end

local function createEnemy(wave: number, spawnPos: Vector3, offsetIndex: number): Model
	local templatesFolder = ServerStorage:FindFirstChild(Config.ENEMY_TEMPLATE_FOLDER)
	local template = if templatesFolder
		then templatesFolder:FindFirstChild(Config.Templates.Enemy)
		else nil

	if template and template:IsA("Model") then
		local clone = template:Clone()
		clone.Name = Config.ENEMY_TAG
		CollectionService:AddTag(clone, Config.ENEMY_TAG)

		local spawnCFrame = computeSpawnPosition(spawnPos, offsetIndex, 3.5)
		clone:PivotTo(spawnCFrame)

		local hum = clone:FindFirstChildOfClass("Humanoid")
		if hum then
			hum.MaxHealth = WaveMath.enemyHealth(wave)
			hum.Health = hum.MaxHealth
			hum.WalkSpeed = WaveMath.enemySpeed(wave)
		end

		local conns: { RBXScriptConnection } = {}
		local barTarget = clone:FindFirstChild("Head") or clone.PrimaryPart
		if hum and barTarget and barTarget:IsA("BasePart") then
			attachHealthBar(barTarget, hum, conns)
		end
		if hum then
			bindEnemyLifecycle(clone, hum, conns)
		end
		enemyConnections[clone] = conns

		clone.Parent = enemyFolder
		return clone
	end

	return buildPlaceholderEnemy(wave, spawnPos, offsetIndex)
end

local function updateEnemyWalkAndLunge(enemy: Model, isMoving: boolean, now: number)
	local anim = enemyAnimData[enemy]
	if not anim then
		return
	end

	local walkInfo = TweenInfo.new(0.2, Enum.EasingStyle.Linear)
	local strideAngle = if isMoving
		then math.rad(Config.Animation.EnemyWalkStrideAngle) * math.sin(
			now * Config.Animation.EnemyWalkStrideSpeed
		)
		else 0

	if anim.leftLeg then
		TweenService:Create(anim.leftLeg.motor, walkInfo, {
			C0 = anim.leftLeg.baseC0 * CFrame.Angles(strideAngle, 0, 0),
		}):Play()
	end
	if anim.rightLeg then
		TweenService:Create(anim.rightLeg.motor, walkInfo, {
			C0 = anim.rightLeg.baseC0 * CFrame.Angles(-strideAngle, 0, 0),
		}):Play()
	end

	if now >= anim.lungeUntil then
		if anim.leftArm then
			TweenService:Create(anim.leftArm.motor, walkInfo, {
				C0 = anim.leftArm.baseC0 * CFrame.Angles(-strideAngle * 0.7, 0, 0),
			}):Play()
		end
		if anim.rightArm then
			TweenService:Create(anim.rightArm.motor, walkInfo, {
				C0 = anim.rightArm.baseC0 * CFrame.Angles(strideAngle * 0.7, 0, 0),
			}):Play()
		end
	end
end

local function triggerEnemyLunge(enemy: Model, now: number)
	local anim = enemyAnimData[enemy]
	if not anim then
		return
	end

	local duration = Config.Animation.EnemyAttackLungeDuration
	anim.lungeUntil = now + duration
	local lungeAngle = math.rad(Config.Animation.EnemyAttackLungeAngle)
	local lungeInfo = TweenInfo.new(duration * 0.5, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)

	if anim.leftArm then
		TweenService:Create(anim.leftArm.motor, lungeInfo, {
			C0 = anim.leftArm.baseC0 * CFrame.Angles(lungeAngle, 0, 0),
		}):Play()
	end
	if anim.rightArm then
		TweenService:Create(anim.rightArm.motor, lungeInfo, {
			C0 = anim.rightArm.baseC0 * CFrame.Angles(lungeAngle, 0, 0),
		}):Play()
	end
end

local function onPlayerAdded(player: Player)
	local state = Workspace:GetAttribute(Config.ATTR_STATE)
	if state ~= Config.STATE_IN_WAVE then
		task.spawn(loadCharacterSafe, player)
	end
end

Players.PlayerAdded:Connect(onPlayerAdded)
for _, player in ipairs(Players:GetPlayers()) do
	onPlayerAdded(player)
end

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
				task.wait(0.2)
			end
		end
	end

	task.wait(Config.FIRST_WAVE_DELAY)

	while true do
		for waveNum = 1, Config.TOTAL_WAVES do
			loadDeadPlayers()

			local taggedSpawns = CollectionService:GetTagged(Config.ENEMY_SPAWN_TAG)
			local spawns: { BasePart } = {}
			for _, inst in ipairs(taggedSpawns) do
				if inst:IsA("BasePart") then
					table.insert(spawns, inst)
				end
			end
			table.sort(spawns, function(a, b)
				return a.Name < b.Name
			end)

			local count = WaveMath.enemyCount(waveNum)
			if #spawns > 0 then
				for i = 1, count do
					local spawnIdx = ((i - 1) % #spawns) + 1
					local offsetIndex = math.floor((i - 1) / #spawns)
					createEnemy(waveNum, spawns[spawnIdx].Position, offsetIndex)
				end
			end

			Workspace:SetAttribute(Config.ATTR_ENEMIES_LEFT, count)
			Workspace:SetAttribute(Config.ATTR_WAVE, waveNum)
			Workspace:SetAttribute(Config.ATTR_STATE, Config.STATE_IN_WAVE)

			while true do
				local enemiesLeftAttr = Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT)
				local enemiesLeft = if type(enemiesLeftAttr) == "number" then enemiesLeftAttr else 0
				if enemiesLeft <= 0 then
					break
				end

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

				local now = os.clock()
				for _, enemy in ipairs(enemyFolder:GetChildren()) do
					if not enemy:IsA("Model") or deadHandled[enemy] then
						continue
					end
					local hum = enemy:FindFirstChildOfClass("Humanoid")
					local root = enemy.PrimaryPart
					if not hum or hum.Health <= 0 or not root then
						continue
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
						updateEnemyWalkAndLunge(enemy, true, now)

						if minDist <= Config.ENEMY_REACH then
							local last = lastAttackTimes[enemy] or 0
							if now - last >= Config.ENEMY_ATTACK_COOLDOWN then
								lastAttackTimes[enemy] = now
								triggerEnemyLunge(enemy, now)
								local targetHum =
									nearest.Character:FindFirstChildOfClass("Humanoid")
								if targetHum and targetHum.Health > 0 then
									targetHum:TakeDamage(Config.ENEMY_DAMAGE)
								end
							end
						end
					else
						updateEnemyWalkAndLunge(enemy, false, now)
					end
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

		if #Players:GetPlayers() == 0 then
			Players.PlayerAdded:Wait()
		end
		loadDeadPlayers()
		healLivingPlayers()
		task.wait(Config.FIRST_WAVE_DELAY)
	end
end)
