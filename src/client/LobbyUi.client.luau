--!strict
--[[
FILE: src/client/LobbyUi.client.luau
OWNER TASK: lobby-ui
KIND: core
PURPOSE: Lobby UI LocalScript that displays ready button, mode/arena selection buttons, and countdown/notify messages.
USES: Config, Catalog/Modes, Catalog/Arenas
VALUES USED: REMOTES_FOLDER_NAME, REMOTE_READY, REMOTE_SELECT_MODE, REMOTE_SELECT_ARENA, REMOTE_NOTIFY, ATTR_READY, ATTR_VOTE_MODE, ATTR_VOTE_ARENA, ATTR_MATCH_STATE, MATCH_LOBBY, MATCH_STARTING, START_COUNTDOWN_SECONDS
HOW TO CHANGE: Edit Config values for names, texts, and timing; modify button styles in the script.
HOW TO ADD: Add new mode/arena entries to their respective catalogs; buttons are created dynamically.
]]
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Players = game:GetService("Players")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))

local player = Players.LocalPlayer

-- Create ScreenGui in PlayerGui at runtime (ResetOnSpawn false)
local ScreenGui = Instance.new("ScreenGui")
ScreenGui.Name = "LobbyUi"
ScreenGui.ResetOnSpawn = false
ScreenGui.Parent = player:WaitForChild("PlayerGui")

-- Main frame (visible in LOBBY/STARTING, hidden otherwise)
local MainFrame = Instance.new("Frame")
MainFrame.Name = "MainFrame"
MainFrame.Size = UDim2.fromOffset(350, 420)
MainFrame.Position = UDim2.new(0.5, -175, 0.5, -210)
MainFrame.BackgroundColor3 = Color3.fromRGB(40, 40, 40)
MainFrame.Visible = false
MainFrame.Parent = ScreenGui

-- Ready button (toggles and fires Ready remote)
local ReadyButton = Instance.new("TextButton")
ReadyButton.Name = "ReadyButton"
ReadyButton.Size = UDim2.new(1, -20, 0, 44)
ReadyButton.Position = UDim2.fromOffset(10, 356)
ReadyButton.BackgroundColor3 = Color3.fromRGB(100, 100, 255)
ReadyButton.Text = "Ready: OFF"
ReadyButton.TextColor3 = Color3.fromRGB(255, 255, 255)
ReadyButton.Font = Enum.Font.SourceSans
ReadyButton.TextSize = 14
ReadyButton.Parent = MainFrame

-- Notification label (countdown text + Notify messages)
local NotificationLabel = Instance.new("TextLabel")
NotificationLabel.Name = "Notification"
NotificationLabel.Size = UDim2.new(1, -20, 0, 28)
NotificationLabel.Position = UDim2.fromOffset(10, 10)
NotificationLabel.BackgroundTransparency = 1
NotificationLabel.Text = ""
NotificationLabel.TextColor3 = Color3.fromRGB(255, 255, 255)
NotificationLabel.TextStrokeTransparency = 0.5
NotificationLabel.TextSize = 14
NotificationLabel.Visible = false
NotificationLabel.Parent = MainFrame

-- Mode button container
local ModeContainer = Instance.new("ScrollingFrame")
ModeContainer.Name = "ModeContainer"
ModeContainer.Size = UDim2.new(1, -20, 0, 150)
ModeContainer.Position = UDim2.fromOffset(10, 50)
ModeContainer.BackgroundColor3 = Color3.fromRGB(60, 60, 60)
ModeContainer.ScrollBarThickness = 6
ModeContainer.CanvasSize = UDim2.fromScale(0, 0)
ModeContainer.Parent = MainFrame

-- Mode title
local ModeTitle = Instance.new("TextLabel")
ModeTitle.Name = "ModeTitle"
ModeTitle.Size = UDim2.new(1, -20, 0, 20)
ModeTitle.Position = UDim2.fromOffset(10, 42)
ModeTitle.BackgroundTransparency = 1
ModeTitle.Text = "Select Mode"
ModeTitle.TextColor3 = Color3.fromRGB(200, 200, 200)
ModeTitle.TextXAlignment = Enum.TextXAlignment.Left
ModeTitle.Font = Enum.Font.SourceSansBold
ModeTitle.TextSize = 14
ModeTitle.Parent = MainFrame

-- Arena button container
local ArenaContainer = Instance.new("ScrollingFrame")
ArenaContainer.Name = "ArenaContainer"
ArenaContainer.Size = UDim2.new(1, -20, 0, 150)
ArenaContainer.Position = UDim2.fromOffset(10, 202)
ArenaContainer.BackgroundColor3 = Color3.fromRGB(60, 60, 60)
ArenaContainer.ScrollBarThickness = 6
ArenaContainer.CanvasSize = UDim2.fromScale(0, 0)
ArenaContainer.Parent = MainFrame

-- Arena title
local ArenaTitle = Instance.new("TextLabel")
ArenaTitle.Name = "ArenaTitle"
ArenaTitle.Size = UDim2.new(1, -20, 0, 20)
ArenaTitle.Position = UDim2.fromOffset(10, 152)
ArenaTitle.BackgroundTransparency = 1
ArenaTitle.Text = "Select Arena"
ArenaTitle.TextColor3 = Color3.fromRGB(200, 200, 200)
ArenaTitle.TextXAlignment = Enum.TextXAlignment.Left
ArenaTitle.Font = Enum.Font.SourceSansBold
ArenaTitle.TextSize = 14
ArenaTitle.Parent = MainFrame

