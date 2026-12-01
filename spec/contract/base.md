# CONTRACT
Names and interfaces only. A name that is not listed here is chosen once by the foundation task that needs it, and stays fixed.

## Folders (Rojo, default.project.json)
- src/shared -> ReplicatedStorage.Shared (modules). A folder with init.luau becomes one module; the other files in it are its children.
- src/server/*.server.luau -> Scripts. src/server/tests/*.server.luau -> test scripts. src/client/*.client.luau -> LocalScripts.
- studio/build/*.luau -> not synced. Build scripts, run in Studio Edit mode.
- Related modules sit in a folder that has no init.luau and is therefore a plain Folder, not a module: src/shared/Weapon (SwingPose, WeaponRig, WeaponModel), src/shared/Enemy (EnemyFactory), src/shared/fx (WorldFx). Require a child of such a folder with a chain.

## How to require (exact; Rojo makes a folder that has init.luau into one module with that folder's name)
```
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local EnemyCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Enemies"))
local WeaponCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Weapons"))
local WaveCatalog = require(Shared:WaitForChild("Catalog"):WaitForChild("Waves"))
local EnemyVariants = require(Shared:WaitForChild("EnemyVariants"))
local WeaponVariants = require(Shared:WaitForChild("WeaponVariants"))
local SwingPose = require(Shared:WaitForChild("Weapon"):WaitForChild("SwingPose"))
local WeaponRig = require(Shared:WaitForChild("Weapon"):WaitForChild("WeaponRig"))
local WeaponModel = require(Shared:WaitForChild("Weapon"):WaitForChild("WeaponModel"))
local WorldFx = require(Shared:WaitForChild("fx"):WaitForChild("WorldFx"))
local EnemyFactory = require(Shared:WaitForChild("Enemy"):WaitForChild("EnemyFactory"))
```
Use these forms. Never write a path with slashes in WaitForChild. Never require an entry or a Config file directly; use the loader or the index. WeaponRig, WeaponModel, WorldFx and every weapon variant are for server code only: never require them from a client script.

## Modules
| Module | Path | Role |
|---|---|---|
| Config | src/shared/Config/init.luau | Index. Merges the Config files. Read as Config.NAME. |
| ConfigShared | src/shared/Config/Shared.luau | Shared names and state strings |
| ConfigWave | src/shared/Config/Wave.luau | Wave timing values |
| ConfigCombat | src/shared/Config/Combat.luau | Combat values, STARTING_WEAPONS (a list of weapon entry ids) |
| EnemyCatalog | src/shared/Catalog/Enemies/init.luau | Loader and validator |
| Slasher | src/shared/Catalog/Enemies/Slasher.luau | Enemy entry |
| Lunger | src/shared/Catalog/Enemies/Lunger.luau | Enemy entry |
| Shooter | src/shared/Catalog/Enemies/Shooter.luau | Enemy entry |
| WeaponCatalog | src/shared/Catalog/Weapons/init.luau | Loader and validator |
| Sword | src/shared/Catalog/Weapons/Sword.luau | Weapon entry |
| Whirl | src/shared/Catalog/Weapons/Whirl.luau | Weapon entry |
| WaveCatalog | src/shared/Catalog/Waves/init.luau | Loader and validator |
| Wave1 | src/shared/Catalog/Waves/Wave1.luau | Wave entry |
| Wave2 | src/shared/Catalog/Waves/Wave2.luau | Wave entry |
| Wave3 | src/shared/Catalog/Waves/Wave3.luau | Wave entry |
| EnemyVariants | src/shared/EnemyVariants/init.luau | Registry. EnemyVariants.get(id) finds a variant by file name. |
| Slash | src/shared/EnemyVariants/Slash.luau | Enemy behavior: walk and slash an arc |
| Lunge | src/shared/EnemyVariants/Lunge.luau | Enemy behavior: walk and lunge |
| Shoot | src/shared/EnemyVariants/Shoot.luau | Enemy behavior: stand and shoot |
| WeaponVariants | src/shared/WeaponVariants/init.luau | Registry. WeaponVariants.get(id) finds a weapon variant by file name. |
| Sweep | src/shared/WeaponVariants/Sweep.luau | Weapon attack: swing, optional slam |
| SwingPose | src/shared/Weapon/SwingPose.luau | Pure functions on a weapon table: pose, shoulder, hit boxes, reach, validate |
| WeaponRig | src/shared/Weapon/WeaponRig.luau | Moves a held weapon by a weld during a swing |
| WeaponModel | src/shared/Weapon/WeaponModel.luau | Builds weapon parts from look |
| WorldFx | src/shared/fx/WorldFx.luau | Server-made effects: ring, flash, arc, spark |
| EnemyFactory | src/shared/Enemy/EnemyFactory.luau | EnemyFactory.create(entry, wave): Model |
| CombatFeedback | src/client/CombatFeedback.client.luau | LocalScript. Shows the hit flash and the hitmarker. |

## Catalog interface (all three loaders)
get(id) returns the entry or nil. all() returns a list in a fixed order (waves: by wave order). WaveCatalog also has count(). A bad entry prints one message with file and field and is skipped; the others still load.

## Conventions
- A pose is relative to the actor root (the player character's HumanoidRootPart, or the enemy's). Forward is -Z. Right is +X.
- A weapon model points along the Handle -Z axis at rotation (0,0,0). Model the blade along -Z.
- A rotation about Y with a negative angle turns clockwise seen from above (right first, then back, then left).
- Rotations in entries are in degrees.
- Whoever parents an enemy Model calls root:SetNetworkOwner(nil) on its HumanoidRootPart (WaveService; the Boss variant for a summoned helper).

## Entry fields (names)
- Enemy entry: id, variant (an EnemyVariants id), health, speed, style (size, colors), params (numbers used by its variant), and an optional weapon (a weapon table without id, toolName, unlockLevel and cooldown). The enemy params hold its own damage and timing, and params.cooldown is at least weapon.swing.duration when the entry has a swing.
- Params names (every variant, every entry): one name per concept, unprefixed when the concept exists once (damage, cooldown, range, reach); a prefix only when one entry holds several of the same idea (lungeRange, lungeSpeed, lungeSeconds, projectileSpeed). Damage is always params.damage, never renamed per attack. A key an entry declares that its variant never reads, or a key the variant reads that the entry lacks, is a bug.
- A weapon table is a weapon entry, or the weapon table inside an enemy entry. Fields: variant (a WeaponVariants id), params (numbers for the variant), look, swing. A weapon entry also has id, displayName, toolName, damage, range, cooldown and unlockLevel.
  - range: for Sweep it is a display value; for Projectile it is the maximum travel distance; for Throw it is the default throw distance.
  - look: parts (a list; each part has shape 'Block', 'Cylinder', 'Ball' or 'Wedge', size {x,y,z}, offset {x,y,z} from the Handle, rotation {x,y,z}, color, material, and an optional hit boolean, default false; part 1 is the Handle; a part with hit true is a hit part), grip {offset {x,y,z}, rotation {x,y,z}} (the idle grip when a player holds the tool), trail for Sweep (baseOffset {x,y,z}, tipOffset {x,y,z} on the edges of the hit part, color; required for Sweep).
  - swing (required for Sweep and Projectile, optional for Throw): duration (seconds, above 0, at most the weapon cooldown), keyframes (a list of {t, pose {offset {x,y,z}, rotation {x,y,z}}, optional shoulder {x,y,z}}; t rises from 0 to 1; pose is the Handle relative to the actor root; shoulder is a rotation added to the right shoulder joint of a player, for looks only; values between keyframes use CFrame:Lerp; two keyframes in a row differ by at most 120 degrees of rotation), fireT (Projectile and Throw: the t at which the shot or bomb is released, 0 to 1).
  - params by variant: Sweep has an optional slam {radius, damage, color} (a ground slam). Projectile has speed (studs per second), radius (hit radius), pierce (whole number; 0 stops at the first target), muzzleOffset {x,y,z} (default 0,1,-2). Throw has flightSeconds (default 0.9), blastRadius, maxSeconds (default flightSeconds + 2), throwDistance (default entry.range), muzzleOffset {x,y,z} (default 0,2,0).
  Loaders ignore fields they do not know. The weapon loader skips a bad entry with one message (file and field) and calls the variant validate.
- Wave entry: id, order, groups (list of enemy id and count), healthMultiplier, speedMultiplier.

## Weapon modules
- SwingPose (pure, changes nothing; data is a weapon table). at(data, t): CFrame, the Handle pose relative to the root at t (0 to 1, clamped). shoulder(data, t): Vector3?, degrees or nil. hitBoxes(data): {{size: Vector3, localCFrame: CFrame}}, each hit part relative to the Handle, with its size multiplied by 1 + Config.HITBOX_INFLATE about the part's own centre on x, y and z alike, so the box is a little larger than the part you see (0 is exact; 0.15 suits most weapons; the value is between 0 and 1). reach(data): number, the largest distance from the root to the far edge of any hit box, sampled at 24 steps over the swing; tests use it. validate(data): (boolean, string?), checking at least 2 keyframes, t starting at 0 and ending at 1 and rising, no step above 120 degrees, duration above 0 (and at most data.cooldown when it exists), valid fields on every part, and the part count between Config.WEAPON_MIN_PARTS and Config.WEAPON_MAX_PARTS.
- WeaponRig (server only; it must not assume the actor is a Player and makes no Players service calls). begin(actor, handle, data): rig? returns nil when the actor root or the handle is missing; otherwise it creates a Weld named SwingWeld (Part0 = root, Part1 = handle, C0 = pose at t 0), sets Enabled false on the joint that holds the weapon (the joint named RightGrip for a player or IdleWeld for an enemy, found with FindFirstChild(name, true)), enables the Trail named Config.WEAPON_TRAIL_NAME on the handle, and keeps the original C0 of the right shoulder joint (R15 RightUpperArm.RightShoulder, R6 Torso['Right Shoulder']) when the actor has one. rig:setT(t) sets the weld C0 to SwingPose.at(data, t) and the shoulder C0 to the original C0 times the shoulder rotation. rig:finish() destroys the weld, sets Enabled true on the holding joint, disables the Trail and restores the shoulder C0; it is safe to call twice, and it also runs when the tool is unequipped, the actor Humanoid dies, the actor leaves the game, the handle is destroyed or the player leaves.
- WeaponModel. populate(parent, look): BasePart? creates the parts of look.parts as children of parent; part 1 is named Handle; every other part is welded to the Handle (a WeldConstraint named WeaponWeld) at its offset and rotation; every part is Anchored false, CanCollide false, Massless true; a part with hit true gets the attribute Config.ATTR_WEAPON_HIT = true; when look.trail exists it creates two Attachments on the Handle (baseOffset, tipOffset) and a Trail named Config.WEAPON_TRAIL_NAME between them, Enabled false, with the trail color. Returns the Handle.
- WorldFx (server only). Every effect is Anchored, CanCollide false, CanTouch false, CanQuery false, parented to Workspace[Config.SERVER_FX_FOLDER_NAME] (created when missing), and destroys itself. ring(position, radius, seconds, color): a flat Neon Cylinder on the ground at position that grows to a diameter of 2 x radius over seconds, then fades. flash(model, color, seconds): a Highlight on the model (FillColor, FillTransparency 0.35, OutlineTransparency 1), destroyed after seconds. arc(root, radius, halfAngle, seconds, color): 6 thin Neon blocks along an arc of radius in front of the root, from -halfAngle to +halfAngle degrees, fading over seconds. spark(position, seconds, color, size): a small Neon ball that shrinks over seconds.

## Weapon variants (folder: init, Sweep; phase 2 adds Projectile and Throw)
- Every variant exports activate(ctx) and validate(data). activate returns at once; the attack runs in task.spawn.
- ctx: actor (Model), root (BasePart), handle (BasePart or nil), data (a weapon table); getTargets() returns the living target models and is called again at each step (a player weapon passes the models tagged Config.TAG_ENEMY, an enemy weapon passes the living player character models); onHit(target, kind), where kind is 'contact', 'slam', 'blast' or 'projectile' (the variant never changes health); aimPoint (Vector3, Throw only; default the root position plus the flat look times throwDistance); done() (optional, called once when the attack has ended or could not start).
- A target is living when its Humanoid Health is above 0.
- Registry (init.luau): WeaponVariants.get(id) returns the module whose file name equals id, or nil with a warning. It reads its own children.
- Sweep (Sword, Whirl; phase 2 adds the Hammer and enemy weapons). Start: WeaponRig.begin(actor, handle, data); if it returns nil, call done and stop. Each Heartbeat until duration has passed: set t = elapsed / duration and call rig:setT(t); for each box of SwingPose.hitBoxes(data) test it at the pose of t and at 3 poses between the last t and this t (a fast swing must not skip a target), with box CFrame = root CFrame x SwingPose.at(data, tt) x localCFrame and workspace:GetPartBoundsInBox with an OverlapParams that includes the target models. A target found is hit when os.clock() minus its last hit time (kept per swing) is at least Config.SWING_REHIT_SECONDS: call onHit(target, 'contact') and store the time. Slam, only when data.params.slam exists: at each step, for each hit box, cast a ray straight down from the box centre, length = half the height of the box in world space + Config.SLAM_GROUND_TOLERANCE, excluding the actor, the target models, Workspace[Config.SERVER_FX_FOLDER_NAME] and Workspace[Config.PROJECTILE_FOLDER_NAME]; the first ray that hits is the ground contact and is used once per swing. At the contact point call WorldFx.ring(point, slam.radius, Config.FX_RING_SECONDS, slam.color), and for each living target whose root is within slam.radius of the point (flat distance) and within 8 studs in height, and that was not already hit by contact in this swing, call onHit(target, 'slam'). A hammer that never touches the ground does not slam. A sweep must reach an enemy that stands on the floor, not only one floating at the actor's root height: every keyframe keeps the blade's centre about 1.5 studs above the actor's feet (offset y about -1.5, waist height), so an enemy 2 studs tall is inside the hit box. End: rig:finish(), then done().
- validate for Sweep: SwingPose.validate; at least one hit part; look.trail exists; the whole model you see (not the inflated hit box) is not longer than Config.WEAPON_MAX_LENGTH; when slam exists, its radius and damage are above 0.

## Enemy variants (folder: init, Slash, Lunge, Shoot; phase 2 adds Chase, Charge, Explode, Heal, Boss, Swing, Throw)
- Every variant exports step(enemy, entry, players, dt) and validate(entry). WaveService calls step for every living enemy every 0.2 s, in pcall, from one loop. Each variant keeps per-enemy state (cooldown, busy flag) in a table with weak keys. entry.params hold the numbers.
- Armed variants build ctx for a weapon variant: actor = the enemy, root = its HumanoidRootPart, handle = the Handle inside the Model 'Weapon' (nil for Throw without a weapon model), data = entry.weapon, getTargets = the living player character models, onHit(target) = Humanoid:TakeDamage(entry.params.damage) on the target. While ctx.done has not been called the enemy starts no new attack.
- Slash (Slasher, unarmed): walk to the nearest living player (MoveTo). When within params.reach and the cooldown is over: WorldFx.arc(root, params.reach, params.arcAngle / 2, Config.FX_ARC_SECONDS, color) and hurt every living player within params.reach and in front (the flat dot product of the root look vector and the direction to the player above 0) by params.damage, once per strike. Cooldown params.cooldown. No warning flash.
- Lunge (Lunger, unarmed): walk to the nearest living player. When within params.lungeRange and the cooldown is over, for params.lungeSeconds set the root AssemblyLinearVelocity to the flat direction to the target position taken at the start of the lunge times params.lungeSpeed, plus params.hop upward. During the lunge a living player within params.reach of the enemy root is hurt once by params.damage. Cooldown params.cooldown. No warning flash.
- Shoot (Shooter): stand still; when a living player is within params.range, fire at most once per params.cooldown a small projectile Part toward that player at params.projectileSpeed; it hurts the first living player character it touches once by params.damage and is destroyed on that hit, or after params.lifetime seconds (default 5) when it hits nothing. Add WorldFx.spark at the muzzle position each time it fires: Config.FX_FLASH_SECONDS, yellow, size 1.
- validate(entry) for every variant: every params key the variant reads exists, and every duration, damage, speed, distance and radius is above 0 (Shoot: range, projectileSpeed, damage, cooldown; lifetime when present). WaveService calls validate(entry) once before the first spawn of an entry, prints one warning naming the enemy id and the problem, and does not spawn that enemy.

## Names shared by several scripts (all defined in Config; exact strings)
Arena (Model in Workspace), PlayerSpawn (SpawnLocation in Arena), EnemySpawns (Folder in Arena, six parts tagged EnemySpawn), Enemies (Folder in Workspace), tag Enemy on every enemy Model, Weapons (Folder in ServerStorage), EnemyModels (Folder in ServerStorage, optional own models named by enemy id), WaveHud (ScreenGui in StarterGui with WaveLabel, EnemiesLabel, StatusLabel), leaderstats.Kills.
Workspace attributes, written only by WaveService: Wave (number, 0 before the first wave), EnemiesLeft (number), State (Waiting, InWave, Intermission, Won, Lost). Each enemy Model has the attribute EnemyId (its entry id).
## Config names (exact; the task config defines every one of these, other tasks only read them as Config.NAME)
- Shared file: ARENA_NAME, PLAYER_SPAWN_NAME, ENEMY_SPAWNS_NAME, ENEMIES_FOLDER_NAME, WEAPONS_FOLDER_NAME, ENEMY_MODELS_FOLDER_NAME, TAG_ENEMY_SPAWN, TAG_ENEMY, ATTR_ENEMY_ID, ATTR_WAVE, ATTR_ENEMIES_LEFT, ATTR_STATE, STATE_WAITING, STATE_IN_WAVE, STATE_INTERMISSION, STATE_WON, STATE_LOST, WAVE_HUD_NAME, WAVE_LABEL_NAME, ENEMIES_LABEL_NAME, STATUS_LABEL_NAME, STAT_KILLS
- Wave file: FIRST_WAVE_DELAY, INTERMISSION_SECONDS, RESTART_SECONDS, TEXT_WAITING, TEXT_IN_WAVE, TEXT_INTERMISSION, TEXT_WON, TEXT_LOST, WAVE_LABEL_FORMAT, ENEMIES_LABEL_FORMAT
- Combat file: STARTING_WEAPONS, HIT_FLASH_COLOR, KILL_FLASH_COLOR, HIT_FLASH_SECONDS, KILL_FLASH_SECONDS, HITMARKER_SIZE, HITMARKER_SECONDS, HITMARKER_COLOR, WEAPON_MIN_PARTS, WEAPON_MAX_PARTS, WEAPON_MAX_LENGTH, SWING_REHIT_SECONDS, WEAPON_TRAIL_NAME, ATTR_WEAPON_HIT, PROJECTILE_FOLDER_NAME, TAG_PROJECTILE, SERVER_FX_FOLDER_NAME, FX_RING_SECONDS, FX_ARC_SECONDS, FX_FLASH_SECONDS, SLAM_GROUND_TOLERANCE, HITBOX_INFLATE
The client effects folder Config.EFFECTS_FOLDER_NAME (phase 4) is for local effects. The server uses SERVER_FX_FOLDER_NAME. Do not mix them.
The task config may add more names. No other task may use a Config name that is not in this list or defined by the task config. If a task needs a new shared name, the name is added to this list first.

## Limits (measured: a row names the catalog, the measure and the limit)
| Catalog | Measure | Limit |
|---|---|---|
| Weapons | extent:z | Config.WEAPON_MAX_LENGTH |
A lookup table entry is measured on every part of look.parts: the model points along -Z, so its whole length is its extent on z, before any hit-box inflation. The limit is read from Config, never copied as a number here. A part rotated to anything other than a multiple of 90 degrees has no exact box, so the entry is reported instead of measured.

## Build script
studio/build/WorldBuild.luau builds what is listed under "Physical parts" in SPEC.md: the lobby, one Model per arena entry, the WaveHud, and one Tool per weapon entry in ServerStorage.Weapons. A Tool is named by toolName and carries the same parts as WeaponModel.populate makes: part 1 is the Handle, every other part is welded to it, CanCollide is false on all parts, a hit part carries the attribute Config.ATTR_WEAPON_HIT, Tool.Grip comes from look.grip, and a Sweep tool gets a Trail named Config.WEAPON_TRAIL_NAME with two Attachments, Enabled false. Studio's execute_luau refuses require, so the build script cannot read the catalog: it holds a plain table copied from the weapon entries in the context (id, toolName, variant, look) and uses literal names. That copy belongs to whoever edits the project by hand: nothing compares it back to the catalog and no test fails when it is edited. world-weapon-models-valid checks only the built Tools, against the Config limits. It builds only what is missing. The first line after the header is `local FORCE_REBUILD = false`; the pipeline replaces it with true for a forced rebuild. It never creates scripts. Last line: print('BUILD_OK'). The three HUD labels sit at the top centre: AnchorPoint (0.5, 0) and Position = UDim2.fromScale(0.5, 0) + UDim2.fromOffset(0, y), with y 10, 52 and 86 for WaveLabel, EnemiesLabel and StatusLabel; the builder sets these properties on a label that already exists too, not only on one it creates.

## Playtest markers
Exact lines: `PIPELINE_PASS: <name>`, `PIPELINE_FAIL: <name>: <reason>`, `PIPELINE_DONE` (once per test script, after its tests). Each test script starts with the PipelineTestMode check, runs each test in pcall, uses time limits on every wait, and sets the Workspace attribute TestDone_<ScriptName> to true before PIPELINE_DONE.
Quiet-state rules:
- Only FullRunTest may kill players or end the game, or remove enemies that WaveService created.
- WaveService in test mode waits at most 20 s for TestDone of CombatTest, VariantEnemyTest, SwingCoreTest and WeaponModelTest (those that exist) before the first wave delay.
- VariantEnemyTest waits at most 30 s for TestDone_CombatTest.
- FullRunTest waits at most 60 s for TestDone of every other test script that exists.
- Tests that create dummies destroy them before they finish.
- Only CombatTest, VariantWeaponTwoTest and WeaponContentTest may start weapon swings or projectiles. Enemy variant tests use dummies in Workspace.TestDummies.

## Tests per script
- SwingCoreTest: swing-pose-interpolates, swing-validate-rejects-bad-entry, swing-reach-matches-hit-parts, rig-restores-grip
- WeaponModelTest: weapon-model-builds-parts, fx-ring-created-and-removed, fx-flash-created-and-removed, fx-arc-created-and-removed
- WorldTest: world-has-arena, world-has-spawns, world-has-weapon-tools, world-has-hud, world-weapon-models-valid. world-has-hud also checks AnchorPoint (0.5, 0), Position.X.Scale 0.5 and Position.X.Offset 0 on all three labels, and that their Y offsets increase from WaveLabel to EnemiesLabel to StatusLabel.
- TemplateTest: enemies-valid, weapons-valid, waves-valid, sweep-validate-accepts-entries, sweep-validate-rejects-no-hit-part
- EnemyFactoryTest: enemy-default-look, enemy-own-model, enemy-weapon-built
- VariantEnemyTest: slasher-moves-toward-player, slasher-hurts-player-in-reach, lunger-lunges-toward-player, shooter-hurts-player
- CoreTest: wave-starts, enemy-count-matches, kill-updates-count, enemy-chases-player (a Slasher)
- CombatTest: sword-given-on-spawn, sword-damages-enemy-in-range, sword-ignores-enemy-out-of-range, sword-hits-short-enemy, kill-adds-score, whirl-hits-right-before-left, whirl-hits-short-enemy, sweep-hits-again-on-second-pass. Every dummy stands with its feet on the arena floor under the player (the root's centre at the floor plus half its height), never floating at the player's root height; the two short-enemy tests use a dummy 2 studs tall, the Shooter's height.
- FullRunTest: game-reaches-won, game-restarts, game-reaches-lost
- CombatFeedback: no test script. Manual Play check.
