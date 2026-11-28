# CONTRACT, phase 2 slice (Content)
Adds to the base contract and the phase 1 slice. Phase 2 adds entries, variants and a few names. It adds no new service.

## Modules (new)
| Module | Path | Role |
|---|---|---|
| ConfigContent | src/shared/Config/Content.luau | Boss names |
| Projectile | src/shared/WeaponVariants/Projectile.luau | Weapon attack: straight shot |
| Throw | src/shared/WeaponVariants/Throw.luau | Weapon attack: lobbed bomb |
| Swing | src/shared/EnemyVariants/Swing.luau | Armed enemy: walk and swing its weapon |
| Throw | src/shared/EnemyVariants/Throw.luau | Thrower: keep distance and lob bombs |
| Chase | src/shared/EnemyVariants/Chase.luau | Enemy behavior: walk and hurt in reach |
| Charge | src/shared/EnemyVariants/Charge.luau | Enemy behavior: windup, dash, then swing |
| Explode | src/shared/EnemyVariants/Explode.luau | Enemy behavior: run in and explode |
| Heal | src/shared/EnemyVariants/Heal.luau | Enemy behavior: keep distance and heal |
| Boss | src/shared/EnemyVariants/Boss.luau | Enemy behavior with phases |
| Hammer | src/shared/Catalog/Weapons/Hammer.luau | Weapon entry |
| Bow | src/shared/Catalog/Weapons/Bow.luau | Weapon entry |
| Staff | src/shared/Catalog/Weapons/Staff.luau | Weapon entry |
| Bomb | src/shared/Catalog/Weapons/Bomb.luau | Weapon entry |
| Brute, Swarmer, Bomber, Healer, Thrower, MiniBoss, FinalBoss | src/shared/Catalog/Enemies/<Name>.luau | Enemy entries |
| Wave4 to Wave8 | src/shared/Catalog/Waves/Wave<N>.luau | Wave entries |
| Hard, Endless | src/shared/Catalog/Modes/<Name>.luau | Mode entries |
| Ruins | src/shared/Catalog/Arenas/Ruins.luau | Arena entry |

Two modules are both named Throw on purpose: one is a weapon variant (src/shared/WeaponVariants/Throw.luau) and one is an enemy variant (src/shared/EnemyVariants/Throw.luau). They live in different folders and are reached through their own registry.

## Config names (Content file; defined by config-content)
TAG_BOSS ("Boss"), ATTR_DISPLAY_NAME ("DisplayName"), ATTR_BOSS_PHASE ("BossPhase").

## New entry fields (loaders ignore fields they do not know)
- Enemy entry: displayName (string), xp (number), coins (number), and the optional weapon table of the base contract (variant, params, look, swing; no id, toolName, unlockLevel or cooldown). Phase 3 reads xp and coins.
- Weapon entry: displayName (string), unlockLevel (whole number, 1 or above; missing means 1). The other fields are the weapon table of the base contract. Phase 3 reads unlockLevel. Do not edit Sword.luau, Whirl.luau or the loader.
- Arena entry: props is a list of {shape ("Block" or "Cylinder"), size {x, y, z}, offset {x, z} (from the arena center), color}. Phase 4 builds the props.
- Boss enemy entry: phases is a list of {atHealthFraction (1 for the first phase, then falling), variant (an EnemyVariants id), params (numbers for that variant), summon (optional: {enemyId, count})}.

