# Change Guide

## config

- **src/shared/Config/Combat.luau**
  - HOW TO CHANGE: Edit individual values directly in each Config file (Shared.luau, Wave.luau, Combat.luau); all editable fields are marked with -- EDIT: comments describing meaning, unit, and normal range. The init.luau automatically merges all child ModuleScripts, so adding new config files requires no changes to init.luau.
  - HOW TO ADD: Add new ModuleScripts to the src/shared/Config/ folder for additional values, or add new shared names/tags/attributes to Shared.luau; init.luau will merge them automatically and warn on name conflicts.
- **src/shared/Config/Shared.luau**
  - HOW TO CHANGE: Edit individual values directly in each Config file (Shared.luau, Wave.luau, Combat.luau); all editable fields are marked with -- EDIT: comments describing meaning, unit, and normal range. The init.luau automatically merges all child ModuleScripts, so adding new config files requires no changes to init.luau.
  - HOW TO ADD: Add new ModuleScripts to the src/shared/Config/ folder for additional values, or add new shared names/tags/attributes to Shared.luau; init.luau will merge them automatically and warn on name conflicts.
- **src/shared/Config/Wave.luau**
  - HOW TO CHANGE: Edit individual values directly in each Config file (Shared.luau, Wave.luau, Combat.luau); all editable fields are marked with -- EDIT: comments describing meaning, unit, and normal range. The init.luau automatically merges all child ModuleScripts, so adding new config files requires no changes to init.luau.
  - HOW TO ADD: Add new ModuleScripts to the src/shared/Config/ folder for additional values, or add new shared names/tags/attributes to Shared.luau; init.luau will merge them automatically and warn on name conflicts.
- **src/shared/Config/init.luau**
  - HOW TO CHANGE: Edit individual values directly in each Config file (Shared.luau, Wave.luau, Combat.luau); all editable fields are marked with -- EDIT: comments describing meaning, unit, and normal range. The init.luau automatically merges all child ModuleScripts, so adding new config files requires no changes to init.luau.
  - HOW TO ADD: Add new ModuleScripts to the src/shared/Config/ folder for additional values, or add new shared names/tags/attributes to Shared.luau; init.luau will merge them automatically and warn on name conflicts.

## catalog-enemies

- **src/shared/Catalog/Enemies/Chaser.luau**
  - HOW TO CHANGE: Edit the -- EDIT: marked values in Chaser.luau or Shooter.luau.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Enemies/ with valid entry fields.
- **src/shared/Catalog/Enemies/Shooter.luau**
  - HOW TO CHANGE: Edit the -- EDIT: marked values in Chaser.luau or Shooter.luau.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Enemies/ with valid entry fields.
- **src/shared/Catalog/Enemies/init.luau**
  - HOW TO CHANGE: Edit the -- EDIT: marked values in Chaser.luau or Shooter.luau.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Enemies/ with valid entry fields.

## catalog-weapons

- **src/shared/Catalog/Weapons/Sword.luau**
  - HOW TO CHANGE: Edit -- EDIT: values (damage, range, cooldown) in each weapon entry file (Sword.luau, Whirl.luau). To add new weapons, create new ModuleScript files in src/shared/Catalog/Weapons/ following the same entry format.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Weapons/ with an entry table containing id, toolName, variant, damage, range, and cooldown fields. The loader will automatically include it on next load.
- **src/shared/Catalog/Weapons/Whirl.luau**
  - HOW TO CHANGE: Edit -- EDIT: values (damage, range, cooldown) in each weapon entry file (Sword.luau, Whirl.luau). To add new weapons, create new ModuleScript files in src/shared/Catalog/Weapons/ following the same entry format.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Weapons/ with an entry table containing id, toolName, variant, damage, range, and cooldown fields. The loader will automatically include it on next load.
- **src/shared/Catalog/Weapons/init.luau**
  - HOW TO CHANGE: Edit -- EDIT: values (damage, range, cooldown) in each weapon entry file (Sword.luau, Whirl.luau). To add new weapons, create new ModuleScript files in src/shared/Catalog/Weapons/ following the same entry format.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Weapons/ with an entry table containing id, toolName, variant, damage, range, and cooldown fields. The loader will automatically include it on next load.

## catalog-waves

- **src/shared/Catalog/Waves/Wave1.luau**
  - HOW TO CHANGE: Edit individual wave entry files in src/shared/Catalog/Waves/ to modify wave progression, enemy groups, or multiplier values. Add new wave entries by creating new ModuleScript files following the entry field format.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Waves/ with id, order, groups (enemy id and count), healthMultiplier, and speedMultiplier fields; the loader will automatically validate and include it.
