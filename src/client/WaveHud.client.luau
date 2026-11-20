--!strict

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))

local player = Players.LocalPlayer
local playerGui = player:WaitForChild("PlayerGui") :: PlayerGui
local hudGui: Instance? = playerGui:FindFirstChild(Config.HUD_NAME)
	or playerGui:WaitForChild(Config.HUD_NAME, 15)

local function updateHud()
	if not hudGui or not hudGui.Parent then
		return
	end

	local waveLabel = hudGui:FindFirstChild(Config.HUD_WAVE_LABEL, true) :: TextLabel?
	local enemiesLabel = hudGui:FindFirstChild(Config.HUD_ENEMIES_LABEL, true) :: TextLabel?
	local statusLabel = hudGui:FindFirstChild(Config.HUD_STATUS_LABEL, true) :: TextLabel?

	local wave = Workspace:GetAttribute(Config.ATTR_WAVE)
	local enemiesLeft = Workspace:GetAttribute(Config.ATTR_ENEMIES_LEFT)
	local state = Workspace:GetAttribute(Config.ATTR_STATE)

	local waveNum = if type(wave) == "number" then wave else 0
	local enemiesNum = if type(enemiesLeft) == "number" then enemiesLeft else 0
	local stateStr = if type(state) == "string" then state else Config.STATE_WAITING

	if waveLabel then
		if waveNum <= 0 then
			waveLabel.Text = "Wave - / " .. tostring(Config.TOTAL_WAVES)
		else
			waveLabel.Text = "Wave " .. tostring(waveNum) .. " / " .. tostring(Config.TOTAL_WAVES)
		end
	end

	if enemiesLabel then
		enemiesLabel.Text = "Enemies: " .. tostring(enemiesNum)
	end

	if statusLabel then
		if stateStr == Config.STATE_WAITING then
			statusLabel.Text = "Get ready"
		elseif stateStr == Config.STATE_IN_WAVE then
			statusLabel.Text = "Fight!"
		elseif stateStr == Config.STATE_INTERMISSION then
			statusLabel.Text = "Next wave soon"
		elseif stateStr == Config.STATE_WON then
			statusLabel.Text = "You win!"
		elseif stateStr == Config.STATE_LOST then
			statusLabel.Text = "You lost"
		else
			statusLabel.Text = stateStr
		end
	end
end

-- Hook up attribute change signals on Workspace
Workspace:GetAttributeChangedSignal(Config.ATTR_WAVE):Connect(updateHud)
Workspace:GetAttributeChangedSignal(Config.ATTR_ENEMIES_LEFT):Connect(updateHud)
Workspace:GetAttributeChangedSignal(Config.ATTR_STATE):Connect(updateHud)

-- Hook up ChildAdded on PlayerGui in case the ScreenGui is replaced
playerGui.ChildAdded:Connect(function(child)
	if child.Name == Config.HUD_NAME then
		hudGui = child
		updateHud()
	end
end)

-- Initial update
updateHud()
