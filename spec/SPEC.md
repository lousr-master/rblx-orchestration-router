# SPEC

Written by the planner. Workers read this on every task.

## Goal
Wave Survival, a small co-op arena game. Players stand in an arena with a sword. Enemies spawn in waves and
chase the players. Players kill them with the sword. After the last wave is cleared the players win. If every
player is dead during a wave the players lose. After a win or a loss the game restarts by itself.

## Parts of the game
- World (built in Studio, not by Rojo): an arena with floor and walls, a player spawn, six enemy spawn parts,
  a Sword tool in ServerStorage, and a HUD ScreenGui in StarterGui. A build script creates it (see CONTRACT).
- Wave logic (server): the state machine, enemy creation and enemy behaviour, player respawn.
- Combat (server): gives the sword, checks every hit on the server, counts kills.
- HUD (client): shows wave, enemies left and status. It only reads Workspace attributes.
- Tests: test scripts under src/server/tests/ print PIPELINE_ marker lines (see CONTRACT).

## Game rules
- The game starts FIRST_WAVE_DELAY seconds after the first player has a character.
- Wave N has WaveMath.enemyCount(N) enemies. Enemies spawn at the EnemySpawn parts, spread in turn over all
  spawn parts. There are TOTAL_WAVES waves.
- When all enemies of a wave are dead: if N < TOTAL_WAVES, INTERMISSION_SECONDS later wave N+1 starts;
  if N == TOTAL_WAVES the state becomes Won.
- Players do not respawn during a wave. All characters are loaded at the start of every wave (also players that
  joined late). If every player in the game is dead while the state is InWave, the state becomes Lost and the
  remaining enemies are removed.
- RESTART_SECONDS after Won or Lost the game resets: remaining enemies removed, Wave 0, state Waiting, then
  it starts again like a new game (first wave after FIRST_WAVE_DELAY).
- Enemies walk to the nearest living player. A living player inside ENEMY_REACH studs of an enemy takes
  ENEMY_DAMAGE, at most once per ENEMY_ATTACK_COOLDOWN seconds per enemy.
- The sword hits all living enemies within SWORD_RANGE studs that are in front of the player, at most once per
  SWORD_COOLDOWN seconds per player. The server decides. A kill gives the attacker +1 on the leaderstats
  value Config.KILL_STAT_NAME.

## Client / server split
- The server owns every game value. The client only displays. No RemoteEvents, no RemoteFunctions: the server
  publishes the game state as attributes on Workspace and the HUD reads them.
- Tool.Activated is handled on the server (it fires on the server when a player uses the tool).

## Non-goals and constraints
- No DataStore, no sounds, no animations, no shop, no RemoteEvents.
- Enemies are plain Humanoid models built in code, no meshes or assets.
- No loops that poll every frame; use task.wait with intervals of 0.1 seconds or more.
- Test scripts live under src/server/tests/ and are removed from the published game.
