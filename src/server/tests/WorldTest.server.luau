--!strict

local Workspace = game:GetService("Workspace")
local ServerStorage = game:GetService("ServerStorage")
local StarterGui = game:GetService("StarterGui")
local CollectionService = game:GetService("CollectionService")
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))

if not Workspace:GetAttribute("PipelineTestMode") then
	return
end

local function safeRunTest(name: string, testFunc: () -> ())
	local success, err = pcall(testFunc)
	if success then
		print("PIPELINE_PASS: " .. name)
	else
		print("PIPELINE_FAIL: " .. name .. ": " .. tostring(err))
	end
end

local function hasNonZeroUDim2(size: UDim2): boolean
	local hasX = size.X.Scale > 0 or size.X.Offset > 0
	local hasY = size.Y.Scale > 0 or size.Y.Offset > 0
	return hasX and hasY
end

local function partsOverlapXZ(a: BasePart, b: BasePart): boolean
	local dx = math.abs(a.Position.X - b.Position.X)
	local dz = math.abs(a.Position.Z - b.Position.Z)
	local minX = (a.Size.X + b.Size.X) * 0.5
	local minZ = (a.Size.Z + b.Size.Z) * 0.5
	return dx < minX and dz < minZ
end

safeRunTest("world-has-arena", function()
	local arena = Workspace:FindFirstChild(Config.Arena.Name)
	assert(arena ~= nil and arena:IsA("Model"), "Arena model missing from Workspace")

	local floor = arena:FindFirstChild(Config.Arena.FloorName)
	assert(floor ~= nil and floor:IsA("BasePart"), "Floor BasePart missing from Arena")

	local centerRing = arena:FindFirstChild("CenterRing")
	assert(
		centerRing ~= nil and centerRing:IsA("BasePart"),
		"CenterRing BasePart missing from Arena"
	)
	if centerRing:IsA("Part") and centerRing.Shape == Enum.PartType.Cylinder then
		assert(
			math.abs(centerRing.CFrame.RightVector.Y) > 0.95,
			"CenterRing cylinder must be oriented flat horizontally"
		)
	end
end)