-- Get remotes
local remotesFolder = ReplicatedStorage:WaitForChild(Config.REMOTES_FOLDER_NAME)
local readyRemote = remotesFolder:WaitForChild(Config.REMOTE_READY)
local selectModeRemote = remotesFolder:WaitForChild(Config.REMOTE_SELECT_MODE)
local selectArenaRemote = remotesFolder:WaitForChild(Config.REMOTE_SELECT_ARENA)
local notifyRemote = remotesFolder:WaitForChild(Config.REMOTE_NOTIFY)

-- Track mode buttons for highlighting
local modeButtons = {}
local arenaButtons = {}

-- Create mode buttons
local function createModeButtons()
	local modeCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Modes"))
	local modes = modeCatalog.all()

	local yPos = 0
	for _, mode in ipairs(modes) do
		local btn = Instance.new("TextButton")
		btn.Name = mode.id
		btn.Size = UDim2.new(1, -10, 0, 30)
		btn.Position = UDim2.fromOffset(5, yPos)
		btn.BackgroundColor3 = Color3.fromRGB(80, 80, 80)
		btn.Text = mode.displayName
		btn.TextColor3 = Color3.fromRGB(255, 255, 255)
		btn.Font = Enum.Font.SourceSans
		btn.TextSize = 12
		btn.Parent = ModeContainer

		btn.MouseButton1Click:Connect(function()
			selectModeRemote:FireServer(mode.id)
		end)

		modeButtons[mode.id] = btn
		yPos += 35
	end

	ModeContainer.CanvasSize = UDim2.fromOffset(0, yPos)
end

-- Create arena buttons
local function createArenaButtons()
	local arenaCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Arenas"))
	local arenas = arenaCatalog.all()

	local yPos = 0
	for _, arena in ipairs(arenas) do
		local btn = Instance.new("TextButton")
		btn.Name = arena.id
		btn.Size = UDim2.new(1, -10, 0, 30)
		btn.Position = UDim2.fromOffset(5, yPos)
		btn.BackgroundColor3 = Color3.fromRGB(80, 80, 80)
		btn.Text = arena.displayName
		btn.TextColor3 = Color3.fromRGB(255, 255, 255)
		btn.Font = Enum.Font.SourceSans
		btn.TextSize = 12
		btn.Parent = ArenaContainer

		btn.MouseButton1Click:Connect(function()
			selectArenaRemote:FireServer(arena.id)
		end)

		arenaButtons[arena.id] = btn
		yPos += 35
	end

	ArenaContainer.CanvasSize = UDim2.fromOffset(0, yPos)
end

-- Update ready button state
local function updateReadyButton()
	local isReady = player:GetAttribute(Config.ATTR_READY) or false
	ReadyButton.Text = "Ready: " .. (isReady and "ON" or "OFF")
	ReadyButton.BackgroundColor3 = isReady and Color3.fromRGB(100, 200, 100)
		or Color3.fromRGB(100, 100, 255)
end

-- Update vote button highlights
local function updateVoteHighlights()
	local voteMode = player:GetAttribute(Config.ATTR_VOTE_MODE)
	local voteArena = player:GetAttribute(Config.ATTR_VOTE_ARENA)

	for id, btn in pairs(modeButtons) do
		btn.BackgroundColor3 = (id == voteMode) and Color3.fromRGB(100, 100, 255)
			or Color3.fromRGB(80, 80, 80)
	end

	for id, btn in pairs(arenaButtons) do
		btn.BackgroundColor3 = (id == voteArena) and Color3.fromRGB(100, 100, 255)
			or Color3.fromRGB(80, 80, 80)
	end
end

-- Handle match state changes
local function updateMatchState()
	local state = Workspace:GetAttribute(Config.ATTR_MATCH_STATE)

	if state == Config.MATCH_LOBBY or state == Config.MATCH_STARTING then
		MainFrame.Visible = true
	else
		MainFrame.Visible = false
	end
end

-- Handle countdown text
local function updateCountdown()
	local state = Workspace:GetAttribute(Config.ATTR_MATCH_STATE)

	if state == Config.MATCH_STARTING then
		NotificationLabel.Visible = true
		NotificationLabel.Text =
			string.format("Round starting in %d seconds...", Config.START_COUNTDOWN_SECONDS)
	else
		NotificationLabel.Visible = false
	end
end

-- Ready button click handler
ReadyButton.MouseButton1Click:Connect(function()
	local isReady = player:GetAttribute(Config.ATTR_READY) or false
	readyRemote:FireServer(not isReady)
end)

-- Notify remote handler (server to client)
notifyRemote.OnClientEvent:Connect(function(text)
	NotificationLabel.Visible = true
	NotificationLabel.Text = text

	-- Hide after 3 seconds
	task.delay(3, function()
		if NotificationLabel.Text == text then
			NotificationLabel.Visible = false
		end
	end)
end)

-- Attribute change listeners
player:GetAttributeChangedSignal(Config.ATTR_READY):Connect(updateReadyButton)
player:GetAttributeChangedSignal(Config.ATTR_VOTE_MODE):Connect(updateVoteHighlights)
player:GetAttributeChangedSignal(Config.ATTR_VOTE_ARENA):Connect(updateVoteHighlights)
Workspace:GetAttributeChangedSignal(Config.ATTR_MATCH_STATE):Connect(function()
	updateMatchState()
	updateCountdown()
end)

-- Initialize
createModeButtons()
createArenaButtons()
updateReadyButton()
updateVoteHighlights()
updateMatchState()
updateCountdown()
