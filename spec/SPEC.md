# SPEC

## Goal
Wave Survival, built as a TEMPLATE: a small co-op arena game that works, and that a person can change easily. Players stand in an arena with a weapon. Enemies spawn in waves and attack the players. Players kill them. After the last wave is cleared the players win. If every player is dead during a wave the players lose. After a win or a loss the game restarts by itself. All numbers in this file are defaults, and they go into values or catalog entries.

## How it works for the player
- The game starts a few seconds after the first player has a character.
- Each wave says which enemies appear and how many. Enemies spawn at the six enemy spawn parts, in turn.
- Players do not respawn during a wave. All characters are loaded at the start of every wave, also for players that joined late. If every player is dead during a wave, the game is lost and the remaining enemies are removed.
- A short pause after a cleared wave, then the next wave. After the last wave the state is Won.
- A few seconds after Won or Lost the game resets and starts again.
- Every player gets the starting weapons (a list in values; default Sword and Whirl) on every spawn, and picks one with the hotbar. The server decides every hit. A kill gives the attacker +1 on the leaderstats value Kills.
- The HUD shows the wave, the enemies left and the status.

## Content (catalogs, one file per entry)
- Enemies. Defaults: Chaser (walks to the nearest living player and hits it in reach; health 50, speed 10, damage 10, reach 5, cooldown 1 s) and Shooter (stands still and shoots projectiles at the nearest living player in range).
- Weapons. Defaults: Sword (hits all living enemies within 8 studs that are in front of the player; damage 25; cooldown 0.5 s) and Whirl (hits all living enemies within range, in any direction).
- Waves. Defaults: three waves. Wave 1: 3 Chasers. Wave 2: 5 Chasers, health x1.2, speed x1.1. Wave 3: 5 Chasers and 2 Shooters, health x1.4, speed x1.2.

## Things that can vary (variants, one file per variant)
- Enemy behavior: Chase (used by Chaser), Shoot (used by Shooter).
- Weapon hit style: FrontArc (used by Sword), Spin (used by Whirl).

## Values (the Config folder)
Gameplay numbers: the first wave delay (2 s), the pause between waves (3 s), the restart delay (4 s), and which weapons players start with (Sword and Whirl). Names of instances, tags, attributes and states are values too.

## Physical parts (built in Studio, so a person can edit them there by hand)
The arena (floor, four walls, player spawn, six enemy spawn parts), one Tool for each weapon, and the HUD. The build script builds only what is missing. Deleting a part and running the script again rebuilds it. A flag rebuilds everything.
Enemies have no Studio part. Their default look is built in code from the style fields of the entry. If a model with the entry's id is in the enemy models folder, it is used instead.

## Client and server
The server owns every game value. The client only displays. No RemoteEvents and no RemoteFunctions: the server shows the game state as attributes on Workspace, and the HUD reads them.

## Non-goals
No DataStore, sounds, animations, shop or RemoteEvents. No meshes and no asset IDs. No loops that poll every frame: use task.wait of 0.1 s or more.
