--!strict
--[[
FILE: src/client/WaveHud.client.luau
OWNER TASK: wave-hud
KIND: core
PURPOSE: Displays wave, enemies, and status on the HUD client.
USES: Config, WaveCatalog
VALUES USED: WAVE_HUD_NAME, WAVE_LABEL_NAME, ENEMIES_LABEL_NAME, STATUS_LABEL_NAME, TEXT_WAITING, TEXT_IN_WAVE, TEXT_INTERMISSION, TEXT_WON, TEXT_LOST, WAVE_LABEL_FORMAT, ENEMIES_LABEL_FORMAT, ATTR_WAVE, ATTR_ENEMIES_LEFT, ATTR_STATE, STATE_WAITING, STATE_IN_WAVE, STATE_INTERMISSION, STATE_WON, STATE_LOST
HOW TO CHANGE: Edit Config files to change texts, formats, or state strings.
HOW TO ADD: Add new state texts/formats to Config.
]]
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Players = game:GetService("Players")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local WaveCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Waves"))

-- Wait up to 15 s for the HUD to exist in PlayerGui
local playerGui = Players.LocalPlayer:FindFirstChild("PlayerGui")
if not playerGui then
	playerGui = Players.LocalPlayer:WaitForChild("PlayerGui")
end

local hud: ScreenGui
local timeout: number = tick() + 15
repeat
	task.wait()
	hud = playerGui:FindFirstChild(Config.WAVE_HUD_NAME)
until hud ~= nil or tick() > timeout

if not hud then
	warn(string.format("WaveHud: Could not find HUD '%s' after 15 seconds", Config.WAVE_HUD_NAME))
	return
end

-- Get label references safely; use FindFirstChild to avoid infinite yield
local waveLabel: TextLabel = hud:FindFirstChild(Config.WAVE_LABEL_NAME)
local enemiesLabel: TextLabel = hud:FindFirstChild(Config.ENEMIES_LABEL_NAME)
local statusLabel: TextLabel = hud:FindFirstChild(Config.STATUS_LABEL_NAME)

-- Update the HUD based on current Workspace attributes
local function updateHUD()
	-- Read current wave number from Workspace attribute
	local waveAttribute = game.Workspace:GetAttribute(Config.ATTR_WAVE)
	local waveNumber: number = if waveAttribute ~= nil then tonumber(waveAttribute) else 0

	-- Get total wave count from catalog
	local totalWaves: number = WaveCatalog.count()

	-- Update WaveLabel: 'Wave N / T' (N from attribute, '-' when 0; T from catalog count)
	if waveLabel then
		if waveNumber == 0 then
			waveLabel.Text = "- / " .. totalWaves
		else
			waveLabel.Text = string.format(Config.WAVE_LABEL_FORMAT, waveNumber)
				.. " / "
				.. totalWaves
		end
	end

	-- Update EnemiesLabel: 'Enemies: N' from EnemiesLeft attribute
	if enemiesLabel then
		local enemiesAttr = game.Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT)
		local enemiesLeft: number = if enemiesAttr ~= nil then tonumber(enemiesAttr) else 0
		enemiesLabel.Text = string.format(Config.ENEMIES_LABEL_FORMAT, enemiesLeft)
	end

	-- Update StatusLabel based on game state
	if statusLabel then
		local state: string = game.Workspace:GetAttribute(Config.ATTR_STATE) or Config.STATE_WAITING
		local statusText: string

		if state == Config.STATE_IN_WAVE then
			statusText = Config.TEXT_IN_WAVE
		elseif state == Config.STATE_INTERMISSION then
			statusText = Config.TEXT_INTERMISSION
		elseif state == Config.STATE_WON then
			statusText = Config.TEXT_WON
		elseif state == Config.STATE_LOST then
			statusText = Config.TEXT_LOST
		else
			statusText = Config.TEXT_WAITING
		end

		statusLabel.Text = statusText
	end
end

-- Initial update at script start (only if labels exist)
if waveLabel and enemiesLabel and statusLabel then
	updateHUD()
end

-- Connect to attribute changed signals for live updates
local attributeSignals = { Config.ATTR_WAVE, Config.ATTR_ENEMIES_LEFT, Config.ATTR_STATE }
for _, attrName in ipairs(attributeSignals) do
	local signal = game.Workspace:GetAttributeChangedSignal(attrName)
	if signal then
		signal:Connect(updateHUD)
	end
end