safeRunTest("world-has-spawns", function()
	local arena = Workspace:FindFirstChild(Config.Arena.Name)
	assert(arena ~= nil, "Arena missing")

	local floor = arena:FindFirstChild(Config.Arena.FloorName)
	assert(floor ~= nil and floor:IsA("BasePart"), "Floor missing")
	local floorTopY = floor.Position.Y + floor.Size.Y * 0.5

	local playerSpawn = arena:FindFirstChild(Config.PLAYER_SPAWN_NAME)
	assert(
		playerSpawn ~= nil and playerSpawn:IsA("SpawnLocation"),
		"PlayerSpawn SpawnLocation missing"
	)
	local playerSpawnBottomY = playerSpawn.Position.Y - playerSpawn.Size.Y * 0.5
	assert(
		math.abs(playerSpawnBottomY - floorTopY) <= 0.5,
		"PlayerSpawn is floating or sunken relative to Floor"
	)

	local spawnsFolder = arena:FindFirstChild(Config.SPAWNS_FOLDER_NAME)
	assert(spawnsFolder ~= nil, "EnemySpawns folder missing")

	local enemySpawns: { BasePart } = {}
	for _, child in ipairs(spawnsFolder:GetChildren()) do
		if CollectionService:HasTag(child, Config.ENEMY_SPAWN_TAG) then
			assert(child:IsA("BasePart"), "Tagged EnemySpawn must be a BasePart")
			table.insert(enemySpawns, child)
		end
	end
	assert(
		#enemySpawns == Config.Arena.EnemySpawnCount,
		"Expected "
			.. tostring(Config.Arena.EnemySpawnCount)
			.. " EnemySpawn parts, found "
			.. tostring(#enemySpawns)
	)

	local allSpawns: { BasePart } = { playerSpawn }
	for _, sp in ipairs(enemySpawns) do
		local bottomY = sp.Position.Y - sp.Size.Y * 0.5
		assert(
			math.abs(bottomY - floorTopY) <= 0.5,
			sp.Name .. " is floating or sunken relative to Floor"
		)
		table.insert(allSpawns, sp)
	end

	for i = 1, #allSpawns do
		for j = i + 1, #allSpawns do
			assert(
				not partsOverlapXZ(allSpawns[i], allSpawns[j]),
				"Spawn parts overlap: " .. allSpawns[i].Name .. " and " .. allSpawns[j].Name
			)
		end
	end
end)

safeRunTest("world-has-sword", function()
	local weapons = ServerStorage:FindFirstChild(Config.WEAPONS_FOLDER_NAME)
	assert(weapons ~= nil, "Weapons folder missing from ServerStorage")
	local sword = weapons:FindFirstChild(Config.Templates.Sword)
	assert(sword ~= nil and sword:IsA("Tool"), "Sword tool missing")

	local handle = sword:FindFirstChild("Handle")
	local guard = sword:FindFirstChild("Guard")
	local blade = sword:FindFirstChild("Blade")

	assert(handle ~= nil and handle:IsA("BasePart"), "Handle BasePart missing")
	assert(guard ~= nil and guard:IsA("BasePart"), "Guard BasePart missing")
	assert(blade ~= nil and blade:IsA("BasePart"), "Blade BasePart missing")

	local allParts: { BasePart } = {}
	for _, desc in ipairs(sword:GetDescendants()) do
		if desc:IsA("BasePart") then
			assert(desc.CanCollide == false, desc.Name .. " CanCollide must be false")
			assert(desc.Anchored == false, desc.Name .. " Anchored must be false")
			table.insert(allParts, desc)
		end
	end

	-- Verify every part in the Tool is joined to Handle via WeldConstraint or Motor6D
	local adj: { [BasePart]: { BasePart } } = {}
	for _, desc in ipairs(sword:GetDescendants()) do
		if desc:IsA("WeldConstraint") or desc:IsA("Motor6D") then
			local p0 = desc.Part0
			local p1 = desc.Part1
			if p0 and p1 then
				if not adj[p0] then
					adj[p0] = {}
				end
				if not adj[p1] then
					adj[p1] = {}
				end
				table.insert(adj[p0], p1)
				table.insert(adj[p1], p0)
			end
		end
	end

	local visited: { [BasePart]: boolean } = { [handle] = true }
	local queue: { BasePart } = { handle }
	local headIdx = 1
	while headIdx <= #queue do
		local curr = queue[headIdx]
		headIdx += 1
		local neighbors = adj[curr]
		if neighbors then
			for _, nxt in ipairs(neighbors) do
				if not visited[nxt] then
					visited[nxt] = true
					table.insert(queue, nxt)
				end
			end
		end
	end

	for _, part in ipairs(allParts) do
		assert(visited[part] == true, part.Name .. " is not welded to Handle")
	end

	-- Verify Grip position and orientation within Config.SWORD_GRIP_TOLERANCE
	local posDelta = (sword.Grip.Position - Config.SWORD_GRIP.Position).Magnitude
	assert(
		posDelta <= Config.SWORD_GRIP_TOLERANCE,
		string.format(
			"Sword Grip position delta %.3f exceeds tolerance %.3f",
			posDelta,
			Config.SWORD_GRIP_TOLERANCE
		)
	)

	local rotRel = sword.Grip.Rotation:Inverse() * Config.SWORD_GRIP.Rotation
	local _, angleDelta = rotRel:ToAxisAngle()
	assert(
		angleDelta <= Config.SWORD_GRIP_TOLERANCE,
		string.format(
			"Sword Grip orientation delta %.3f exceeds tolerance %.3f",
			angleDelta,
			Config.SWORD_GRIP_TOLERANCE
		)
	)
end)

safeRunTest("world-has-hud", function()
	local hud = StarterGui:FindFirstChild(Config.HUD_NAME)
	assert(hud ~= nil and hud:IsA("ScreenGui"), "WaveHud ScreenGui missing from StarterGui")
	assert(hud.ResetOnSpawn == false, "WaveHud ResetOnSpawn must be false")

	local function checkLabel(labelName: string)
		local label = hud:FindFirstChild(labelName, true)
		assert(label ~= nil and label:IsA("TextLabel"), labelName .. " TextLabel missing")
		assert(label.Visible, labelName .. " must be Visible")
		assert(hasNonZeroUDim2(label.Size), labelName .. " has zero size")
	end

	checkLabel(Config.HUD_WAVE_LABEL)
	checkLabel(Config.HUD_ENEMIES_LABEL)
	checkLabel(Config.HUD_STATUS_LABEL)
end)

Workspace:SetAttribute("TestDone_WorldTest", true)
print("PIPELINE_DONE")
