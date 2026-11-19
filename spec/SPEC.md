# SPEC

Written by the planner. Workers read this on every task.

## Goal
Wave Survival, a co-op arena game with clean visuals, readable enemies, visible HUD, and clear combat feedback. Players stand in a lit stone arena with a multi-part sword. Enemies spawn in waves with overhead health bars and chase players. Players slash them with the sword (swing motion + hit flash). After the last wave is cleared the players win. If every player is dead during a wave the players lose. After a win or loss the game restarts.

## Parts of the game
- World (built in Studio by WorldBuild): styled stone/concrete arena with corner pillars, flush spawn pad, lighting, 6 enemy spawn parts, a multi-part Sword tool in ServerStorage, and a styled top-center HUD in StarterGui.
- Wave logic (server): state machine, readable colored enemy models with overhead health bars, chase + attack cooldown, player respawn.
- Combat (server + client feedback): gives the sword, server hit validation, enemy hit-flash + spark feedback, kill counter, and client sword swing tween on activation.
- HUD (client): updates the visible top-center HUD from Workspace attributes.
- Tests: gated by Workspace attribute `PipelineTestMode` so tests never run during manual Play.

## Game rules
- The game starts FIRST_WAVE_DELAY seconds after the first player has a character.
- Wave N has WaveMath.enemyCount(N) enemies spread in turn over the 6 EnemySpawn parts. There are TOTAL_WAVES waves.
- When all enemies of a wave are dead: if N < TOTAL_WAVES, INTERMISSION_SECONDS later wave N+1 starts; if N == TOTAL_WAVES state becomes Won.
- Players do not respawn during a wave. All characters load at the start of each wave (and late joiners load immediately when state is not InWave). If every player is dead while InWave, state becomes Lost and remaining enemies are removed.
- RESTART_SECONDS after Won or Lost the game resets: remaining enemies removed, Wave 0, state Waiting, characters loaded, then restarts after FIRST_WAVE_DELAY.
- Enemies walk to the nearest living player. A living player within ENEMY_REACH studs takes ENEMY_DAMAGE at most once per ENEMY_ATTACK_COOLDOWN seconds per enemy.
- The sword hits all living enemies within SWORD_RANGE studs in front of the player at most once per SWORD_COOLDOWN seconds per player. Server decides. A kill adds +1 to leaderstats Config.KILL_STAT_NAME.

## Client / server split
- Server owns game state via Workspace attributes; client only displays HUD and sword swing visuals. No RemoteEvents or RemoteFunctions.
- Tool.Activated fires on both server (hit check) and client (swing feedback).

## Non-goals and constraints
- No DataStore, no external sound/mesh/image asset IDs, no shop, no RemoteEvents.
- All visuals are built procedurally with parts, materials, colors, lighting, UI strokes, and Tweens.
- No per-frame polling loops; use task.wait(>= 0.1) or events.
- Test scripts live in src/server/tests/ and run only when Workspace:GetAttribute("PipelineTestMode") is true.