## Weapon variants
The interface (activate(ctx), validate(data), ctx, the living-target rule) is in the base contract. Phase 2 adds two variants.
- Projectile (Bow, Staff). WeaponRig.begin when a handle exists, then run the swing pose for duration. At t = swing.fireT create one Part from look.projectile at the root x params.muzzleOffset, facing the flat look direction of the root: CanCollide false, CanTouch false, tagged Config.TAG_PROJECTILE, parented to Workspace[Config.PROJECTILE_FOLDER_NAME] (created when missing), moved by a LinearVelocity constraint (direction x params.speed, RelativeTo World), with SetNetworkOwner(nil) and, when look.projectile.trail is true, a Trail. Each Heartbeat Spherecast from the last position to the new position with params.radius against the target models so it does not tunnel; call onHit(target, 'projectile') once per target per projectile; destroy the projectile when more targets than params.pierce were hit or when the distance travelled reaches data.range. End: rig:finish() when the swing ends, done() when the swing has ended (the projectile may still fly). validate: SwingPose.validate (hit parts are not needed), params.speed and params.radius above 0, params.pierce a whole number from 0, swing.fireT from 0 to 1, look.projectile exists.
- Throw (Bomb weapon, Thrower enemy). Start: when a handle and data.swing exist, WeaponRig.begin and play the swing, releasing at swing.fireT; without a swing, release at once. Release: create one bomb Part from look.projectile at the root x params.muzzleOffset, CanCollide true, CanTouch true, tagged Config.TAG_PROJECTILE, parented to the projectile folder, SetNetworkOwner(nil), and set AssemblyLinearVelocity so the bomb reaches ctx.aimPoint after params.flightSeconds under Workspace.Gravity: v = ((aim - start) + 0.5 x g x t^2 on Y) / t. Contact: when the bomb Touched fires with a part that is not the actor and not another projectile, and not before 0.1 s after release, it explodes at its position: WorldFx.ring(point, params.blastRadius, Config.FX_RING_SECONDS, color), then onHit(target, 'blast') for each living target whose root is within params.blastRadius (3D distance); destroy the bomb. When it touches nothing within params.maxSeconds, destroy it with no blast. validate: params.blastRadius above 0, params.flightSeconds above 0, look.projectile exists, and SwingPose.validate when a swing exists.

## Enemy variants
The interface (step(enemy, entry, players, dt), validate(entry), the per-enemy state table, the armed ctx) is in the base contract. Phase 2 adds the rest.
- Chase (Swarmer): walk to the nearest living player, hurt a player in params.reach at most once per params.cooldown, and call WorldFx.flash(enemy, white, Config.FX_FLASH_SECONDS) when it hurts a player.
- Charge (Brute, armed): walk toward the nearest living player. When within params.swingRange x 3 and the cooldown is over: WorldFx.flash(enemy, red, params.windup), wait params.windup, then dash at params.dashSpeed for params.dashSeconds toward the target position taken at the end of the windup. The dash deals no damage. When the dash ends, if a living player is within params.swingRange, call WeaponVariants.get(entry.weapon.variant).activate(ctx). Cooldown params.cooldown.
- Swing (armed walker, used by MiniBoss and the FinalBoss phases): walk to the nearest living player; when within params.swingRange and the cooldown is over, stop and call the weapon activate(ctx). Cooldown params.cooldown.
- Throw (Thrower): keep params.keepDistance from the nearest living player (walk away when closer, walk toward when farther than params.throwRange). When a living player is within params.throwRange and the cooldown is over, set ctx.aimPoint to that player's root position now and call the weapon activate(ctx): the bomb lands where the player was, so a moving player can dodge. onHit hurts players only.
- Explode (Bomber): as before, plus WorldFx.flash(enemy, orange, params.fuse) during the fuse and WorldFx.ring(position, params.radius, Config.FX_RING_SECONDS, orange) at the blast.
- Heal (Healer): as before, plus WorldFx.ring(root position, params.range, Config.FX_RING_SECONDS, green) each time it heals.
- Boss: as before; the variant of the current phase may be Swing, Shoot, Charge or any other enemy variant. The boss weapon is entry.weapon and is used by Swing and Charge in every phase. When it sets Config.ATTR_BOSS_PHASE it also calls WorldFx.flash(enemy, white, 0.5), and it calls SetNetworkOwner(nil) on the root of every helper it summons.
- validate for Swing, Charge and Throw (enemy): entry.weapon exists, its variant exists in WeaponVariants and passes that variant's validate, and params.cooldown is at least weapon.swing.duration when a swing exists.

