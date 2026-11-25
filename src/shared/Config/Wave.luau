--!strict
--[[
FILE: src/shared/Config/Wave.luau
OWNER TASK: config
KIND: values
PURPOSE: Provides the four Config files for the Wave Survival template, exposing all gameplay values, names, and timing parameters.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit values directly in each Config file; all fields have -- EDIT: comments describing meaning, unit, and normal range.
HOW TO ADD: Add new Config ModuleScripts to the folder - init.luau merges them automatically. Add new shared names to Shared.luau, new wave timings to Wave.luau, or new combat values to Combat.luau.
]]
-- EDIT: Delay before first wave starts (seconds)
local FIRST_WAVE_DELAY: number = 2 -- Time to wait after game start before wave 1 begins
-- EDIT: Pause between waves (seconds)
local INTERMISSION_SECONDS: number = 3 -- Time between cleared waves before next wave starts
-- EDIT: Delay before game restart after win/loss (seconds)
local RESTART_SECONDS: number = 4 -- Time after win/loss before game resets
-- EDIT: Text shown when waiting for players
local TEXT_WAITING: string = "Waiting..." -- HUD status text during waiting state
-- EDIT: Text shown during active wave
local TEXT_IN_WAVE: string = "Fight!" -- HUD status text during wave
-- EDIT: Text shown between waves
local TEXT_INTERMISSION: string = "Next wave soon..." -- HUD status text during intermission
-- EDIT: Text shown when players win
local TEXT_WON: string = "You win!" -- HUD status text when all waves cleared
-- EDIT: Text shown when players lose
local TEXT_LOST: string = "You lost!" -- HUD status text when all players dead
-- EDIT: Format string for wave label (uses wave number)
local WAVE_LABEL_FORMAT: string = "Wave %d" -- Format for wave display label
-- EDIT: Format string for enemies label (uses count)
local ENEMIES_LABEL_FORMAT: string = "Enemies: %d" -- Format for enemies remaining label
return {
	FIRST_WAVE_DELAY = FIRST_WAVE_DELAY,
	INTERMISSION_SECONDS = INTERMISSION_SECONDS,
	RESTART_SECONDS = RESTART_SECONDS,
	TEXT_WAITING = TEXT_WAITING,
	TEXT_IN_WAVE = TEXT_IN_WAVE,
	TEXT_INTERMISSION = TEXT_INTERMISSION,
	TEXT_WON = TEXT_WON,
	TEXT_LOST = TEXT_LOST,
	WAVE_LABEL_FORMAT = WAVE_LABEL_FORMAT,
	ENEMIES_LABEL_FORMAT = ENEMIES_LABEL_FORMAT,
}
