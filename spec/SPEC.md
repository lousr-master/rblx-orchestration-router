# SPEC (large version)

## Goal
Wave Survival Arena, large version, built as a TEMPLATE: a co-op game that works, looks good enough, and that a person can change easily. Players meet in a lobby, vote for a mode and an arena, press Ready, play a round of waves, see the results, and return to the lobby. Coins, experience, level and upgrades are saved. Everything that a person may want to change is a value, a catalog entry or a variant. All numbers in this file are defaults.

## Match flow
- Lobby: players spawn in the lobby, vote for a mode and an arena, and press Ready. The round starts when every player is ready, or after the autostart time when at least one player is ready. The shop is open in the lobby only (phase 3).
- Starting: a short countdown. Then the characters move to the arena spawn. The winning vote picks the mode and the arena; a tie goes to the first entry in catalog order.
- Round: waves, as in the current game. Enemies spawn at the arena's enemy spawn parts, in turn. Players that are dead come back at the start of the next wave. Players that are alive are not reloaded. If every player is dead during a wave, the round is lost and the remaining enemies are removed. After a cleared wave there is a short pause, then the next wave. After the last wave the round is won.
- Results: the result text (won or lost), the kills, and the coins earned, for a few seconds. Then everyone returns to the lobby, healed, with Ready cleared.
- A player that joins during a round waits in the lobby for the next round.

## Content (catalogs, one file per entry)
- Modes. Normal (default; the three waves of the current game, then more in phase 2, ends with the final boss), Hard (more health, speed and damage; more coins), Endless (no end; the last wave repeats and each repeat is harder; the round ends when every player is dead).
- Arenas. Two to start: Arena (default; the current look) and one more (phase 2). An arena entry sets size, colors, number of enemy spawns and props.
- Enemies. Chaser and Shooter stay. Add Brute (slow, strong, charges), Swarmer (fast, weak, comes in large groups), Bomber (runs at a player and explodes), Healer (stays back and heals enemies). Boss enemies: a final boss with phases (at health thresholds it gets a new attack and calls helpers) and a mini-boss (the same variant with one phase).
- Weapons. Sword and Whirl stay. Sword (a quick slash; it hits every living enemy that the blade touches while it swings; damage 25; cooldown 0.5 s) and Whirl (the weapon spins once around the player, clockwise seen from above; it hits every living enemy it touches). Add Bow (shoots an arrow), Hammer (a slow overhead swing; the head hits what it touches, and when the head hits the ground a slam hurts every enemy in a radius larger than the head; an enemy under the head takes both), Staff (shoots a slow magic orb that goes through enemies). A weapon entry has the level at which it unlocks. Every weapon has a model of at least 5 welded parts, a swing animation made in code, and a swoosh that follows the hit part. All players see the animation. A hit counts at the moment the weapon touches the enemy. A swing can hit an enemy again on a later pass.
- Items. Dropped by enemies with a chance, picked up by touch. Health pack, Speed boost, Damage boost, Coin pile.
- Upgrades. A list of upgrades (Damage, Health, Speed, Coin gain), each with levels and a cost per level.

## Progression and shop
Experience comes from kills. Coins come from kills and cleared waves, multiplied by the mode. A level formula in values sets the experience needed for each level. The level unlocks weapons. Upgrades are bought with coins in the lobby only. The server checks cost, level and match state for every buy, and rejects it during a round.

## Saved data
Coins, experience, level and upgrade levels are saved with a DataStore. A value turns saving on or off. Tests use a fake store, never the real one.

## Look and feel (phase 4)
Tweens and effect parts only. Enemy spawn pop-in and death fade, floating damage numbers, a wave banner, a boss health bar, panels that slide in and out, the hit flash and the hitmarker (they exist), arena lighting and props from the arena entry. Weapon swing, swoosh, slam ring and projectiles are made by the server in phases 1 and 2. Sounds play from values: each sound is an asset ID string, and an empty string means silent.

## Client and server
The server owns every game value. The client displays and sends requests through five remotes (the contract lists them). The server checks every request: payload type, match state, and rate. Everything else is shown through attributes on Workspace and on players.

## Physical parts (built in Studio by the build script, so a person can edit them by hand)
The lobby, one model per arena, one Tool for each weapon (built from the weapon entry: several welded parts, not one block), and the HUD. The build script builds only what is missing. A flag rebuilds everything. Enemies have no Studio part; their look is built in code from the entry, or a model with the entry's id in the enemy models folder is used.

## Non-goals
No animation assets, no meshes (weapons use welded primitive parts and code-driven animation), no asset IDs except the sound IDs in values (empty by default). No loops that poll every frame: use task.wait of 0.1 s or more; the only exception is a per-frame loop while a swing or a projectile is active, which uses RunService.Heartbeat for that time only.

## Contact rule
Anything that hurts on contact (weapons, projectiles, slams) hurts when it touches. Chase enemies hurt a player within their reach distance, because they carry no weapon. Later enemies with weapons use the weapon system. No trading, chat or purchases with real money.

## Phases
1. Foundation: values, remotes, saved data, match flow, modes and arenas as catalogs with one entry each, lobby, rework of the wave service and the build script. Result: a player joins a lobby, readies, plays a round of the default mode and arena, and returns to the lobby.
2. Content: more modes, arenas, enemies, weapons, items, waves, bosses. Result: all content plays in all modes.
3. Systems: experience, coins, upgrades, shop, weapon unlocks, larger HUD, item drops. Result: a player earns, buys and keeps progress.
4. Look and feel: animation, effects, banners, boss bar, sounds, arena look. Result: the game looks and feels like a real game.
5. Integration: full-run tests for every mode, the template test, the guides. Result: the complete game passes.
