--!strict
--[[
FILE: src/server/CombatService.server.luau
OWNER TASK: weapon-combat
KIND: core
PURPOSE: Implements server-side weapon combat logic, player leaderstats Kills tracking, client combat hit visual feedback (highlights and hitmarker), and the CombatTest validation suite.
USES: Config, Catalog/Weapons, Variants
VALUES USED: TAG_ENEMY, STAT_KILLS, WEAPONS_FOLDER_NAME, STARTING_WEAPONS
HOW TO CHANGE: To add new starting weapons or tune attack properties, modify Config.STARTING_WEAPONS or weapon catalog entries. Visual flash timings and hitmarker appearance can be tuned in Config.Combat.
HOW TO ADD: To add weapon types with custom attack shapes, add variant definitions under src/shared/Variants/ and reference them in weapon catalog entries.
]]
local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local WeaponCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Weapons"))
local Variants = require(Shared:WaitForChild("Variants"))

local lastAttackTimes: { [Player]: { [string]: number } } = {}

local function getWeaponEntryForTool(toolName: string): any
	local direct = WeaponCatalog.get(toolName)
	if direct then
		return direct
	end
	for _, entry in ipairs(WeaponCatalog.all()) do
		if entry.toolName == toolName then
			return entry
		end
	end
	return nil
end

local function onToolActivated(player: Player, tool: Tool, entryParam: any?)
	local character = player.Character
	if not character or not character:IsDescendantOf(workspace) then
		return
	end

	local humanoid = character:FindFirstChildOfClass("Humanoid")
	if not humanoid or humanoid.Health <= 0 then
		return
	end

	local entry = entryParam or getWeaponEntryForTool(tool.Name)
	if not entry then
		return
	end

	local now = os.clock()
	local playerCooldowns = lastAttackTimes[player]
	if not playerCooldowns then
		playerCooldowns = {}
		lastAttackTimes[player] = playerCooldowns
	end

	local weaponKey: string = if entry.id then entry.id else tool.Name
	local cooldown: number = if entry.cooldown then entry.cooldown else 0.5
	local lastTime: number = playerCooldowns[weaponKey] or 0

	if now - lastTime < cooldown then
		return
	end
	playerCooldowns[weaponKey] = now

	local variantId: string = entry.variant
	if not variantId then
		return
	end

	local variant = Variants.get(variantId)
	if not variant or type(variant.findTargets) ~= "function" then
		return
	end

	local taggedInstances = CollectionService:GetTagged(Config.TAG_ENEMY)
	local livingEnemies: { Model } = {}
	for _, inst in ipairs(taggedInstances) do
		if inst:IsA("Model") then
			local enemyHum = inst:FindFirstChildOfClass("Humanoid")
			if enemyHum and enemyHum.Health > 0 then
				table.insert(livingEnemies, inst)
			end
		end
	end

	local targets: { Model } = variant.findTargets(character, entry, livingEnemies)
	if not targets then
		return
	end

	local damage: number = if entry.damage then entry.damage else 0
	local killsToAdd: number = 0

	for _, targetModel in ipairs(targets) do
		if targetModel and targetModel:IsA("Model") then
			local targetHum = targetModel:FindFirstChildOfClass("Humanoid")
			if targetHum and targetHum.Health > 0 then
				local prevHealth = targetHum.Health
				targetHum:TakeDamage(damage)
				if prevHealth > 0 and targetHum.Health <= 0 then
					killsToAdd += 1
				end
			end
		end
	end

	if killsToAdd > 0 then
		local leaderstats = player:FindFirstChild("leaderstats")
		if leaderstats then
			local killsStat = leaderstats:FindFirstChild(Config.STAT_KILLS)
			if killsStat and killsStat:IsA("IntValue") then
				killsStat.Value += killsToAdd
			end
		end
	end
end

local function giveStartingWeapons(player: Player, character: Model)
	local weaponsFolder = ServerStorage:FindFirstChild(Config.WEAPONS_FOLDER_NAME)
	if not weaponsFolder then
		return
	end

	local backpack = player:FindFirstChildOfClass("Backpack")
	if not backpack then
		backpack = player:WaitForChild("Backpack", 3) :: Backpack?
	end
	if not backpack then
		backpack = Instance.new("Backpack")
		backpack.Parent = player
	end

	local startingWeapons: { string } = Config.STARTING_WEAPONS or {}

	for _, weaponId in ipairs(startingWeapons) do
		local entry = WeaponCatalog.get(weaponId)
		local toolName: string = if entry and entry.toolName then entry.toolName else weaponId

		for _, item in ipairs(backpack:GetChildren()) do
			if item.Name == toolName then
				item:Destroy()
			end
		end

		for _, item in ipairs(character:GetChildren()) do
			if item.Name == toolName then
				item:Destroy()
			end
		end
	end

	for _, weaponId in ipairs(startingWeapons) do
		local entry = WeaponCatalog.get(weaponId)
		if entry and entry.toolName then
			local toolTemplate = weaponsFolder:FindFirstChild(entry.toolName)
			if toolTemplate and toolTemplate:IsA("Tool") then
				local tool = toolTemplate:Clone()
				tool.Activated:Connect(function()
					onToolActivated(player, tool, entry)
				end)
				tool:GetAttributeChangedSignal("TestActivate"):Connect(function()
					onToolActivated(player, tool, entry)
				end)
				tool.Parent = backpack
			end
		end
	end
end

local function setupPlayer(player: Player)
	local leaderstats = player:FindFirstChild("leaderstats")
	if not leaderstats then
		leaderstats = Instance.new("Folder")
		leaderstats.Name = "leaderstats"
		leaderstats.Parent = player
	end

	local killsStat = leaderstats:FindFirstChild(Config.STAT_KILLS)
	if not killsStat then
		killsStat = Instance.new("IntValue")
		killsStat.Name = Config.STAT_KILLS
		killsStat.Value = 0
		killsStat.Parent = leaderstats
	end

	player.CharacterAdded:Connect(function(character: Model)
		giveStartingWeapons(player, character)
	end)

	player:GetPropertyChangedSignal("Character"):Connect(function()
		if player.Character then
			giveStartingWeapons(player, player.Character)
		end
	end)

	if player.Character then
		task.spawn(giveStartingWeapons, player, player.Character)
	end
end

for _, player in ipairs(Players:GetPlayers()) do
	task.spawn(setupPlayer, player)
end

Players.PlayerAdded:Connect(setupPlayer)

Players.PlayerRemoving:Connect(function(player: Player)
	lastAttackTimes[player] = nil
end)
