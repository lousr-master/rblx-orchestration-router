# Project Map

Generated: 2026-11-25 11:46:40

## Files

| Path | KIND | Owner Task | PURPOSE |
| --- | --- | --- | --- |
| studio/build/WorldBuild.luau | build | world-build | Creates Studio-built world arena with floor, walls, spawn points, weapon tools, and HUD, plus a test script that validates their existence and configuration. |
| src/shared/Catalog/Enemies/Chaser.luau | catalog | catalog-enemies | Provides the enemy catalog loader and two enemy entries (Chaser and Shooter) for the Wave Survival template, with validation and data-driven entries. |
| src/shared/Catalog/Enemies/Shooter.luau | catalog | catalog-enemies | Provides the enemy catalog loader and two enemy entries (Chaser and Shooter) for the Wave Survival template, with validation and data-driven entries. |
| src/shared/Catalog/Waves/Wave1.luau | catalog | catalog-waves | Provides the wave catalog loader and three wave entries with default values for the Wave Survival template. The loader validates entries against the enemy catalog and sorts by order field. The three wave entries define the default wave progression: Wave 1 (3 Chasers), Wave 2 (5 Chasers with increased health/speed), and Wave 3 (5 Chasers and 2 Shooters with further increased health/speed). |
| src/shared/Catalog/Waves/Wave2.luau | catalog | catalog-waves | Provides the wave catalog loader and three wave entries with default values for the Wave Survival template. The loader validates entries against the enemy catalog and sorts by order field. The three wave entries define the default wave progression: Wave 1 (3 Chasers), Wave 2 (5 Chasers with increased health/speed), and Wave 3 (5 Chasers and 2 Shooters with further increased health/speed). |
| src/shared/Catalog/Waves/Wave3.luau | catalog | catalog-waves | Provides the wave catalog loader and three wave entries with default values for the Wave Survival template. The loader validates entries against the enemy catalog and sorts by order field. The three wave entries define the default wave progression: Wave 1 (3 Chasers), Wave 2 (5 Chasers with increased health/speed), and Wave 3 (5 Chasers and 2 Shooters with further increased health/speed). |
| src/shared/Catalog/Weapons/Sword.luau | catalog | catalog-weapons | Weapons catalog for Wave Survival template - provides loader and two weapon entries (Sword with FrontArc variant, Whirl with Spin variant). |
| src/shared/Catalog/Weapons/Whirl.luau | catalog | catalog-weapons | Weapons catalog for Wave Survival template - provides loader and two weapon entries (Sword with FrontArc variant, Whirl with Spin variant). |
| src/client/CombatFeedback.client.luau | core | weapon-combat | Implements server-side weapon combat logic, player leaderstats Kills tracking, client combat hit visual feedback (highlights and hitmarker), and the CombatTest validation suite. |
| src/client/WaveHud.client.luau | core | wave-hud | Wave HUD client script that reads Workspace attributes and Config values to display wave number, enemies remaining, and game state on the HUD, updating live via attribute change signals. |
| src/server/CombatService.server.luau | core | weapon-combat | Implements server-side weapon combat logic, player leaderstats Kills tracking, client combat hit visual feedback (highlights and hitmarker), and the CombatTest validation suite. |
| src/server/WaveService.server.luau | core | wave-core | Implements the wave state machine (WaveService) and its core test (CoreTest) for the Wave Survival template. |
| src/shared/Catalog/Enemies/init.luau | core | catalog-enemies | Provides the enemy catalog loader and two enemy entries (Chaser and Shooter) for the Wave Survival template, with validation and data-driven entries. |
| src/shared/Catalog/Waves/init.luau | core | catalog-waves | Provides the wave catalog loader and three wave entries with default values for the Wave Survival template. The loader validates entries against the enemy catalog and sorts by order field. The three wave entries define the default wave progression: Wave 1 (3 Chasers), Wave 2 (5 Chasers with increased health/speed), and Wave 3 (5 Chasers and 2 Shooters with further increased health/speed). |
| src/shared/Catalog/Weapons/init.luau | core | catalog-weapons | Weapons catalog for Wave Survival template - provides loader and two weapon entries (Sword with FrontArc variant, Whirl with Spin variant). |
| src/shared/Config/init.luau | core | config | Provides the four Config files for the Wave Survival template, exposing all gameplay values, names, and timing parameters. |
| src/shared/EnemyFactory.luau | core | enemy-factory | Provides the EnemyFactory module that creates enemy models from catalog entries with wave modifiers, and a test script verifying default look creation and custom model cloning. |
| src/shared/Variants/init.luau | core | variants-weapon | Provides the Variants registry module and the two weapon hit style variants (`FrontArc` and `Spin`) for targeting enemies. |
| src/server/tests/CombatTest.server.luau | test | weapon-combat | Implements server-side weapon combat logic, player leaderstats Kills tracking, client combat hit visual feedback (highlights and hitmarker), and the CombatTest validation suite. |
| src/server/tests/CoreTest.server.luau | test | wave-core | Implements the wave state machine (WaveService) and its core test (CoreTest) for the Wave Survival template. |
| src/server/tests/EnemyFactoryTest.server.luau | test | enemy-factory | Provides the EnemyFactory module that creates enemy models from catalog entries with wave modifiers, and a test script verifying default look creation and custom model cloning. |
| src/server/tests/FullRunTest.server.luau | test | full-run | Full game end-to-end test covering win, auto-restart, and loss scenarios for the Wave Survival template. |
| src/server/tests/TemplateTest.server.luau | test | template-test | Generated module. |
| src/server/tests/VariantEnemyTest.server.luau | test | variants-enemy | Implements two enemy behavior variants (Chase and Shoot) and their test script for the Wave Survival template. |
| src/server/tests/WorldTest.server.luau | test | world-build | Creates Studio-built world arena with floor, walls, spawn points, weapon tools, and HUD, plus a test script that validates their existence and configuration. |
| src/shared/Config/Combat.luau | values | config | Provides the four Config files for the Wave Survival template, exposing all gameplay values, names, and timing parameters. |
| src/shared/Config/Shared.luau | values | config | Provides the four Config files for the Wave Survival template, exposing all gameplay values, names, and timing parameters. |
| src/shared/Config/Wave.luau | values | config | Provides the four Config files for the Wave Survival template, exposing all gameplay values, names, and timing parameters. |
| src/shared/Variants/Chase.luau | variant | variants-enemy | Implements two enemy behavior variants (Chase and Shoot) and their test script for the Wave Survival template. |
| src/shared/Variants/FrontArc.luau | variant | variants-weapon | Provides the Variants registry module and the two weapon hit style variants (`FrontArc` and `Spin`) for targeting enemies. |
| src/shared/Variants/Shoot.luau | variant | variants-enemy | Implements two enemy behavior variants (Chase and Shoot) and their test script for the Wave Survival template. |
| src/shared/Variants/Spin.luau | variant | variants-weapon | Provides the Variants registry module and the two weapon hit style variants (`FrontArc` and `Spin`) for targeting enemies. |

