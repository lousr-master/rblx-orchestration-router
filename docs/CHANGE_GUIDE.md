# Change Guide

## config

- **src/shared/Config/Combat.luau**
  - HOW TO CHANGE: Edit values directly in each Config file; all fields have -- EDIT: comments describing meaning, unit, and normal range.
  - HOW TO ADD: Add new Config ModuleScripts to the folder - init.luau merges them automatically. Add new shared names to Shared.luau, new wave timings to Wave.luau, or new combat values to Combat.luau.
- **src/shared/Config/Shared.luau**
  - HOW TO CHANGE: Edit values directly in each Config file; all fields have -- EDIT: comments describing meaning, unit, and normal range.
  - HOW TO ADD: Add new Config ModuleScripts to the folder - init.luau merges them automatically. Add new shared names to Shared.luau, new wave timings to Wave.luau, or new combat values to Combat.luau.
- **src/shared/Config/Wave.luau**
  - HOW TO CHANGE: Edit values directly in each Config file; all fields have -- EDIT: comments describing meaning, unit, and normal range.
  - HOW TO ADD: Add new Config ModuleScripts to the folder - init.luau merges them automatically. Add new shared names to Shared.luau, new wave timings to Wave.luau, or new combat values to Combat.luau.
- **src/shared/Config/init.luau**
  - HOW TO CHANGE: Edit values directly in each Config file; all fields have -- EDIT: comments describing meaning, unit, and normal range.
  - HOW TO ADD: Add new Config ModuleScripts to the folder - init.luau merges them automatically. Add new shared names to Shared.luau, new wave timings to Wave.luau, or new combat values to Combat.luau.

## catalog-enemies

- **src/shared/Catalog/Enemies/Chaser.luau**
  - HOW TO CHANGE: Edit the -- EDIT: marked values in each entry file or add new enemy ModuleScripts in the Enemies folder following the entry field format.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Enemies/ with the required fields (id, variant, health, speed, style, params); the loader will automatically validate and include it.
- **src/shared/Catalog/Enemies/Shooter.luau**
  - HOW TO CHANGE: Edit the -- EDIT: marked values in each entry file or add new enemy ModuleScripts in the Enemies folder following the entry field format.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Enemies/ with the required fields (id, variant, health, speed, style, params); the loader will automatically validate and include it.
- **src/shared/Catalog/Enemies/init.luau**
  - HOW TO CHANGE: Edit the -- EDIT: marked values in each entry file or add new enemy ModuleScripts in the Enemies folder following the entry field format.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Enemies/ with the required fields (id, variant, health, speed, style, params); the loader will automatically validate and include it.

## catalog-weapons

- **src/shared/Catalog/Weapons/Sword.luau**
  - HOW TO CHANGE: Edit -- EDIT: values in each weapon entry file or add new ModuleScript files in src/shared/Catalog/Weapons/; the loader automatically picks them up. To modify validation rules, edit src/shared/Catalog/Weapons/init.luau.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Weapons/ with an entry table containing id, toolName, variant, damage, range, and cooldown fields. The loader will automatically include it.
- **src/shared/Catalog/Weapons/Whirl.luau**
  - HOW TO CHANGE: Edit -- EDIT: values in each weapon entry file or add new ModuleScript files in src/shared/Catalog/Weapons/; the loader automatically picks them up. To modify validation rules, edit src/shared/Catalog/Weapons/init.luau.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Weapons/ with an entry table containing id, toolName, variant, damage, range, and cooldown fields. The loader will automatically include it.
- **src/shared/Catalog/Weapons/init.luau**
  - HOW TO CHANGE: Edit -- EDIT: values in each weapon entry file or add new ModuleScript files in src/shared/Catalog/Weapons/; the loader automatically picks them up. To modify validation rules, edit src/shared/Catalog/Weapons/init.luau.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Weapons/ with an entry table containing id, toolName, variant, damage, range, and cooldown fields. The loader will automatically include it.

## catalog-waves

- **src/shared/Catalog/Waves/Wave1.luau**
  - HOW TO CHANGE: Edit the -- EDIT: marked values in any wave entry file, or add new ModuleScript files in src/shared/Catalog/Waves/ following the entry field format. The loader automatically picks up new entries.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Waves/ with the required fields (id, order, groups, healthMultiplier, speedMultiplier); the loader will automatically validate and include it. Each groups entry must reference a valid enemy id from the EnemyCatalog.
