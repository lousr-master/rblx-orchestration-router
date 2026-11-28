--!strict
--[[
FILE: src/shared/Config/Remotes.luau
OWNER TASK: config-large
KIND: values
PURPOSE: Provides three foundational Config modules (Match, Remotes, Progress) with exact shared names, attribute strings, and rate values required by the config-large slice, enabling match flow, client-server remotes, and player progression saving for the Wave Survival template.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit individual values directly in each Config file; all editable fields are marked with -- EDIT: comments describing meaning, unit, and normal range. The init.luau automatically merges all child ModuleScripts, so adding new config files requires no changes to init.luau.
HOW TO ADD: Add new ModuleScripts to the src/shared/Config/ folder for additional values; init.luau will merge them automatically and warn on name conflicts, or require them directly by name from other scripts.
]]
-- EDIT: Folder name in ReplicatedStorage for remotes
local REMOTES_FOLDER_NAME: string = "Remotes" -- Name of the folder in ReplicatedStorage
-- EDIT: Minimum interval between same remote usage by same player (seconds)
local REMOTE_MIN_INTERVAL: number = 0.2 -- Cooldown to prevent spam
-- EDIT: Remote event name for ready vote
local REMOTE_READY: string = "Ready" -- Client to server: boolean
-- EDIT: Remote event name for mode selection
local REMOTE_SELECT_MODE: string = "SelectMode" -- Client to server: string mode id
-- EDIT: Remote event name for arena selection
local REMOTE_SELECT_ARENA: string = "SelectArena" -- Client to server: string arena id
-- EDIT: Remote event name for buying upgrades
local REMOTE_BUY_UPGRADE: string = "BuyUpgrade" -- Client to server: string upgrade id
-- EDIT: Remote event name for notifications
local REMOTE_NOTIFY: string = "Notify" -- Server to client: string message
return {
	REMOTES_FOLDER_NAME = REMOTES_FOLDER_NAME,
	REMOTE_MIN_INTERVAL = REMOTE_MIN_INTERVAL,
	REMOTE_READY = REMOTE_READY,
	REMOTE_SELECT_MODE = REMOTE_SELECT_MODE,
	REMOTE_SELECT_ARENA = REMOTE_SELECT_ARENA,
	REMOTE_BUY_UPGRADE = REMOTE_BUY_UPGRADE,
	REMOTE_NOTIFY = REMOTE_NOTIFY,
}
