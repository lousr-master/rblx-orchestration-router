--!strict
--[[
FILE: src/shared/Config/Combat.luau
OWNER TASK: config
KIND: values
PURPOSE: Provides the four Config files for the Wave Survival template, exposing all gameplay values, names, and timing parameters.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit values directly in each Config file; all fields have -- EDIT: comments describing meaning, unit, and normal range.
HOW TO ADD: Add new Config ModuleScripts to the folder - init.luau merges them automatically. Add new shared names to Shared.luau, new wave timings to Wave.luau, or new combat values to Combat.luau.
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
