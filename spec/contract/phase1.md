# CONTRACT, phase 1 slice (Foundation)
Adds to the base contract. Names and interfaces only. A name that is not in the base contract or in this slice is chosen once by the foundation task that needs it, and stays fixed.

## Folders and requires (new)
- src/server/Modules/*.luau -> ModuleScripts in ServerScriptService.Server.Modules.
- Exact forms:
```
local ServerScriptService = game:GetService("ServerScriptService")
local Modules = ServerScriptService:WaitForChild("Server"):WaitForChild("Modules")
local Remotes = require(Modules:WaitForChild("Remotes"))
local PlayerData = require(Modules:WaitForChild("PlayerData"))
local ModeCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Modes"))
local ArenaCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Arenas"))
```

## Modules (new)
| Module | Path | Role |
|---|---|---|
| ConfigMatch | src/shared/Config/Match.luau | Match, lobby and arena names and values |
| ConfigRemotes | src/shared/Config/Remotes.luau | Remote names and the rate value |
| ConfigProgress | src/shared/Config/Progress.luau | Player data names and save values |
| ModeCatalog | src/shared/Catalog/Modes/init.luau | Loader and validator |
| Normal | src/shared/Catalog/Modes/Normal.luau | Mode entry |
| ArenaCatalog | src/shared/Catalog/Arenas/init.luau | Loader and validator |
| Arena | src/shared/Catalog/Arenas/Arena.luau | Arena entry |
| Remotes | src/server/Modules/Remotes.luau | Remote events with checks |
| PlayerData | src/server/Modules/PlayerData.luau | Profile, save, load |
| MatchService | src/server/MatchService.server.luau | Script. Lobby, countdown, round, results |
| LobbyUi | src/client/LobbyUi.client.luau | LocalScript. Ready button and votes |
Reworked, same path: WaveService.server.luau, WorldBuild.luau, WaveHud.client.luau.

## Config names (exact; the task config-large defines every one; other tasks only read them)
- Match file: LOBBY_NAME, LOBBY_SPAWN_NAME, ARENAS_FOLDER_NAME, DEFAULT_MODE, DEFAULT_ARENA, ARENA_SPACING, ATTR_MATCH_STATE, ATTR_MODE_ID, ATTR_ARENA_ID, ATTR_WAVE_TOTAL, ATTR_READY, ATTR_VOTE_MODE, ATTR_VOTE_ARENA, MATCH_LOBBY, MATCH_STARTING, MATCH_ROUND, MATCH_RESULTS, START_COUNTDOWN_SECONDS, RESULTS_SECONDS, LOBBY_AUTOSTART_SECONDS
- Remotes file: REMOTES_FOLDER_NAME, REMOTE_READY, REMOTE_SELECT_MODE, REMOTE_SELECT_ARENA, REMOTE_BUY_UPGRADE, REMOTE_NOTIFY, REMOTE_MIN_INTERVAL
- Progress file: ATTR_COINS, ATTR_XP, ATTR_LEVEL, DATASTORE_NAME, SAVE_ENABLED, AUTOSAVE_SECONDS, START_COINS

## Match state (Workspace attributes, written only by MatchService)
MatchState: Lobby, Starting, Round, Results. ModeId and ArenaId (strings, the winning vote). Player attributes written by MatchService: Ready (boolean), VoteMode and VoteArena (strings). MatchService also sets each player's RespawnLocation: LobbySpawn in the lobby, the arena's PlayerSpawn (a SpawnLocation) during the round.
Workspace attribute WaveTotal (number, written only by WaveService): number of waves of the mode; 0 for an endless mode.

## Flow
1. Lobby. Characters are loaded at LobbySpawn. The round starts when every player has Ready and there is at least one player, or after LOBBY_AUTOSTART_SECONDS when at least one player has Ready.
2. Starting. Countdown of START_COUNTDOWN_SECONDS. Votes decide ModeId and ArenaId; a tie goes to the first entry in catalog order; no vote means the default. Living characters are moved to the arena PlayerSpawn. MatchState becomes Round.
3. Round. WaveService runs the waves of the mode in the chosen arena. At the start of each wave, WaveService loads players that have no living character; living players are not reloaded. Players that join during the round stay in the lobby.
4. Results. WaveService sets State to Won or Lost and waits. MatchService sets MatchState to Results for RESULTS_SECONDS, then moves everyone to the lobby, heals them, clears Ready, and sets MatchState to Lobby. WaveService then resets: Wave 0, EnemiesLeft 0, State Waiting, enemies removed. WaveService never restarts a round by itself.
5. Test mode (PipelineTestMode): the lobby and the countdown are skipped. MatchService starts a round with DEFAULT_MODE and DEFAULT_ARENA as soon as one player has a living character, and starts the next round by itself after Results.

## Entry fields (new)
- Mode entry: id, displayName, healthMultiplier, speedMultiplier, damageMultiplier, coinMultiplier, waveIds (list of wave entry ids, in order), endless (boolean), endlessGrowth (number, 0 or above; each repeat of the last wave adds this to all multipliers).
- Arena entry: id, displayName, sizeX, sizeZ, wallHeight, floorColor, wallColor, enemySpawnCount (whole number, 1 to 12), props (a list; empty now).

## Where things are built
Lobby: a Model named Config.LOBBY_NAME in Workspace with a SpawnLocation named Config.LOBBY_SPAWN_NAME. Arenas: a Folder named Config.ARENAS_FOLDER_NAME in Workspace. Inside it, one Model for each arena entry, named by the entry id, at x = (index) * Config.ARENA_SPACING. Each arena Model has a SpawnLocation named Config.PLAYER_SPAWN_NAME, a Folder named Config.ENEMY_SPAWNS_NAME with enemySpawnCount parts tagged Config.TAG_ENEMY_SPAWN, a floor and four walls. Any code or test that needs the arena of the round reads Workspace attribute ArenaId and takes the Model with that name from the arenas folder.

## Interfaces
- Remotes.init(): creates the folder Config.REMOTES_FOLDER_NAME in ReplicatedStorage with one RemoteEvent for each REMOTE_* name. Safe to call twice.
- Remotes.on(name, validate, handler): connects the remote. The call is ignored if validate(payload) is not true or if the same player used the same remote less than Config.REMOTE_MIN_INTERVAL seconds ago. The handler runs in pcall.
- Remotes.dispatch(player, name, payload): the function that OnServerEvent calls. Tests call it directly.
- Remotes.notify(player, text): fires REMOTE_NOTIFY to one player.
- PlayerData.get(player): a copy of the profile {coins, xp, level, upgrades}. PlayerData.addCoins(player, n), addXp(player, n), setUpgradeLevel(player, id, level), save(player), setStore(store). A store has get(key) and set(key, value). The module mirrors coins, xp and level to the player attributes. Load runs on PlayerAdded; save runs on PlayerRemoving, every AUTOSAVE_SECONDS and on BindToClose. If SAVE_ENABLED is false, or in test mode, a memory store is used. The module never errors on a store failure.

## Remotes (all five are created now; only the first three have handlers in phase 1)
| Remote | Direction | Payload | Server checks |
|---|---|---|---|
| Ready | client to server | boolean | MatchState is Lobby |
| SelectMode | client to server | string, a mode id | MatchState is Lobby; the id exists in ModeCatalog |
| SelectArena | client to server | string, an arena id | MatchState is Lobby; the id exists in ArenaCatalog |
| BuyUpgrade | client to server | string, an upgrade id | handler comes in phase 3 |
| Notify | server to client | string | none |

## Tests per script (new)
- RemotesTest: remotes-exist, remote-ignores-bad-payload
- PlayerDataTest: player-data-defaults, player-data-fake-store-roundtrip
- MatchTest: match-reaches-round, modes-valid, arenas-valid, match-uses-default-ids
- WorldTest (reworked): world-has-lobby, world-has-arenas, world-has-spawns, world-has-weapon-tools, world-has-hud
- CoreTest (reworked): wave-starts, enemy-count-matches, kill-updates-count, enemy-chases-player
- LobbyUi, WaveHud: no test script. Manual check.