## Content defaults (numbers are defaults; values live in the entries)
- Enemies: Slasher, Lunger and Shooter stay. Brute (Charge, health 200, speed 8, windup 0.8, dashSpeed 40, dashSeconds 0.6, swingRange 7, damage 25, cooldown 2, a heavy club of at least 5 parts with one hit head and a trail, swing duration 0.6), Swarmer (Chase, health 20, speed 16), Bomber (Explode), Healer (Heal), Thrower (Throw, health 55, speed 10, keepDistance 22, throwRange 38, cooldown 2.5, damage 30, a weapon of variant Throw with flightSeconds 0.9, blastRadius 8, maxSeconds 3 and a dark ball projectile, no swing and no parts), MiniBoss (Boss, displayName 'Brute King', health 600, a big Sweep weapon with swing duration 0.8, one phase: Swing, swingRange 8, damage 30, cooldown 1.5), FinalBoss (Boss, displayName 'The Warden', health 2500, a Sweep weapon with swing duration 0.8, three phases: Swing at 1; Shoot and 4 Swarmers at 0.66; Charge and 4 Swarmers at 0.33).
- Waves: Wave1 3 Slashers; Wave2 3 Slashers and 2 Lungers; Wave3 3 Slashers, 2 Lungers and 2 Shooters; Wave4 4 Slashers, 2 Lungers and 4 Swarmers; Wave5 1 MiniBoss, 2 Slashers, 2 Lungers and 2 Healers; Wave6 4 Brutes, 6 Swarmers, 2 Shooters and 2 Throwers; Wave7 5 Bombers, 3 Slashers, 3 Lungers, 3 Healers, 3 Shooters and 2 Throwers; Wave8 1 FinalBoss, 4 Brutes and 2 Healers. Multipliers as in SPEC.md.
- Weapons: Hammer (Sweep, damage 60 on head contact, cooldown 1.6, unlockLevel 4, swing duration 0.9, a slow overhead swing whose head reaches the ground, params.slam {radius 14, damage 45, color}, head as the hit part plus shaft, grip and two bands, trail on the head), Bow (Projectile, damage 20, range 80, cooldown 0.8, unlockLevel 2, speed 90, radius 1, pierce 0, swing duration 0.6 with fireT 0.55, two limbs, grip, string and arrow rest, an arrow projectile with a trail), Staff (Projectile, damage 35, range 50, cooldown 1.2, unlockLevel 6, speed 45, radius 1.5, pierce 99, swing duration 0.5 with fireT 0.4, shaft, Neon orb, two rings and a tip, a glowing orb projectile with a trail), Bomb (Throw, damage 50, range 40, cooldown 1.4, unlockLevel 8, flightSeconds 0.8, blastRadius 10, swing duration 0.5 with fireT 0.5, ball, cap, fuse, band and spark, a black ball projectile). Every weapon has at least 5 parts and a swing.
- Normal uses an empty waveIds (all waves). Hard: all 8 waves, health x1.5, speed x1.2, damage x1.5, coins x1.5. Endless: Wave1 to Wave7, endless true, endlessGrowth 0.1.
- Ruins: slot 2, 160 by 100, sand colors, 8 enemy spawns, props: about 8 pillars and rubble blocks.

## Tests per script (new)
- VariantWeaponTwoTest: projectile-hits-first-enemy, projectile-pierces-enemies, projectile-expires-at-range, throw-explodes-on-contact, throw-hurts-in-radius-only, hammer-slam-hurts-in-radius, hammer-slam-skips-outside-radius, hammer-head-hit-not-repeated-by-slam
- VariantEnemyTwoTest: charge-dashes-toward-player, charge-swing-hurts-on-contact, explode-damages-player-in-radius, heal-restores-nearby-enemy
- VariantEnemyThreeTest: swing-enemy-hurts-on-weapon-contact, swing-enemy-misses-out-of-reach, thrower-bomb-hurts-player-in-radius, chase-moves-toward-player
- BossTest: boss-changes-phase, boss-summons-helpers, boss-validate-rejects-bad-phases
- ContentTest: all-entries-valid, every-wave-enemy-exists, boss-entries-have-phases, hard-mode-harder-than-normal. all-entries-valid also calls the validate of the variant of every weapon entry and of every enemy entry that has a weapon.
