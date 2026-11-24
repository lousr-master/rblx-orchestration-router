# GAME_STATE: what the game contains now

Give this file to the planner with PLANNER.md. Update it after every feature (the planner sends a "GAME_STATE UPDATE").
Keep it short: names and interfaces only.

Source: spec/CONTRACT.md of repo commit ff45867 (Wave Survival). If the contract changed, update this file.

## Game
Wave Survival: co-op arena, waves of enemies, sword combat, win after the last wave, lose when all players die, then restart.
Known gaps (from the user and manual play): enemy and sword visuals need polish; Config.luau is minimal and is being enriched.

## Files (owner task in brackets)
- src/shared/Config.luau (wave-config): constants, exact field names in spec/CONTRACT.md
- src/shared/WaveMath.luau (wave-config): enemyCount(wave), enemyHealth(wave), enemySpeed(wave)
- studio/build/WorldBuild.luau (world-build): arena, spawns, sword, HUD; not synced
- src/server/WaveService.server.luau (wave-core): wave state machine, enemy creation
- src/server/CombatService.server.luau (weapon-combat): sword, hits, kills, leaderstats
- src/client/CombatFeedback.client.luau (weapon-combat): swing tween on client
- src/client/WaveHud.client.luau (wave-hud): reads Workspace attributes
- src/server/tests/: WorldTest, CoreTest, CombatTest, FullRunTest

## Shared names (all in Config)
- Workspace: Arena (Model), Arena.PlayerSpawn, Arena.EnemySpawns (Folder), Enemies (Folder)
- Tags: EnemySpawn (6 spawn parts), Enemy (each enemy Model)
- ServerStorage: Weapons.Sword (Tool)
- StarterGui: WaveHud (ScreenGui) with WaveLabel, EnemiesLabel, StatusLabel
- Per player: leaderstats.Kills
- Workspace attributes (written only by WaveService): ATTR_STATE, ATTR_WAVE, ATTR_ENEMIES_LEFT. States include Waiting, InWave, Won, Lost (exact strings: Config STATE_* fields).
- PipelineTestMode: set only by the test runner in Edit mode.

## Lifecycle rules
- WaveService loads the first character, then (test mode only, and only if CombatTest exists) waits up to 15 s for TestDone_CombatTest, then waits FIRST_WAVE_DELAY.
- Only FullRunTest may kill players or enemies of WaveService. It waits up to 60 s for TestDone_WorldTest, TestDone_CoreTest and TestDone_CombatTest.
- No RemoteEvents. The server owns game state through attributes.

## Test names
- WorldTest: world-has-arena, world-has-spawns, world-has-sword, world-has-hud
- CoreTest: wave-starts, enemy-count-matches, kill-updates-count, enemy-chases-player
- CombatTest: sword-given-on-spawn, sword-damages-enemy-in-range, sword-ignores-enemy-out-of-range, kill-adds-score
- FullRunTest: game-reaches-won, game-restarts, game-reaches-lost

## Catalogs and handlers
None yet. The next feature may add them (see PLANNER.md section 8).
