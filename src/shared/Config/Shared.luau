--!strict
--[[
FILE: src/shared/Config/Shared.luau
OWNER TASK: config
KIND: values
PURPOSE: Provides centralized gameplay configuration for the Wave Survival template, defining shared instance names, tags, attributes, state strings, wave timing values, and combat parameters that all other modules read.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit individual values directly in each Config file (Shared.luau, Wave.luau, Combat.luau); all editable fields are marked with -- EDIT: comments describing meaning, unit, and normal range. The init.luau automatically merges all child ModuleScripts, so adding new config files requires no changes to init.luau.
HOW TO ADD: Add new ModuleScripts to the src/shared/Config/ folder for additional values, or add new shared names/tags/attributes to Shared.luau; init.luau will merge them automatically and warn on name conflicts.
]]
-- EDIT: Arena model name in Workspace
local ARENA_NAME: string = "Arena" -- The main arena model in Workspace
-- EDIT: Player spawn location name
local PLAYER_SPAWN_NAME: string = "PlayerSpawn" -- SpawnLocation inside Arena for players
-- EDIT: Enemy spawns folder name
local ENEMY_SPAWNS_NAME: string = "EnemySpawns" -- Folder in Arena containing six spawn parts
-- EDIT: Enemies folder name in Workspace
local ENEMIES_FOLDER_NAME: string = "Enemies" -- Folder in Workspace for all enemy models
-- EDIT: Weapons folder name in ServerStorage
local WEAPONS_FOLDER_NAME: string = "Weapons" -- Folder in ServerStorage for weapon tools
-- EDIT: Enemy models folder name in ServerStorage
local ENEMY_MODELS_FOLDER_NAME: string = "EnemyModels" -- Optional folder in ServerStorage for custom enemy models
-- EDIT: Tag for enemy spawn parts
local TAG_ENEMY_SPAWN: string = "EnemySpawn" -- Tag applied to each of the six enemy spawn parts
-- EDIT: Tag for enemy models
local TAG_ENEMY: string = "Enemy" -- Tag applied to every enemy model
-- EDIT: Attribute name for enemy ID
local ATTR_ENEMY_ID: string = "EnemyId" -- Attribute on enemy models storing their entry ID
-- EDIT: Workspace attribute for current wave number
local ATTR_WAVE: string = "Wave" -- Workspace attribute: current wave number (0 before first wave)
-- EDIT: Workspace attribute for enemies remaining
local ATTR_ENEMIES_LEFT: string = "EnemiesLeft" -- Workspace attribute: number of enemies left in current wave
-- EDIT: Workspace attribute for game state
local ATTR_STATE: string = "State" -- Workspace attribute: current game state
-- EDIT: Game state - waiting for players
local STATE_WAITING: string = "Waiting" -- State before first wave starts
-- EDIT: Game state - wave in progress
local STATE_IN_WAVE: string = "InWave" -- State during active wave
-- EDIT: Game state - pause between waves
local STATE_INTERMISSION: string = "Intermission" -- State between waves
-- EDIT: Game state - players won
local STATE_WON: string = "Won" -- State when all waves cleared
-- EDIT: Game state - players lost
local STATE_LOST: string = "Lost" -- State when all players dead
-- EDIT: HUD ScreenGui name
local WAVE_HUD_NAME: string = "WaveHud" -- ScreenGui in StarterGui for wave display
-- EDIT: Wave label name
local WAVE_LABEL_NAME: string = "WaveLabel" -- TextLabel inside WaveHud showing current wave
-- EDIT: Enemies label name
local ENEMIES_LABEL_NAME: string = "EnemiesLabel" -- TextLabel inside WaveHud showing enemies remaining
-- EDIT: Status label name
local STATUS_LABEL_NAME: string = "StatusLabel" -- TextLabel inside WaveHud showing game status
-- EDIT: Leaderstats kills stat name
local STAT_KILLS: string = "Kills" -- Leaderstats value tracking player kills
return {
	ARENA_NAME = ARENA_NAME,
	PLAYER_SPAWN_NAME = PLAYER_SPAWN_NAME,
	ENEMY_SPAWNS_NAME = ENEMY_SPAWNS_NAME,
	ENEMIES_FOLDER_NAME = ENEMIES_FOLDER_NAME,
	WEAPONS_FOLDER_NAME = WEAPONS_FOLDER_NAME,
	ENEMY_MODELS_FOLDER_NAME = ENEMY_MODELS_FOLDER_NAME,
	TAG_ENEMY_SPAWN = TAG_ENEMY_SPAWN,
	TAG_ENEMY = TAG_ENEMY,
	ATTR_ENEMY_ID = ATTR_ENEMY_ID,
	ATTR_WAVE = ATTR_WAVE,
	ATTR_ENEMIES_LEFT = ATTR_ENEMIES_LEFT,
	ATTR_STATE = ATTR_STATE,
	STATE_WAITING = STATE_WAITING,
	STATE_IN_WAVE = STATE_IN_WAVE,
	STATE_INTERMISSION = STATE_INTERMISSION,
	STATE_WON = STATE_WON,
	STATE_LOST = STATE_LOST,
	WAVE_HUD_NAME = WAVE_HUD_NAME,
	WAVE_LABEL_NAME = WAVE_LABEL_NAME,
	ENEMIES_LABEL_NAME = ENEMIES_LABEL_NAME,
	STATUS_LABEL_NAME = STATUS_LABEL_NAME,
	STAT_KILLS = STAT_KILLS,
}