- **src/shared/Catalog/Waves/Wave2.luau**
  - HOW TO CHANGE: Edit the -- EDIT: marked values in any wave entry file, or add new ModuleScript files in src/shared/Catalog/Waves/ following the entry field format. The loader automatically picks up new entries.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Waves/ with the required fields (id, order, groups, healthMultiplier, speedMultiplier); the loader will automatically validate and include it. Each groups entry must reference a valid enemy id from the EnemyCatalog.
- **src/shared/Catalog/Waves/Wave3.luau**
  - HOW TO CHANGE: Edit the -- EDIT: marked values in any wave entry file, or add new ModuleScript files in src/shared/Catalog/Waves/ following the entry field format. The loader automatically picks up new entries.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Waves/ with the required fields (id, order, groups, healthMultiplier, speedMultiplier); the loader will automatically validate and include it. Each groups entry must reference a valid enemy id from the EnemyCatalog.
- **src/shared/Catalog/Waves/init.luau**
  - HOW TO CHANGE: Edit the -- EDIT: marked values in any wave entry file, or add new ModuleScript files in src/shared/Catalog/Waves/ following the entry field format. The loader automatically picks up new entries.
  - HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Waves/ with the required fields (id, order, groups, healthMultiplier, speedMultiplier); the loader will automatically validate and include it. Each groups entry must reference a valid enemy id from the EnemyCatalog.

## variants-weapon

- **src/shared/Variants/FrontArc.luau**
  - HOW TO CHANGE: To alter hit geometry, edit `FrontArc.luau` (for directional cone calculation) or `Spin.luau` (for radial area calculations).
  - HOW TO ADD: Create new variant ModuleScripts inside `src/shared/Variants/`; the `Variants` registry loads them automatically by module file name.
- **src/shared/Variants/Spin.luau**
  - HOW TO CHANGE: To alter hit geometry, edit `FrontArc.luau` (for directional cone calculation) or `Spin.luau` (for radial area calculations).
  - HOW TO ADD: Create new variant ModuleScripts inside `src/shared/Variants/`; the `Variants` registry loads them automatically by module file name.
- **src/shared/Variants/init.luau**
  - HOW TO CHANGE: To alter hit geometry, edit `FrontArc.luau` (for directional cone calculation) or `Spin.luau` (for radial area calculations).
  - HOW TO ADD: Create new variant ModuleScripts inside `src/shared/Variants/`; the `Variants` registry loads them automatically by module file name.

## enemy-factory

- **src/server/tests/EnemyFactoryTest.server.luau**
  - HOW TO CHANGE: Modify createDefaultLook in EnemyFactory.luau to adjust default enemy appearance. Add test cases in EnemyFactoryTest.server.luau for additional style fields.
  - HOW TO ADD: New enemy types only need catalog entries; the factory handles them automatically. Custom models are added to ServerStorage.EnemyModels with the enemy's id as name.
- **src/shared/EnemyFactory.luau**
  - HOW TO CHANGE: Modify createDefaultLook in EnemyFactory.luau to adjust default enemy appearance. Add test cases in EnemyFactoryTest.server.luau for additional style fields.
  - HOW TO ADD: New enemy types only need catalog entries; the factory handles them automatically. Custom models are added to ServerStorage.EnemyModels with the enemy's id as name.

## variants-enemy

- **src/server/tests/VariantEnemyTest.server.luau**
  - HOW TO CHANGE: Edit Chase.luau or Shoot.luau to modify enemy AI logic (movement, targeting, projectile behavior). Adjust test timeouts or distances in VariantEnemyTest.server.luau.
  - HOW TO ADD: Create new variant ModuleScripts in src/shared/Variants/ for additional enemy behaviors; they will be auto-loaded by the Variants registry.
- **src/shared/Variants/Chase.luau**
  - HOW TO CHANGE: Edit Chase.luau or Shoot.luau to modify enemy AI logic (movement, targeting, projectile behavior). Adjust test timeouts or distances in VariantEnemyTest.server.luau.
  - HOW TO ADD: Create new variant ModuleScripts in src/shared/Variants/ for additional enemy behaviors; they will be auto-loaded by the Variants registry.
- **src/shared/Variants/Shoot.luau**
  - HOW TO CHANGE: Edit Chase.luau or Shoot.luau to modify enemy AI logic (movement, targeting, projectile behavior). Adjust test timeouts or distances in VariantEnemyTest.server.luau.
  - HOW TO ADD: Create new variant ModuleScripts in src/shared/Variants/ for additional enemy behaviors; they will be auto-loaded by the Variants registry.

