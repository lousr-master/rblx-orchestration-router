--!strict

local Workspace = game:GetService("Workspace")
local Players = game:GetService("Players")
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local WaveMath = require(Shared:WaitForChild("WaveMath"))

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

local function verifyEnemyGeometry(enemy: Model)
	local primary = enemy.PrimaryPart
	assert(primary ~= nil, enemy.Name .. " missing PrimaryPart")

	local allParts: { BasePart } = {}
	for _, desc in ipairs(enemy:GetDescendants()) do
		if desc:IsA("BasePart") then
			assert(
				desc.Anchored == false,
				enemy.Name .. "." .. desc.Name .. " must not be Anchored"
			)
			table.insert(allParts, desc)
		end
	end
	assert(#allParts > 0, enemy.Name .. " has no BaseParts")

	-- Build connectivity graph from WeldConstraints and Motor6Ds
	local adj: { [BasePart]: { BasePart } } = {}
	for _, desc in ipairs(enemy:GetDescendants()) do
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

	local visited: { [BasePart]: boolean } = { [primary] = true }
	local queue: { BasePart } = { primary }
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
		assert(
			visited[part] == true,
			enemy.Name .. "." .. part.Name .. " is not joined to PrimaryPart"
		)
	end

	local _, bboxSize = enemy:GetBoundingBox()
	local maxSize = Config.ENEMY_MAX_SIZE
	assert(
		bboxSize.X <= maxSize.X and bboxSize.Y <= maxSize.Y and bboxSize.Z <= maxSize.Z,
		string.format(
			"%s bounding box (%.2f, %.2f, %.2f) exceeds Config.ENEMY_MAX_SIZE (%.2f, %.2f, %.2f)",
			enemy.Name,
			bboxSize.X,
			bboxSize.Y,
			bboxSize.Z,
			maxSize.X,
			maxSize.Y,
			maxSize.Z
		)
	)
end

local function findLivingEnemy(enemiesFolder: Instance): (Model?, Humanoid?)
	for _, child in ipairs(enemiesFolder:GetChildren()) do
		if child:IsA("Model") then
			local hum = child:FindFirstChildOfClass("Humanoid")
			if hum and hum.Health > 0 and child.PrimaryPart then
				return child, hum
			end
		end
	end
	return nil, nil
end

local playerWaitStart = os.clock()
while #Players:GetPlayers() == 0 and os.clock() - playerWaitStart < 30 do
	task.wait(0.2)
end

safeRunTest("wave-starts", function()
	local start = os.clock()
	while Workspace:GetAttribute(Config.ATTR_STATE) ~= Config.STATE_IN_WAVE do
		task.wait(0.2)
		if os.clock() - start > 30 then
			error("Wave did not start within 30s")
		end
	end
	assert(Workspace:GetAttribute(Config.ATTR_WAVE) == 1, "Wave should be 1")
end)

safeRunTest("enemy-count-matches", function()
	local waveAttr = Workspace:GetAttribute(Config.ATTR_WAVE)
	assert(type(waveAttr) == "number", "Wave attribute is not a number")
	local expected = WaveMath.enemyCount(waveAttr)
	local actual = Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT)
	assert(
		actual == expected,
		"EnemiesLeft " .. tostring(actual) .. " does not match expected " .. tostring(expected)
	)

	local enemiesFolder = Workspace:FindFirstChild(Config.ENEMY_FOLDER_NAME)
	assert(enemiesFolder ~= nil, "Enemies folder missing")

	local modelCount = 0
	for _, child in ipairs(enemiesFolder:GetChildren()) do
		if child:IsA("Model") then
			modelCount += 1
			verifyEnemyGeometry(child)
		end
	end
	assert(
		modelCount == expected,
		"Spawned enemy model count "
			.. tostring(modelCount)
			.. " does not match expected "
			.. tostring(expected)
	)
end)

safeRunTest("kill-updates-count", function()
	local initialAttr = Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT)
	assert(type(initialAttr) == "number", "EnemiesLeft attribute is not a number")
	local initial: number = initialAttr

	local enemiesFolder = Workspace:FindFirstChild(Config.ENEMY_FOLDER_NAME)
	assert(enemiesFolder ~= nil, "Enemies folder missing")

	local enemy, hum = findLivingEnemy(enemiesFolder)
	assert(enemy ~= nil and hum ~= nil, "No living enemy found to kill")

	hum.Health = 0
	local start = os.clock()
	while true do
		local curr = Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT)
		if type(curr) == "number" and curr < initial then
			break
		end
		task.wait(0.1)
		if os.clock() - start > 5 then
			error("EnemiesLeft did not decrement")
		end
	end

	assert(
		Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT) == initial - 1,
		"Count incorrect after kill"
	)
end)

safeRunTest("enemy-chases-player", function()
	local enemiesFolder = Workspace:FindFirstChild(Config.ENEMY_FOLDER_NAME)
	assert(enemiesFolder ~= nil, "Enemies folder missing")

	local enemy = findLivingEnemy(enemiesFolder)
	assert(enemy ~= nil and enemy.PrimaryPart ~= nil, "No living enemy found for chase test")
	local root = enemy.PrimaryPart

	local pos1 = root.Position
	task.wait(1)
	local pos2 = root.Position
	local dist = (pos2 - pos1).Magnitude
	assert(dist > 0.1, "Enemy did not move (dist: " .. tostring(dist) .. ")")
end)

Workspace:SetAttribute("TestDone_CoreTest", true)
print("PIPELINE_DONE")
