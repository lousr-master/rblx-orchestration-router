--!strict
--[[
FILE: src/shared/Config/Progress.luau
OWNER TASK: config-large
KIND: values
PURPOSE: Provides three foundational Config modules (Match, Remotes, Progress) with exact shared names, attribute strings, and rate values required by the config-large slice, enabling match flow, client-server remotes, and player progression saving for the Wave Survival template.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit individual values directly in each Config file; all editable fields are marked with -- EDIT: comments describing meaning, unit, and normal range. The init.luau automatically merges all child ModuleScripts, so adding new config files requires no changes to init.luau.
HOW TO ADD: Add new ModuleScripts to the src/shared/Config/ folder for additional values; init.luau will merge them automatically and warn on name conflicts, or require them directly by name from other scripts.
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
-- EDIT: Attribute name for damage multiplier
local ATTR_DAMAGE_MULT: string = "DamageMultiplier" -- Player attribute: damage multiplier
-- EDIT: Attribute name for damage buff
local ATTR_DAMAGE_BUFF: string = "DamageBuff" -- Player attribute: temporary damage buff
-- EDIT: Attribute name for last hit by user ID
local ATTR_LAST_HIT_BY: string = "LastHitBy" -- Enemy attribute: UserId of last attacker
return {
	ATTR_COINS = ATTR_COINS,
	ATTR_XP = ATTR_XP,
	ATTR_LEVEL = ATTR_LEVEL,
	DATASTORE_NAME = DATASTORE_NAME,
	SAVE_ENABLED = SAVE_ENABLED,
	AUTOSAVE_SECONDS = AUTOSAVE_SECONDS,
	START_COINS = START_COINS,
	ATTR_DAMAGE_MULT = ATTR_DAMAGE_MULT,
	ATTR_DAMAGE_BUFF = ATTR_DAMAGE_BUFF,
	ATTR_LAST_HIT_BY = ATTR_LAST_HIT_BY,
}