- **src/shared/Catalog/Waves/Wave2.luau**
  - HOW TO CHANGE: Edit individual wave entry files in src/shared/Catalog/Waves/ to modify wave progression, enemy groups, or multiplier values. Add new wave entries by creating new ModuleScript files following the entry field format.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Waves/ with id, order, groups (enemy id and count), healthMultiplier, and speedMultiplier fields; the loader will automatically validate and include it.
- **src/shared/Catalog/Waves/Wave3.luau**
  - HOW TO CHANGE: Edit individual wave entry files in src/shared/Catalog/Waves/ to modify wave progression, enemy groups, or multiplier values. Add new wave entries by creating new ModuleScript files following the entry field format.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Waves/ with id, order, groups (enemy id and count), healthMultiplier, and speedMultiplier fields; the loader will automatically validate and include it.
- **src/shared/Catalog/Waves/init.luau**
  - HOW TO CHANGE: Edit individual wave entry files in src/shared/Catalog/Waves/ to modify wave progression, enemy groups, or multiplier values. Add new wave entries by creating new ModuleScript files following the entry field format.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Waves/ with id, order, groups (enemy id and count), healthMultiplier, and speedMultiplier fields; the loader will automatically validate and include it.

## variants-weapon

- **src/shared/Variants/FrontArc.luau**
  - HOW TO CHANGE: Modify geometry calculations in FrontArc.luau or Spin.luau; adjust the dot product threshold in FrontArc.luau for wider/narrower arcs.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Variants/ and implement the findTargets function; the registry will automatically detect and load it by its filename.
- **src/shared/Variants/Spin.luau**
  - HOW TO CHANGE: Modify geometry calculations in FrontArc.luau or Spin.luau; adjust the dot product threshold in FrontArc.luau for wider/narrower arcs.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Variants/ and implement the findTargets function; the registry will automatically detect and load it by its filename.
- **src/shared/Variants/init.luau**
  - HOW TO CHANGE: Modify geometry calculations in FrontArc.luau or Spin.luau; adjust the dot product threshold in FrontArc.luau for wider/narrower arcs.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Variants/ and implement the findTargets function; the registry will automatically detect and load it by its filename.

## enemy-factory

- **src/server/tests/EnemyFactoryTest.server.luau**
  - HOW TO CHANGE: Modify createDefaultLook in EnemyFactory.luau to change the default appearance; adjust applyStats to change how wave multipliers affect enemies.
  - HOW TO ADD: To add a custom look for an enemy, place a Model named after its entry ID in ServerStorage.EnemyModels with a Humanoid and HumanoidRootPart.
- **src/shared/EnemyFactory.luau**
  - HOW TO CHANGE: Modify createDefaultLook in EnemyFactory.luau to change the default appearance; adjust applyStats to change how wave multipliers affect enemies.
  - HOW TO ADD: To add a custom look for an enemy, place a Model named after its entry ID in ServerStorage.EnemyModels with a Humanoid and HumanoidRootPart.

## variants-enemy

- **src/server/tests/VariantEnemyTest.server.luau**
  - HOW TO CHANGE: Edit the step logic in Chase.luau for navigation or Shoot.luau for projectile handling; modify projectile speeds or cooldowns in catalog entries.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Variants/ with a step function to define a new AI behavior, then reference it in an enemy catalog entry.
- **src/shared/Variants/Chase.luau**
  - HOW TO CHANGE: Edit the step logic in Chase.luau for navigation or Shoot.luau for projectile handling; modify projectile speeds or cooldowns in catalog entries.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Variants/ with a step function to define a new AI behavior, then reference it in an enemy catalog entry.
- **src/shared/Variants/Shoot.luau**
  - HOW TO CHANGE: Edit the step logic in Chase.luau for navigation or Shoot.luau for projectile handling; modify projectile speeds or cooldowns in catalog entries.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Variants/ with a step function to define a new AI behavior, then reference it in an enemy catalog entry.

## template-test

- **src/server/tests/TemplateTest.server.luau**
  - HOW TO CHANGE: Edit test functions or add new tests in this file; no catalog or variant files should be modified.
  - HOW TO ADD: Add new test functions following the same pattern (cleanup, dummy creation, test logic, destroy dummies) and call them from runTests().

## config-large

- **src/shared/Config/Match.luau**
  - HOW TO CHANGE: Edit individual values directly in each Config file; all editable fields are marked with -- EDIT: comments describing meaning, unit, and normal range. The init.luau automatically merges all child ModuleScripts, so adding new config files requires no changes to init.luau.
  - HOW TO ADD: Add new ModuleScripts to the src/shared/Config/ folder for additional values; init.luau will merge them automatically and warn on name conflicts, or require them directly by name from other scripts.