## template-test

- **src/server/tests/TemplateTest.server.luau**
  - HOW TO CHANGE: Edit this file or its Config values.

## world-build

- **src/server/tests/WorldTest.server.luau**
  - HOW TO CHANGE: Edit WorldBuild.luau for arena geometry, tool sizes/colors, and HUD layout; edit Config files for names and timing values. Add new weapon entries to the Catalog and corresponding Tool creation in the build script.
  - HOW TO ADD: Add new test functions in WorldTest.server.luau following the same pattern; add new arena parts in WorldBuild.luau; add new weapon catalog entries.
- **studio/build/WorldBuild.luau**
  - HOW TO CHANGE: Edit WorldBuild.luau for arena geometry, tool sizes/colors, and HUD layout; edit Config files for names and timing values. Add new weapon entries to the Catalog and corresponding Tool creation in the build script.
  - HOW TO ADD: Add new test functions in WorldTest.server.luau following the same pattern; add new arena parts in WorldBuild.luau; add new weapon catalog entries.

## wave-core

- **src/server/WaveService.server.luau**
  - HOW TO CHANGE: Modify WaveService timings (FIRST_WAVE_DELAY, INTERMISSION_SECONDS, RESTART_SECONDS) in Config/Wave.luau. Adjust spawning logic or enemy AI loop interval in WaveService. Update test timeouts or assertions in CoreTest.
  - HOW TO ADD: New wave entries are added via Catalog/Waves; WaveService automatically picks them up. New enemy behaviors require a variant in Variants/ and an enemy entry referencing it.
- **src/server/tests/CoreTest.server.luau**
  - HOW TO CHANGE: Modify WaveService timings (FIRST_WAVE_DELAY, INTERMISSION_SECONDS, RESTART_SECONDS) in Config/Wave.luau. Adjust spawning logic or enemy AI loop interval in WaveService. Update test timeouts or assertions in CoreTest.
  - HOW TO ADD: New wave entries are added via Catalog/Waves; WaveService automatically picks them up. New enemy behaviors require a variant in Variants/ and an enemy entry referencing it.

## weapon-combat

- **src/client/CombatFeedback.client.luau**
  - HOW TO CHANGE: To add new starting weapons or tune attack properties, modify `Config.STARTING_WEAPONS` or weapon catalog entries. Visual flash timings and hitmarker appearance can be tuned in `Config.Combat`.
  - HOW TO ADD: To add weapon types with custom attack shapes, add variant definitions under `src/shared/Variants/` and reference them in weapon catalog entries.
- **src/server/CombatService.server.luau**
  - HOW TO CHANGE: To add new starting weapons or tune attack properties, modify `Config.STARTING_WEAPONS` or weapon catalog entries. Visual flash timings and hitmarker appearance can be tuned in `Config.Combat`.
  - HOW TO ADD: To add weapon types with custom attack shapes, add variant definitions under `src/shared/Variants/` and reference them in weapon catalog entries.
- **src/server/tests/CombatTest.server.luau**
  - HOW TO CHANGE: To add new starting weapons or tune attack properties, modify `Config.STARTING_WEAPONS` or weapon catalog entries. Visual flash timings and hitmarker appearance can be tuned in `Config.Combat`.
  - HOW TO ADD: To add weapon types with custom attack shapes, add variant definitions under `src/shared/Variants/` and reference them in weapon catalog entries.

## wave-hud

- **src/client/WaveHud.client.luau**
  - HOW TO CHANGE: Edit Config files (Config/Wave.luau for texts/format, Config/Shared.luau for label instance names) to customize HUD; no script logic changes required.
  - HOW TO ADD: Add new game state texts and label formats to Config.Wave, and extend the state-to-text mapping in this script if new states are introduced.

## full-run

- **src/server/tests/FullRunTest.server.luau**
  - HOW TO CHANGE: Modify timeouts (90s win, RESTART_SECONDS+6 restart, FIRST_WAVE_DELAY+8 next wave, 6s loss) or assertions in the three test functions.
  - HOW TO ADD: N/A - this is the final integration test; new gameplay features should add their own test scripts.

## Four levels of change

1. Values: edit a file in the Config folder.
2. Content: add or edit one file in a catalog folder.
3. Variants: add or edit one file in the Variants folder.
4. Core: change a core script.
