--!strict
--[[
FILE: src/shared/Config/Progress.luau
OWNER TASK: config-large
KIND: values
PURPOSE: Provide three Config modules (Match, Remotes, Progress) with exact shared names, attribute strings, and rate values required by the config-large slice, enabling the match flow, remote validation, and player progression saving.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit individual values in each file; all editable fields are marked with -- EDIT: comments describing meaning, unit, and normal range.
HOW TO ADD: Add new fields to the appropriate Config file or extend the existing tables; the init.luau merger will automatically incorporate them.
]]
-- EDIT: Attribute name for coins on player
local ATTR_COINS: string = "Coins" -- Player attribute: coin count
-- EDIT: Attribute name for experience on player
local ATTR_XP: string = "XP" -- Player attribute: experience points
-- EDIT: Attribute name for level on player
local ATTR_LEVEL: string = "Level" -- Player attribute: level
-- EDIT: DataStore name for saving progress
local DATASTORE_NAME: string = "WaveSurvivalProfile1" -- DataStore name
-- EDIT: Whether saving is enabled (true) or disabled (false) for testing
local SAVE_ENABLED: boolean = true -- Enable/disable saving
-- EDIT: Seconds between automatic saves
local AUTOSAVE_SECONDS: number = 60 -- Autosave interval
-- EDIT: Starting coins given to a new player
local START_COINS: number = 0 -- Initial coin amount
return {
	ATTR_COINS = ATTR_COINS,
	ATTR_XP = ATTR_XP,
	ATTR_LEVEL = ATTR_LEVEL,
	DATASTORE_NAME = DATASTORE_NAME,
	SAVE_ENABLED = SAVE_ENABLED,
	AUTOSAVE_SECONDS = AUTOSAVE_SECONDS,
	START_COINS = START_COINS,
}
