# CONTRACT
Names and interfaces only. A name that is not listed here is chosen once by the foundation task that needs it, and stays fixed.

## Folders (Rojo, default.project.json)
- src/shared -> ReplicatedStorage.Shared (modules). A folder with init.luau becomes one module; the other files in it are its children.
- src/server/*.server.luau -> Scripts. src/server/tests/*.server.luau -> test scripts. src/client/*.client.luau -> LocalScripts.
- studio/build/*.luau -> not synced. Build scripts, run in Studio Edit mode.

## How to require (exact; Rojo makes a folder that has init.luau into one module with that folder's name)
```
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local EnemyCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Enemies"))
local WeaponCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Weapons"))
local WaveCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Waves"))
local Variants = require(Shared:WaitForChild("Variants"))
local WeaponVariants = require(Shared:WaitForChild("WeaponVariants"))
local SwingPose = require(Shared:WaitForChild("SwingPose"))
local WeaponRig = require(Shared:WaitForChild("WeaponRig"))
local EnemyFactory = require(Shared:WaitForChild("EnemyFactory"))
```
Use these forms. Never write a path with slashes in WaitForChild. Never require an entry or a Config file directly; use the loader or the index.

## Modules
| Module | Path | Role |
|---|---|---|
| Config | src/shared/Config/init.luau | Index. Merges the Config files. Read as Config.NAME. |
| ConfigShared | src/shared/Config/Shared.luau | Shared names and state strings |
| ConfigWave | src/shared/Config/Wave.luau | Wave timing values |
| ConfigCombat | src/shared/Config/Combat.luau | Combat values, STARTING_WEAPONS (a list of weapon entry ids) |
| EnemyCatalog | src/shared/Catalog/Enemies/init.luau | Loader and validator |
| Chaser | src/shared/Catalog/Enemies/Chaser.luau | Enemy entry |
| Shooter | src/shared/Catalog/Enemies/Shooter.luau | Enemy entry |
| WeaponCatalog | src/shared/Catalog/Weapons/init.luau | Loader and validator |
| Sword | src/shared/Catalog/Weapons/Sword.luau | Weapon entry |
| Whirl | src/shared/Catalog/Weapons/Whirl.luau | Weapon entry |
| WaveCatalog | src/shared/Catalog/Waves/init.luau | Loader and validator |
| Wave1 | src/shared/Catalog/Waves/Wave1.luau | Wave entry |
| Wave2 | src/shared/Catalog/Waves/Wave2.luau | Wave entry |
| Wave3 | src/shared/Catalog/Waves/Wave3.luau | Wave entry |
| Variants | src/shared/Variants/init.luau | Registry. Variants.get(id) finds a variant by file name. |
| WeaponVariants | src/shared/WeaponVariants/init.luau | Registry. WeaponVariants.get(id) finds a weapon variant by file name. |
| Sweep | src/shared/WeaponVariants/Sweep.luau | Weapon attack: swing, optional slam |
| SwingPose | src/shared/SwingPose.luau | Pure functions on a weapon entry: pose, shoulder, hit boxes, reach, validate |
| WeaponRig | src/shared/WeaponRig.luau | Moves a held weapon by a weld during a swing |
| Chase | src/shared/Variants/Chase.luau | Enemy behavior (used by Chaser) |
| Shoot | src/shared/Variants/Shoot.luau | Enemy behavior (used by Shooter) |
| EnemyFactory | src/shared/EnemyFactory.luau | EnemyFactory.create(entry, wave): Model |
| CombatFeedback | src/client/CombatFeedback.client.luau | LocalScript. Shows the hit flash and the hitmarker. |

## Catalog interface (all three loaders)
get(id) returns the entry or nil. all() returns a list in a fixed order (waves: by wave order). WaveCatalog also has count(). A bad entry prints one message with file and field and is skipped; the others still load.

## Direction conventions (weapons)
- A pose is relative to the character HumanoidRootPart. Forward is -Z. Right is +X.
- A weapon model points along the Handle -Z axis at rotation (0,0,0). Model the blade along -Z.
- A rotation about Y with a negative angle turns clockwise seen from above.
- Rotations are in degrees in the entries.

## Entry fields (names)
- Enemy entry: id, variant (a Variants id), health, speed, style (size, colors), params (numbers used by its variant: reach, damage, cooldown; for Shoot also range, projectile speed, projectile damage, lifetime).
- Weapon entry: id, toolName (a Tool in ServerStorage.Weapons), variant (a weapon variant id), damage, range, cooldown, unlockLevel, params.
  - look: parts (each part has shape 'Block', 'Cylinder', 'Ball' or 'Wedge', size {x,y,z}, offset {x,y,z} from the Handle, rotation {x,y,z}, color, material, and an optional hit boolean, default false; part 1 is the Handle), grip {offset {x,y,z}, rotation {x,y,z}} (the idle grip when the tool is held), trail for Sweep (baseOffset, tipOffset on the edges of the hit part, color; required for Sweep), projectile for Projectile (shape, size, color, material, optional trail; required for Projectile).
  - swing: duration (seconds, above 0 and at most cooldown), keyframes (a list of {t, pose {offset, rotation}, optional shoulder {x,y,z}}; t rises from 0 to 1; pose is the Handle relative to the character root; shoulder is a rotation added to the right shoulder joint for looks only; values between keyframes use CFrame:Lerp; two keyframes in a row differ by at most 120 degrees of rotation), and fireT for Projectile (0 to 1).
  - range: for Sweep it is a display value only; for Projectile it is the maximum travel distance.
  - params for Sweep: slamRadius (studs; a slam happens only if it is set), slamDamage (default entry.damage). For Projectile: speed (studs per second), radius (hit radius), pierce (whole number: how many enemies it passes through; 0 stops at the first), muzzleOffset {x,y,z} (from the root, default 0,1,-2).
  Loaders ignore fields they do not know. The weapon loader skips a bad entry with one message (file and field) and calls the variant validate.
- Wave entry: id, order, groups (list of enemy id and count), healthMultiplier, speedMultiplier.

## Variant interfaces
- Weapon variant: activate(owner, character, tool, entry, onHit, targets) and validate(entry): (boolean, string?). Both variants export both.
- The weapon variants are Sweep (a swing with an optional ground slam; Sword, Whirl, Hammer) and Projectile (a shot; Bow, Staff), in src/shared/WeaponVariants/.
- owner is a Player, or later an enemy Model. A variant never calls the Players service for the owner. targets is 'Enemies' (the models tagged Config.TAG_ENEMY) or 'Players' (the characters of the Players service, for later enemy weapons); the list is read again at each step and only living models are hit. onHit(model, baseDamage) is called each time a hit is allowed; CombatService owns the final damage and a variant never changes health. activate returns at once and runs the swing in task.spawn.
- Sweep: WeaponRig.begin; each Heartbeat until duration has passed set t = elapsed / duration, call rig:setT(t), and test the padded hit boxes (size + 2 x Config.SWING_HIT_PADDING on every axis, CFrame = root CFrame x SwingPose.at(entry, tt) x part localCFrame) at the pose of t and at 3 poses between the last t and this t with workspace:GetPartBoundsInBox over the target models, so a fast swing does not skip a target; a target may be hit again after Config.SWING_REHIT_SECONDS, kept per swing. Slam, only when params.slamRadius is set: on the first contact of a padded box with a world part that is Anchored, CanCollide true, and not a target model, a character, the swinging tool, or a part in the Projectile or WeaponFx folder, every living target with a part within params.slamRadius of the hit box centre takes onHit(model, params.slamDamage or entry.damage) once, and a thin Neon Cylinder ring (height 0.3, diameter 2 x slamRadius, flat, Transparency 0.4, Anchored, CanCollide false, CanTouch false, colour Config.SLAM_RING_COLOR) shows in the WeaponFx folder and is removed after Config.SLAM_RING_SECONDS; the swing then runs to its end and never slams twice. rig:finish at the end.
- Projectile: WeaponRig.begin, then run the pose for duration. At t = swing.fireT create one Part from look.projectile at root x muzzleOffset facing the flat look direction of the root (CanCollide false, CanTouch false, tagged Config.TAG_PROJECTILE, in the Projectiles folder, moved by a LinearVelocity with RelativeTo World and SetNetworkOwner(nil), with a Trail when look.projectile.trail is true). Each Heartbeat Spherecast from the last position to the new one with params.radius against the target models so it does not tunnel; hit each target once per projectile; destroy the part when more than params.pierce targets were hit or when entry.range is reached.
- SwingPose (pure, no world changes): at(entry, t): CFrame (clamped 0 to 1); shoulder(entry, t): Vector3?; hitBoxes(entry): {{size: Vector3, localCFrame: CFrame}} (hit parts relative to the Handle, no padding); reach(entry): number (the largest distance from the root to the far edge of any hit part, sampled at 24 steps, no padding; tests use it); validate(entry): (boolean, string?) checking at least 2 keyframes, t starting at 0 and ending at 1 and rising, no step above 120 degrees, duration above 0 and at most cooldown, valid fields on every part, and the part count between Config.WEAPON_MIN_PARTS and Config.WEAPON_MAX_PARTS.
- WeaponRig (server use only; never require it from a client script; it must not assume the owner is a Player and makes no Players service calls). begin(character, tool, entry): rig? returns nil when the root, the Handle or the Humanoid is missing; otherwise it creates a Weld named SwingWeld (Part0 = root, Part1 = Handle, C0 = pose at t 0), sets the character RightGrip joint Enabled false (found with FindFirstChild('RightGrip', true)), enables the Trail named Config.WEAPON_TRAIL_NAME on the Handle, and keeps the original C0 of the right shoulder joint (R15 RightUpperArm.RightShoulder, R6 Torso['Right Shoulder']) when it exists. rig:setT(t) sets the weld C0 to SwingPose.at(entry, t) and the shoulder C0 to the original C0 times the shoulder rotation. rig:finish() destroys the weld, sets RightGrip Enabled true, disables the Trail and restores the shoulder C0; it is safe to call twice, and begin also connects it to the tool being unequipped, the Humanoid dying and the character leaving, so a swing never leaves the weapon stuck.
- Enemy variant: step(enemy: Model, entry, players: {Player}, dt: number). WaveService calls it for every living enemy every 0.2 s, from one loop.

## Names shared by several scripts (all defined in Config; exact strings)
Arena (Model in Workspace), PlayerSpawn (SpawnLocation in Arena), EnemySpawns (Folder in Arena, six parts tagged EnemySpawn), Enemies (Folder in Workspace), tag Enemy on every enemy Model, Weapons (Folder in ServerStorage), EnemyModels (Folder in ServerStorage, optional own models named by enemy id), WaveHud (ScreenGui in StarterGui with WaveLabel, EnemiesLabel, StatusLabel), leaderstats.Kills.
Workspace attributes, written only by WaveService: Wave (number, 0 before the first wave), EnemiesLeft (number), State (Waiting, InWave, Intermission, Won, Lost). Each enemy Model has the attribute EnemyId (its entry id).
## Config names (exact; the task config defines every one of these, other tasks only read them as Config.NAME)
- Shared file: ARENA_NAME, PLAYER_SPAWN_NAME, ENEMY_SPAWNS_NAME, ENEMIES_FOLDER_NAME, WEAPONS_FOLDER_NAME, ENEMY_MODELS_FOLDER_NAME, TAG_ENEMY_SPAWN, TAG_ENEMY, ATTR_ENEMY_ID, ATTR_WAVE, ATTR_ENEMIES_LEFT, ATTR_STATE, STATE_WAITING, STATE_IN_WAVE, STATE_INTERMISSION, STATE_WON, STATE_LOST, WAVE_HUD_NAME, WAVE_LABEL_NAME, ENEMIES_LABEL_NAME, STATUS_LABEL_NAME, STAT_KILLS
- Wave file: FIRST_WAVE_DELAY, INTERMISSION_SECONDS, RESTART_SECONDS, TEXT_WAITING, TEXT_IN_WAVE, TEXT_INTERMISSION, TEXT_WON, TEXT_LOST, WAVE_LABEL_FORMAT, ENEMIES_LABEL_FORMAT
- Combat file: STARTING_WEAPONS, HIT_FLASH_COLOR, KILL_FLASH_COLOR, HIT_FLASH_SECONDS, KILL_FLASH_SECONDS, HITMARKER_SIZE, HITMARKER_SECONDS, HITMARKER_COLOR, WEAPON_MIN_PARTS, WEAPON_MAX_PARTS, WEAPON_MAX_LENGTH, SWING_REHIT_SECONDS, SWING_HIT_PADDING, WEAPON_TRAIL_NAME, ATTR_WEAPON_HIT, PROJECTILE_FOLDER_NAME, TAG_PROJECTILE, WEAPON_FX_FOLDER_NAME, SLAM_RING_SECONDS, SLAM_RING_COLOR
The task config may add more names. No other task may use a Config name that is not in this list or defined by the task config. If a task needs a new shared name, the name is added to this list first.

## Build script
studio/build/WorldBuild.luau builds what is listed under "Physical parts" in SPEC.md, one Tool per weapon entry (Tool named by toolName, built from the entry's look: part 1 is the Handle, the other parts are welded to it with CanCollide false, the hit parts carry the attribute Config.ATTR_WEAPON_HIT, the grip comes from look.grip, and a Sweep tool gets a Trail named Config.WEAPON_TRAIL_NAME with two Attachments, Enabled false). It does not require modules; it uses literal names. It builds only what is missing. The first line after the header is `local FORCE_REBUILD = false`; the pipeline replaces it with true for a forced rebuild. It never creates scripts. Last line: print('BUILD_OK').

## Playtest markers
Exact lines: `PIPELINE_PASS: <name>`, `PIPELINE_FAIL: <name>: <reason>`, `PIPELINE_DONE` (once per test script, after its tests). Each test script starts with the PipelineTestMode check, runs each test in pcall, uses time limits on every wait, and sets the Workspace attribute TestDone_<ScriptName> to true before PIPELINE_DONE.
Quiet-state rules:
- Only FullRunTest may kill players or end the game, or remove enemies that WaveService created.
- WaveService in test mode waits at most 20 s for TestDone_CombatTest and TestDone_VariantEnemyTest (those that exist) before the first wave delay.
- VariantEnemyTest waits at most 30 s for TestDone_CombatTest.
- FullRunTest waits at most 60 s for TestDone of every other test script that exists.
- Tests that create dummies destroy them before they finish.
- Only CombatTest, VariantWeaponTwoTest and WeaponContentTest may start weapon swings or projectiles.

## Tests per script
- SwingCoreTest: swing-pose-interpolates, swing-validate-rejects-bad-entry, swing-reach-matches-hit-parts, rig-restores-grip
- WorldTest: world-has-arena, world-has-spawns, world-has-weapon-tools, world-has-hud, world-weapon-models-valid
- TemplateTest: enemies-valid, weapons-valid, waves-valid, sweep-validate-accepts-entries, sweep-validate-rejects-no-hit-part
- EnemyFactoryTest: enemy-default-look, enemy-own-model
- VariantEnemyTest: chaser-moves-toward-player, shooter-hurts-player
- CoreTest: wave-starts, enemy-count-matches, kill-updates-count, enemy-chases-player
- CombatTest: sword-given-on-spawn, sword-damages-enemy-in-range, sword-ignores-enemy-out-of-range, kill-adds-score, whirl-hits-right-before-left, sweep-rehits-on-second-pass
- FullRunTest: game-reaches-won, game-restarts, game-reaches-lost
- CombatFeedback: no test script. Manual Play check.
