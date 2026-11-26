--!strict
--[[
FILE: src/shared/Config/Combat.luau
OWNER TASK: config
KIND: values
PURPOSE: Provides centralized gameplay configuration for the Wave Survival template, defining shared instance names, tags, attributes, state strings, wave timing values, and combat parameters that all other modules read.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit individual values directly in each Config file (Shared.luau, Wave.luau, Combat.luau); all editable fields are marked with -- EDIT: comments describing meaning, unit, and normal range. The init.luau automatically merges all child ModuleScripts, so adding new config files requires no changes to init.luau.
HOW TO ADD: Add new ModuleScripts to the src/shared/Config/ folder for additional values, or add new shared names/tags/attributes to Shared.luau; init.luau will merge them automatically and warn on name conflicts.
]]
-- EDIT: List of weapon entry IDs given to players on spawn
local STARTING_WEAPONS: { string } = { "Sword", "Whirl" } -- Weapon entry IDs that players start with
-- EDIT: Color for hit flash (when enemy is hit)
local HIT_FLASH_COLOR: Color3 = Color3.new(1, 1, 1) -- White flash when enemy is hit
-- EDIT: Color for kill flash (when enemy dies)
local KILL_FLASH_COLOR: Color3 = Color3.new(1, 0.4, 0) -- Orange-red flash when enemy is killed
-- EDIT: Duration of hit flash (seconds)
local HIT_FLASH_SECONDS: number = 0.12 -- Duration of flash when enemy is hit
-- EDIT: Duration of kill flash (seconds)
local KILL_FLASH_SECONDS: number = 0.25 -- Duration of flash when enemy is killed
-- EDIT: Size of hitmarker (pixels)
local HITMARKER_SIZE: number = 24 -- Size of the hitmarker in pixels
-- EDIT: Duration of hitmarker display (seconds)
local HITMARKER_SECONDS: number = 0.15 -- Time hitmarker stays visible
-- EDIT: Color of hitmarker
local HITMARKER_COLOR: Color3 = Color3.new(1, 1, 1) -- White color for hitmarker
return {
	STARTING_WEAPONS = STARTING_WEAPONS,
	HIT_FLASH_COLOR = HIT_FLASH_COLOR,
	KILL_FLASH_COLOR = KILL_FLASH_COLOR,
	HIT_FLASH_SECONDS = HIT_FLASH_SECONDS,
	KILL_FLASH_SECONDS = KILL_FLASH_SECONDS,
	HITMARKER_SIZE = HITMARKER_SIZE,
	HITMARKER_SECONDS = HITMARKER_SECONDS,
	HITMARKER_COLOR = HITMARKER_COLOR,
}
