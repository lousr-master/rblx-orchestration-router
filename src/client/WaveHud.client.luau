--!strict
--[[
FILE: src/client/WaveHud.client.luau
OWNER TASK: wave-hud
KIND: core
PURPOSE: Wave HUD client script that reads Workspace attributes and Config values to display wave number, enemies remaining, and game state on the HUD, updating live via attribute change signals.
USES: Config, Catalog/Waves
VALUES USED: WAVE_HUD_NAME, WAVE_LABEL_NAME, ENEMIES_LABEL_NAME, STATUS_LABEL_NAME, ATTR_WAVE, WAVE_LABEL_FORMAT, ATTR_ENEMIES_LEFT, ENEMIES_LABEL_FORMAT, ATTR_STATE, STATE_WAITING, STATE_IN_WAVE, TEXT_IN_WAVE, STATE_INTERMISSION, TEXT_INTERMISSION, STATE_WON, TEXT_WON, STATE_LOST, TEXT_LOST, TEXT_WAITING
HOW TO CHANGE: Edit Config files (Config/Wave.luau for texts/format, Config/Shared.luau for label instance names) to customize HUD; no script logic changes required.
HOW TO ADD: Add new game state texts and label formats to Config.Wave, and extend the state-to-text mapping in this script if new states are introduced.
]]
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Players = game:GetService("Players")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local WaveCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Waves"))

print("WaveHud: started")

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

-- Get label references safely; use recursive FindFirstChild to avoid infinite yield
local function findLabel(name: string): TextLabel?
	local inst = hud:FindFirstChild(name, true)
	if not inst then
		warn(
			string.format("WaveHud: Could not find label '%s' in '%s'", name, Config.WAVE_HUD_NAME)
		)
		return nil
	end
	if not inst:IsA("TextLabel") then
		warn(string.format("WaveHud: '%s' is not a TextLabel (%s)", name, inst.ClassName))
		return nil
	end
	return inst
end

local waveLabel: TextLabel? = findLabel(Config.WAVE_LABEL_NAME)
local enemiesLabel: TextLabel? = findLabel(Config.ENEMIES_LABEL_NAME)
local statusLabel: TextLabel? = findLabel(Config.STATUS_LABEL_NAME)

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

-- Initial update at script start
updateHUD()

-- Connect to attribute changed signals for live updates
local attributeSignals = { Config.ATTR_WAVE, Config.ATTR_ENEMIES_LEFT, Config.ATTR_STATE }
for _, attrName in ipairs(attributeSignals) do
	local signal = game.Workspace:GetAttributeChangedSignal(attrName)
	if signal then
		signal:Connect(updateHUD)
	end
end
