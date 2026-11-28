# CONTRACT, phase 2 slice (Content)
Adds to the base contract and the phase 1 slice. Phase 2 adds entries, variants and a few names. It adds no new service.

## Modules (new)
| Module | Path | Role |
|---|---|---|
| ConfigContent | src/shared/Config/Content.luau | Boss names |
| Projectile | src/shared/WeaponVariants/Projectile.luau | Weapon attack: shot |
| Charge | src/shared/Variants/Charge.luau | Enemy behavior |
| Explode | src/shared/Variants/Explode.luau | Enemy behavior |
| Heal | src/shared/Variants/Heal.luau | Enemy behavior |
| Boss | src/shared/Variants/Boss.luau | Enemy behavior with phases |
| Bow | src/shared/Catalog/Weapons/Bow.luau | Weapon entry |
| Hammer | src/shared/Catalog/Weapons/Hammer.luau | Weapon entry |
| Staff | src/shared/Catalog/Weapons/Staff.luau | Weapon entry |
| Brute, Swarmer, Bomber, Healer, MiniBoss, FinalBoss | src/shared/Catalog/Enemies/<Name>.luau | Enemy entries |
| Wave4 to Wave8 | src/shared/Catalog/Waves/Wave<N>.luau | Wave entries |
| Hard, Endless | src/shared/Catalog/Modes/<Name>.luau | Mode entries |
| Ruins | src/shared/Catalog/Arenas/Ruins.luau | Arena entry |

## Config names (Content file; defined by config-content)
TAG_BOSS ("Boss"), ATTR_DISPLAY_NAME ("DisplayName"), ATTR_BOSS_PHASE ("BossPhase").

## New entry fields (loaders ignore fields they do not know)
- Enemy entry: displayName (string), xp (number), coins (number). Phase 3 reads xp and coins. A missing value means the default in phase 3.
- Weapon entry: displayName (string), unlockLevel (whole number, 1 or above; missing means 1), look and swing (see CONTRACT). Phase 3 reads unlockLevel. Do not edit Sword.luau or Whirl.luau.
- Arena entry: slot (a whole number, 1 or above, unique among all entries); props is a list of {shape ("Block" or "Cylinder"), size {x, y, z}, offset {x, z} (from the arena center), color}. Phase 4 builds the props.
- Boss enemy entry: phases is a list of {atHealthFraction (1 for the first phase, then falling), variant (an enemy variant id), params (numbers for that variant), summon (optional: {enemyId, count})}.

## Variant interfaces
- Any variant may export validate(entry): (boolean, string?). Tests call it for every entry that uses the variant.
- Weapon variant Projectile: see CONTRACT section 'Weapon variants'. The Hammer is a Sweep weapon with params slamRadius and slamDamage, so it needs no new variant.
- Enemy variants Charge, Explode, Heal, Boss use step(enemy, entry, players, dt), as Chase and Shoot do.
  - Charge params: windup, dashSpeed, dashSeconds, reach, damage, cooldown.
  - Explode params: triggerRange, fuse, radius, damage. After the fuse it hurts every player within radius and sets its own health to 0.
  - Heal params: range, healAmount, interval, keepDistance. It keeps its distance from players and heals enemies in range.
  - Boss: on its first step it adds the tag Config.TAG_BOSS and sets the attribute Config.ATTR_DISPLAY_NAME (entry.displayName, or the id). It runs the step of the variant of its current phase. When health falls to a later phase's atHealthFraction, it sets the attribute Config.ATTR_BOSS_PHASE (1, 2, 3...), changes the variant and params, and calls the helpers of that phase.
- Summoned enemies: EnemyFactory.create(entry, 1); set the attribute EnemyId; add the tag Config.TAG_ENEMY; place near the summoner; parent to Workspace[Config.ENEMIES_FOLDER_NAME]. EnemiesLeft counts the living enemies there, so summoned enemies count.

## Content defaults (numbers are defaults; values live in the entries)
- Brute (Charge, slow, health 200), Swarmer (Chase, fast, health 20, small), Bomber (Explode), Healer (Heal), MiniBoss (Boss, one phase, Chase, health 600), FinalBoss (Boss, three phases: Chase; Shoot and 4 Swarmers at 0.66; Charge and 4 Swarmers at 0.33; health 2500).
- Waves 4 to 8 get harder; Wave5 has one MiniBoss; Wave8 has the FinalBoss.
- Normal uses an empty waveIds (all waves). Hard: all 8 waves, health x1.5, speed x1.2, damage x1.5, coins x1.5. Endless: Wave1 to Wave7, endless true, endlessGrowth 0.1.
- Weapons: Bow (Projectile, unlockLevel 2), Hammer (Sweep with slam, 4), Staff (Projectile, 6). The Bow and the Staff carry look.projectile and swing.fireT; the Hammer carries params.slamRadius and params.slamDamage, and its lowest keyframe puts the head through the floor.
- Ruins: slot 2, 160 by 100, sand colors, 8 enemy spawns, props: about 8 pillars and rubble blocks.

## Tests per script (new)
- VariantWeaponTwoTest: projectile-hits-first-enemy, projectile-pierces-enemies, projectile-expires-at-range
- WeaponContentTest: hammer-slam-hits-radius, hammer-head-hit-plus-slam, hammer-no-slam-in-air
- VariantEnemyTwoTest: charge-dashes-toward-player, explode-damages-player-in-radius, heal-restores-nearby-enemy
- BossTest: boss-changes-phase, boss-summons-helpers, boss-validate-rejects-bad-phases
- ContentTest: all-entries-valid, every-wave-enemy-exists, boss-entries-have-phases, hard-mode-harder-than-normal. all-entries-valid also calls validate of the variant of every weapon entry. No new test names.
