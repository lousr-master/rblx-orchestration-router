--!strict
--[[
FILE: src/client/LobbyUi.client.luau
OWNER TASK: lobby-ui
KIND: core
PURPOSE: Creates a lobby UI LocalScript that displays a ready button, mode/arena selection buttons, countdown text, and notify messages, sliding in/out from the screen edge using TweenService when showing/hiding.
USES: Config
VALUES USED: PANEL_SLIDE_SECONDS, REMOTES_FOLDER_NAME, REMOTE_READY, REMOTE_SELECT_MODE, REMOTE_SELECT_ARENA, REMOTE_NOTIFY, ATTR_READY, ATTR_VOTE_MODE, ATTR_VOTE_ARENA, ATTR_MATCH_STATE, MATCH_LOBBY, MATCH_STARTING, START_COUNTDOWN_SECONDS
HOW TO CHANGE: Edit Config values for names, texts, and timing in the respective Config files; modify button styles or sliding duration in the script; add new mode/arena entries to their catalogs for automatic button generation. The PANEL_SLIDE_SECONDS value is read from Config.Match.luau.
HOW TO ADD: Add new mode/arena entries to src/shared/Catalog/Modes/ or src/shared/Catalog/Arenas/; buttons are created dynamically from the catalog entries.
]]
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Players = game:GetService("Players")
local Workspace = game:GetService("Workspace")
local TweenService = game:GetService("TweenService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))

local player = Players.LocalPlayer

-- Create ScreenGui in PlayerGui at runtime (ResetOnSpawn false)
local ScreenGui = Instance.new("ScreenGui")
ScreenGui.Name = "LobbyUi"
ScreenGui.ResetOnSpawn = false
ScreenGui.Parent = player:WaitForChild("PlayerGui")

-- Main frame that slides in/out from screen edge
local MainFrame = Instance.new("Frame")
MainFrame.Name = "MainFrame"
MainFrame.Size = UDim2.fromOffset(350, 420)
-- Initially off-screen right (position will be animated in)
MainFrame.Position = UDim2.new(1.5, 0, 0.5, -210)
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

-- Tween info for panel sliding (uses Config.PANEL_SLIDE_SECONDS)
local slideInInfo =
	TweenInfo.new(Config.PANEL_SLIDE_SECONDS, Enum.EasingStyle.Quad, Enum.EasingDirection.Out)
local slideOutInfo =
	TweenInfo.new(Config.PANEL_SLIDE_SECONDS, Enum.EasingStyle.Quad, Enum.EasingDirection.In)

-- Slide panel in from screen edge
local function slidePanelIn()
	local goal = { Position = UDim2.new(0.5, -175, 0.5, -210) }
	TweenService:Create(MainFrame, slideInInfo, goal):Play()
end

-- Slide panel out to screen edge
local function slidePanelOut()
	local goal = { Position = UDim2.new(1.5, 0, 0.5, -210) }
	TweenService:Create(MainFrame, slideOutInfo, goal):Play()
end

-- Get remotes folder and individual remotes
local remotesFolder = ReplicatedStorage:WaitForChild(Config.REMOTES_FOLDER_NAME)
local readyRemote = remotesFolder:WaitForChild(Config.REMOTE_READY)
local selectModeRemote = remotesFolder:WaitForChild(Config.REMOTE_SELECT_MODE)
local selectArenaRemote = remotesFolder:WaitForChild(Config.REMOTE_SELECT_ARENA)
local notifyRemote = remotesFolder:WaitForChild(Config.REMOTE_NOTIFY)

-- Track mode buttons for highlighting
local modeButtons = {} -- {id = button}
local arenaButtons = {} -- {id = button}

-- Create mode buttons from catalog
local function createModeButtons()
	local success, modeCatalog =
		pcall(require, Shared:WaitForChild("Catalog"):WaitForChild("Modes"))
	if not success then
		warn("Could not load mode catalog")
		return
	end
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

-- Create arena buttons from catalog
local function createArenaButtons()
	local success, arenaCatalog =
		pcall(require, Shared:WaitForChild("Catalog"):WaitForChild("Arenas"))
	if not success then
		warn("Could not load arena catalog")
		return
	end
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

-- Update ready button state based on player attribute
local function updateReadyButton()
	local isReady = player:GetAttribute(Config.ATTR_READY) or false
	ReadyButton.Text = "Ready: " .. (isReady and "ON" or "OFF")
	ReadyButton.BackgroundColor3 = isReady and Color3.fromRGB(100, 200, 100)
		or Color3.fromRGB(100, 100, 255)
end

-- Update vote button highlights based on player's current votes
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

-- Update match state: slide panel, show/hide, and show countdown text during STARTING
local function updateMatchState()
	local state = Workspace:GetAttribute(Config.ATTR_MATCH_STATE)

	if state == Config.MATCH_LOBBY or state == Config.MATCH_STARTING then
		slidePanelIn()
		MainFrame.Visible = true
		-- Show countdown text only during STARTING
		if state == Config.MATCH_STARTING then
			NotificationLabel.Visible = true
			NotificationLabel.Text =
				string.format("Round starting in %d seconds...", Config.START_COUNTDOWN_SECONDS)
		else
			NotificationLabel.Visible = false
		end
	else
		slidePanelOut()
		-- Wait for slide out to complete, then hide
		task.delay(Config.PANEL_SLIDE_SECONDS + 0.1, function()
			MainFrame.Visible = false
			NotificationLabel.Visible = false
		end)
	end
end

-- Update countdown text based on match state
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

-- Ready button click: toggle ready state and fire remote
ReadyButton.MouseButton1Click:Connect(function()
	local isReady = player:GetAttribute(Config.ATTR_READY) or false
	readyRemote:FireServer(not isReady)
end)

-- Notify remote handler (server to client): show message for 3 seconds
notifyRemote.OnClientEvent:Connect(function(text)
	NotificationLabel.Visible = true
	NotificationLabel.Text = text

	-- Hide after 3 seconds
	task.delay(3, function()
		NotificationLabel.Visible = false
	end)
end)

-- Attribute change listeners (react to changes, no polling)
player:GetAttributeChangedSignal(Config.ATTR_READY):Connect(updateReadyButton)
player:GetAttributeChangedSignal(Config.ATTR_VOTE_MODE):Connect(updateVoteHighlights)
player:GetAttributeChangedSignal(Config.ATTR_VOTE_ARENA):Connect(updateVoteHighlights)
Workspace:GetAttributeChangedSignal(Config.ATTR_MATCH_STATE):Connect(function()
	updateMatchState()
	updateCountdown()
end)

-- Initialize UI elements
createModeButtons()
createArenaButtons()
updateReadyButton()
updateVoteHighlights()
-- Check initial match state and slide panel in if needed
local initialState = Workspace:GetAttribute(Config.ATTR_MATCH_STATE)
if initialState == Config.MATCH_LOBBY or initialState == Config.MATCH_STARTING then
	slidePanelIn()
	MainFrame.Visible = true
	updateCountdown()
end