## Config Names

- ARENA_NAME (src/shared/Config/Shared.luau): src/server/WaveService.server.luau, src/server/tests/WorldTest.server.luau
- ATTR_ENEMIES_LEFT (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/WaveService.server.luau, src/server/tests/CoreTest.server.luau, src/server/tests/FullRunTest.server.luau
- ATTR_ENEMY_ID (src/shared/Config/Shared.luau): src/server/WaveService.server.luau, src/server/tests/EnemyFactoryTest.server.luau, src/shared/EnemyFactory.luau
- ATTR_STATE (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/WaveService.server.luau, src/server/tests/CoreTest.server.luau, src/server/tests/FullRunTest.server.luau
- ATTR_WAVE (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/WaveService.server.luau, src/server/tests/CoreTest.server.luau, src/server/tests/FullRunTest.server.luau
- ENEMIES_FOLDER_NAME (src/shared/Config/Shared.luau): src/client/CombatFeedback.client.luau, src/server/WaveService.server.luau, src/server/tests/CoreTest.server.luau, src/server/tests/FullRunTest.server.luau
- ENEMIES_LABEL_FORMAT (src/shared/Config/Wave.luau): src/client/WaveHud.client.luau
- ENEMIES_LABEL_NAME (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/tests/WorldTest.server.luau
- ENEMY_MODELS_FOLDER_NAME (src/shared/Config/Shared.luau): src/server/tests/EnemyFactoryTest.server.luau, src/shared/EnemyFactory.luau
- ENEMY_SPAWNS_NAME (src/shared/Config/Shared.luau): src/server/WaveService.server.luau, src/server/tests/WorldTest.server.luau
- FIRST_WAVE_DELAY (src/shared/Config/Wave.luau): src/server/WaveService.server.luau, src/server/tests/FullRunTest.server.luau
- HITMARKER_COLOR (src/shared/Config/Combat.luau): src/client/CombatFeedback.client.luau
- HITMARKER_SECONDS (src/shared/Config/Combat.luau): src/client/CombatFeedback.client.luau
- HITMARKER_SIZE (src/shared/Config/Combat.luau): src/client/CombatFeedback.client.luau
- HIT_FLASH_COLOR (src/shared/Config/Combat.luau): src/client/CombatFeedback.client.luau
- HIT_FLASH_SECONDS (src/shared/Config/Combat.luau): src/client/CombatFeedback.client.luau
- INTERMISSION_SECONDS (src/shared/Config/Wave.luau): src/server/WaveService.server.luau
- KILL_FLASH_COLOR (src/shared/Config/Combat.luau): src/client/CombatFeedback.client.luau
- KILL_FLASH_SECONDS (src/shared/Config/Combat.luau): src/client/CombatFeedback.client.luau
- PLAYER_SPAWN_NAME (src/shared/Config/Shared.luau): src/server/tests/WorldTest.server.luau
- RESTART_SECONDS (src/shared/Config/Wave.luau): src/server/WaveService.server.luau, src/server/tests/FullRunTest.server.luau
- STARTING_WEAPONS (src/shared/Config/Combat.luau): src/server/CombatService.server.luau, src/server/tests/CombatTest.server.luau, src/server/tests/WorldTest.server.luau
- STATE_INTERMISSION (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/WaveService.server.luau, src/server/tests/FullRunTest.server.luau
- STATE_IN_WAVE (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/WaveService.server.luau, src/server/tests/CoreTest.server.luau, src/server/tests/FullRunTest.server.luau
- STATE_LOST (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/WaveService.server.luau, src/server/tests/FullRunTest.server.luau
- STATE_WAITING (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/WaveService.server.luau, src/server/tests/FullRunTest.server.luau
- STATE_WON (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/WaveService.server.luau, src/server/tests/FullRunTest.server.luau
- STATUS_LABEL_NAME (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/tests/WorldTest.server.luau
- STAT_KILLS (src/shared/Config/Shared.luau): src/server/CombatService.server.luau, src/server/WaveService.server.luau, src/server/tests/CombatTest.server.luau
- TAG_ENEMY (src/shared/Config/Shared.luau): src/server/CombatService.server.luau, src/server/tests/CombatTest.server.luau, src/server/tests/EnemyFactoryTest.server.luau, src/shared/EnemyFactory.luau
- TAG_ENEMY_SPAWN (src/shared/Config/Shared.luau): src/server/WaveService.server.luau, src/server/tests/WorldTest.server.luau
- TEXT_INTERMISSION (src/shared/Config/Wave.luau): src/client/WaveHud.client.luau
- TEXT_IN_WAVE (src/shared/Config/Wave.luau): src/client/WaveHud.client.luau
- TEXT_LOST (src/shared/Config/Wave.luau): src/client/WaveHud.client.luau
- TEXT_WAITING (src/shared/Config/Wave.luau): src/client/WaveHud.client.luau
- TEXT_WON (src/shared/Config/Wave.luau): src/client/WaveHud.client.luau
- WAVE_HUD_NAME (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/tests/WorldTest.server.luau
- WAVE_LABEL_FORMAT (src/shared/Config/Wave.luau): src/client/WaveHud.client.luau
- WAVE_LABEL_NAME (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/tests/WorldTest.server.luau
- WEAPONS_FOLDER_NAME (src/shared/Config/Shared.luau): src/server/CombatService.server.luau, src/server/tests/WorldTest.server.luau

## Catalogs

- Enemies (src/shared/Catalog/Enemies): 2 entries
- Waves (src/shared/Catalog/Waves): 3 entries
- Weapons (src/shared/Catalog/Weapons): 2 entries

## Variants

- Chase.luau: Implements two enemy behavior variants (Chase and Shoot) and their test script for the Wave Survival template.
- FrontArc.luau: Provides the Variants registry module and the two weapon hit style variants (`FrontArc` and `Spin`) for targeting enemies.
- Shoot.luau: Implements two enemy behavior variants (Chase and Shoot) and their test script for the Wave Survival template.
- Spin.luau: Provides the Variants registry module and the two weapon hit style variants (`FrontArc` and `Spin`) for targeting enemies.

## Tests

- CombatTest.server.luau: Implements server-side weapon combat logic, player leaderstats Kills tracking, client combat hit visual feedback (highlights and hitmarker), and the CombatTest validation suite.
- CoreTest.server.luau: Implements the wave state machine (WaveService) and its core test (CoreTest) for the Wave Survival template.
- EnemyFactoryTest.server.luau: Provides the EnemyFactory module that creates enemy models from catalog entries with wave modifiers, and a test script verifying default look creation and custom model cloning.
- FullRunTest.server.luau: Full game end-to-end test covering win, auto-restart, and loss scenarios for the Wave Survival template.
- TemplateTest.server.luau: Generated module.
- VariantEnemyTest.server.luau: Implements two enemy behavior variants (Chase and Shoot) and their test script for the Wave Survival template.
- WorldTest.server.luau: Creates Studio-built world arena with floor, walls, spawn points, weapon tools, and HUD, plus a test script that validates their existence and configuration.

## Files without a valid header

none