- **src/shared/Config/Progress.luau**
  - HOW TO CHANGE: Edit individual values directly in each Config file; all editable fields are marked with -- EDIT: comments describing meaning, unit, and normal range. The init.luau automatically merges all child ModuleScripts, so adding new config files requires no changes to init.luau.
  - HOW TO ADD: Add new ModuleScripts to the src/shared/Config/ folder for additional values; init.luau will merge them automatically and warn on name conflicts, or require them directly by name from other scripts.
- **src/shared/Config/Remotes.luau**
  - HOW TO CHANGE: Edit individual values directly in each Config file; all editable fields are marked with -- EDIT: comments describing meaning, unit, and normal range. The init.luau automatically merges all child ModuleScripts, so adding new config files requires no changes to init.luau.
  - HOW TO ADD: Add new ModuleScripts to the src/shared/Config/ folder for additional values; init.luau will merge them automatically and warn on name conflicts, or require them directly by name from other scripts.

## catalog-arenas

- **src/shared/Catalog/Arenas/Arena.luau**
  - HOW TO CHANGE: Edit the individual fields in Arena.luau (marked with -- EDIT: comments); to add more arena entries, add new ModuleScript files in src/shared/Catalog/Arenas/ following the same entry format.
  - HOW TO ADD: Add a new ModuleScript in src/shared/Catalog/Arenas/ with a unique id, and the loader in init.luau will automatically include it via GetChildren; validateEntry will check its fields.
- **src/shared/Catalog/Arenas/init.luau**
  - HOW TO CHANGE: Edit the individual fields in Arena.luau (marked with -- EDIT: comments); to add more arena entries, add new ModuleScript files in src/shared/Catalog/Arenas/ following the same entry format.
  - HOW TO ADD: Add a new ModuleScript in src/shared/Catalog/Arenas/ with a unique id, and the loader in init.luau will automatically include it via GetChildren; validateEntry will check its fields.

## world-build-v2

- **src/server/tests/WorldTest.server.luau**
  - HOW TO CHANGE: Update the plain-data constants and ARENA_ENTRIES / WEAPON_TOOL_NAMES tables in studio/build/WorldBuild.luau to stay aligned with Config and Catalog files.
  - HOW TO ADD: Add a new entry table to ARENA_ENTRIES (with unique id and slot) or tool name to WEAPON_TOOL_NAMES in studio/build/WorldBuild.luau matching the new catalog file.
- **studio/build/WorldBuild.luau**
  - HOW TO CHANGE: Update the plain-data constants and ARENA_ENTRIES / WEAPON_TOOL_NAMES tables in studio/build/WorldBuild.luau to stay aligned with Config and Catalog files.
  - HOW TO ADD: Add a new entry table to ARENA_ENTRIES (with unique id and slot) or tool name to WEAPON_TOOL_NAMES in studio/build/WorldBuild.luau matching the new catalog file.

## weapon-combat

- **src/client/CombatFeedback.client.luau**
  - HOW TO CHANGE: To add new starting weapons or tune attack properties, modify Config.STARTING_WEAPONS or weapon catalog entries. Visual flash timings and hitmarker appearance can be tuned in Config.Combat.
  - HOW TO ADD: To add weapon types with custom attack shapes, add variant definitions under src/shared/Variants/ and reference them in weapon catalog entries.
- **src/server/CombatService.server.luau**
  - HOW TO CHANGE: To add new starting weapons or tune attack properties, modify Config.STARTING_WEAPONS or weapon catalog entries. Visual flash timings and hitmarker appearance can be tuned in Config.Combat.
  - HOW TO ADD: To add weapon types with custom attack shapes, add variant definitions under src/shared/Variants/ and reference them in weapon catalog entries.
- **src/server/tests/CombatTest.server.luau**
  - HOW TO CHANGE: To add new starting weapons or tune attack properties, modify Config.STARTING_WEAPONS or weapon catalog entries. Visual flash timings and hitmarker appearance can be tuned in Config.Combat.
  - HOW TO ADD: To add weapon types with custom attack shapes, add variant definitions under src/shared/Variants/ and reference them in weapon catalog entries.

## wave-hud

- **src/client/WaveHud.client.luau**
  - HOW TO CHANGE: Edit Config/Wave.luau for text strings and label formats; edit Config/Shared.luau for HUD instance names.
  - HOW TO ADD: Add new state-to-text mappings in the updateHUD function for new game states.

## catalog-modes

