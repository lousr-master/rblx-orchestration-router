--!strict
--[[
FILE: src/shared/Config/Match.luau
OWNER TASK: config-large
KIND: values
PURPOSE: Provide three Config modules (Match, Remotes, Progress) with exact shared names, attribute strings, and rate values required by the config-large slice, enabling the match flow, remote validation, and player progression saving.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit individual values in each file; all editable fields are marked with -- EDIT: comments describing meaning, unit, and normal range.
HOW TO ADD: Add new fields to the appropriate Config file or extend the existing tables; the init.luau merger will automatically incorporate them.
]]
-- EDIT: Lobby model name in Workspace
local LOBBY_NAME: string = "Lobby" -- The lobby model in Workspace
-- EDIT: Player spawn location name inside lobby
local LOBBY_SPAWN_NAME: string = "LobbySpawn" -- SpawnLocation inside Lobby
-- EDIT: Folder name in Workspace containing arena models
local ARENAS_FOLDER_NAME: string = "Arenas" -- Folder in Workspace with arena models
-- EDIT: Default mode id string
local DEFAULT_MODE: string = "Normal" -- The default mode id
-- EDIT: Default arena id string
local DEFAULT_ARENA: string = "Arena" -- The default arena id
-- EDIT: Spacing between arena models (studies)
local ARENA_SPACING: number = 400 -- Studs between arena models
-- EDIT: Attribute name for match state
local ATTR_MATCH_STATE: string = "MatchState" -- Workspace attribute for match state
-- EDIT: Attribute name for mode id
local ATTR_MODE_ID: string = "ModeId" -- Player attribute for selected mode
-- EDIT: Attribute name for arena id
local ATTR_ARENA_ID: string = "ArenaId" -- Player attribute for selected arena
-- EDIT: Attribute name for total waves
local ATTR_WAVE_TOTAL: string = "WaveTotal" -- Workspace attribute: total waves of mode
-- EDIT: Attribute name for ready state
local ATTR_READY: string = "Ready" -- Player attribute: ready boolean
-- EDIT: Attribute name for vote mode
local ATTR_VOTE_MODE: string = "VoteMode" -- Player attribute: voted mode id
-- EDIT: Attribute name for vote arena
local ATTR_VOTE_ARENA: string = "VoteArena" -- Player attribute: voted arena id
-- EDIT: Lobby match state string
local MATCH_LOBBY: string = "Lobby" -- Match state string for lobby
-- EDIT: Lobby match state string
local MATCH_STARTING: string = "Starting" -- Match state string for starting countdown
-- EDIT: Lobby match state string
local MATCH_ROUND: string = "Round" -- Match state string for round
-- EDIT: Lobby match state string
local MATCH_RESULTS: string = "Results" -- Match state string for results
-- EDIT: Seconds for countdown before round starts
local START_COUNTDOWN_SECONDS: number = 5 -- Countdown duration
-- EDIT: Seconds to display results screen
local RESULTS_SECONDS: number = 6 -- Results display duration
-- EDIT: Seconds before lobby autostart if at least one player ready
local LOBBY_AUTOSTART_SECONDS: number = 60 -- Autostart timeout

return {
	LOBBY_NAME = LOBBY_NAME,
	LOBBY_SPAWN_NAME = LOBBY_SPAWN_NAME,
	ARENAS_FOLDER_NAME = ARENAS_FOLDER_NAME,
	DEFAULT_MODE = DEFAULT_MODE,
	DEFAULT_ARENA = DEFAULT_ARENA,
	ARENA_SPACING = ARENA_SPACING,
	ATTR_MATCH_STATE = ATTR_MATCH_STATE,
	ATTR_MODE_ID = ATTR_MODE_ID,
	ATTR_ARENA_ID = ATTR_ARENA_ID,
	ATTR_WAVE_TOTAL = ATTR_WAVE_TOTAL,
	ATTR_READY = ATTR_READY,
	ATTR_VOTE_MODE = ATTR_VOTE_MODE,
	ATTR_VOTE_ARENA = ATTR_VOTE_ARENA,
	MATCH_LOBBY = MATCH_LOBBY,
	MATCH_STARTING = MATCH_STARTING,
	MATCH_ROUND = MATCH_ROUND,
	MATCH_RESULTS = MATCH_RESULTS,
	START_COUNTDOWN_SECONDS = START_COUNTDOWN_SECONDS,
	RESULTS_SECONDS = RESULTS_SECONDS,
	LOBBY_AUTOSTART_SECONDS = LOBBY_AUTOSTART_SECONDS,
}