- **src/shared/Catalog/Modes/Normal.luau**
  - HOW TO CHANGE: Edit this file or its Config values.
- **src/shared/Catalog/Modes/init.luau**
  - HOW TO CHANGE: Edit this file or its Config values.

## remotes

- **src/server/Modules/Remotes.luau**
  - HOW TO CHANGE: Modify Config.REMOTE_MIN_INTERVAL to adjust the anti-spam cooldown; add new names to the Remotes.init function's 'names' list.
  - HOW TO ADD: Invoke Remotes.on(name, validator, handler) from other server modules to register behavior for new remote communication.
- **src/server/tests/RemotesTest.server.luau**
  - HOW TO CHANGE: Modify Config.REMOTE_MIN_INTERVAL to adjust the anti-spam cooldown; add new names to the Remotes.init function's 'names' list.
  - HOW TO ADD: Invoke Remotes.on(name, validator, handler) from other server modules to register behavior for new remote communication.

## player-data

- **src/server/Modules/PlayerData.luau**
  - HOW TO CHANGE: Adjust START_COINS, AUTOSAVE_SECONDS, SAVE_ENABLED, or DATASTORE_NAME in src/shared/Config/Progress.luau.
  - HOW TO ADD: Use PlayerData.addCoins, PlayerData.addXp, or PlayerData.setUpgradeLevel from other server scripts to modify player progress.
- **src/server/tests/PlayerDataTest.server.luau**
  - HOW TO CHANGE: Adjust START_COINS, AUTOSAVE_SECONDS, SAVE_ENABLED, or DATASTORE_NAME in src/shared/Config/Progress.luau.
  - HOW TO ADD: Use PlayerData.addCoins, PlayerData.addXp, or PlayerData.setUpgradeLevel from other server scripts to modify player progress.

## match-service

- **src/server/MatchService.server.luau**
  - HOW TO CHANGE: Adjust lobby autostart, countdown, results timings, default mode/arena IDs, or state/attribute names in src/shared/Config/Match.luau.
  - HOW TO ADD: Add new modes in src/shared/Catalog/Modes/ or arenas in src/shared/Catalog/Arenas/; MatchService vote resolution and MatchTest catalog checks will pick them up automatically.
- **src/server/tests/MatchTest.server.luau**
  - HOW TO CHANGE: Adjust lobby autostart, countdown, results timings, default mode/arena IDs, or state/attribute names in src/shared/Config/Match.luau.
  - HOW TO ADD: Add new modes in src/shared/Catalog/Modes/ or arenas in src/shared/Catalog/Arenas/; MatchService vote resolution and MatchTest catalog checks will pick them up automatically.

## wave-core-v2

- **src/server/WaveService.server.luau**
  - HOW TO CHANGE: Adjust wave timing values in Config/Wave.luau, mode multipliers or wave lists in Catalog/Modes/, or arena spawns in Catalog/Arenas/; WaveService timing constants are at the top of WaveService.server.luau.
  - HOW TO ADD: Add new modes to Catalog/Modes/ or arenas to Catalog/Arenas/ and WaveService will automatically resolve their wave sequences, multipliers, endless scaling, and arena spawn parts.
- **src/server/tests/CoreTest.server.luau**
  - HOW TO CHANGE: Adjust wave timing values in Config/Wave.luau, mode multipliers or wave lists in Catalog/Modes/, or arena spawns in Catalog/Arenas/; WaveService timing constants are at the top of WaveService.server.luau.
  - HOW TO ADD: Add new modes to Catalog/Modes/ or arenas to Catalog/Arenas/ and WaveService will automatically resolve their wave sequences, multipliers, endless scaling, and arena spawn parts.

## full-run

- **src/server/tests/FullRunTest.server.luau**
  - HOW TO CHANGE: Adjust timeout constants at the top of `src/server/tests/FullRunTest.server.luau` or add/update test assertions inside the three test functions.

## lobby-ui

- **src/client/LobbyUi.client.luau**
  - HOW TO CHANGE: Edit Config values for names, texts, and timing in the respective Config files; modify button styles or sliding duration in the script; add new mode/arena entries to their catalogs for automatic button generation. The PANEL_SLIDE_SECONDS value is read from Config.Match.luau.
  - HOW TO ADD: Add new mode/arena entries to src/shared/Catalog/Modes/ or src/shared/Catalog/Arenas/; buttons are created dynamically from the catalog entries.

## Four levels of change

1. Values: edit a file in the Config folder.
2. Content: add or edit one file in a catalog folder.
3. Variants: add or edit one file in the Variants folder.
4. Core: change a core script.
