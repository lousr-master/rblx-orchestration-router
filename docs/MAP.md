# Project Map

Generated: 2026-11-27 12:31:50

## Files

| Path | KIND | Owner Task | PURPOSE |
| --- | --- | --- | --- |
| studio/build/WorldBuild.luau | build | world-build-v2 | Builds the lobby, per-entry arena models, weapon Tools, and wave HUD in Studio Edit mode and verifies the built world against Config and Catalog modules in playtest. |
| src/shared/Catalog/Arenas/Arena.luau | catalog | catalog-arenas | Create the Arenas catalog with one Arena entry (id 'Arena', displayName 'Courtyard', sizeX 120, sizeZ 120, wallHeight 20, dark gray floor, lighter gray wall, enemySpawnCount 6, empty props list) and a loader/validator following the same interface as other catalog loaders. |
| src/shared/Catalog/Enemies/Chaser.luau | catalog | catalog-enemies | Provides the enemy catalog loader and enemy entries (Chaser and Shooter). |
| src/shared/Catalog/Enemies/Shooter.luau | catalog | catalog-enemies | Provides the enemy catalog loader and enemy entries (Chaser and Shooter). |
| src/shared/Catalog/Modes/Normal.luau | catalog | catalog-modes | Generated module. |
| src/shared/Catalog/Waves/Wave1.luau | catalog | catalog-waves | Provides the wave catalog system for Wave Survival template with loader and three default wave entries (Wave1: 3 Chasers, Wave2: 5 Chasers with increased health/speed, Wave3: 5 Chasers and 2 Shooters with further increased health/speed). |
| src/shared/Catalog/Waves/Wave2.luau | catalog | catalog-waves | Provides the wave catalog system for Wave Survival template with loader and three default wave entries (Wave1: 3 Chasers, Wave2: 5 Chasers with increased health/speed, Wave3: 5 Chasers and 2 Shooters with further increased health/speed). |
| src/shared/Catalog/Waves/Wave3.luau | catalog | catalog-waves | Provides the wave catalog system for Wave Survival template with loader and three default wave entries (Wave1: 3 Chasers, Wave2: 5 Chasers with increased health/speed, Wave3: 5 Chasers and 2 Shooters with further increased health/speed). |
| src/shared/Catalog/Weapons/Sword.luau | catalog | catalog-weapons | Weapons catalog for Wave Survival template - provides loader that automatically discovers weapon entries and two entries (Sword with FrontArc variant, Whirl with Spin variant). |
| src/shared/Catalog/Weapons/Whirl.luau | catalog | catalog-weapons | Weapons catalog for Wave Survival template - provides loader that automatically discovers weapon entries and two entries (Sword with FrontArc variant, Whirl with Spin variant). |
| src/client/CombatFeedback.client.luau | core | weapon-combat | Implements server-side weapon combat logic, player leaderstats Kills tracking, client combat hit visual feedback (highlights and hitmarker), and the CombatTest validation suite. |
| src/client/LobbyUi.client.luau | core | lobby-ui | Creates a lobby UI LocalScript that displays a ready button, mode/arena selection buttons, countdown text, and notify messages, sliding in/out from the screen edge using TweenService when showing/hiding. |
| src/client/WaveHud.client.luau | core | wave-hud | Client-side HUD script that displays wave number, enemies remaining, and game status by reading Workspace attributes and Config values. |
| src/server/CombatService.server.luau | core | weapon-combat | Implements server-side weapon combat logic, player leaderstats Kills tracking, client combat hit visual feedback (highlights and hitmarker), and the CombatTest validation suite. |
| src/server/MatchService.server.luau | core | match-service | Implements the server-side match flow (Lobby, Starting countdown, Round, Results) with remote voting/ready handlers and a playtest suite for match startup and mode/arena catalog validation. |
| src/server/Modules/PlayerData.luau | core | player-data | Implements player profile management with DataStore persistence, attribute mirroring, and safe retry logic. |
| src/server/Modules/Remotes.luau | core | remotes | Implements the Remotes module for server-side communication handling, including initialization, validation, rate-limiting, and dispatching. |
| src/server/WaveService.server.luau | core | wave-core-v2 | Reworks WaveService to run mode-driven waves in the chosen arena synchronized with MatchService's MatchState, and updates CoreTest to validate wave start, enemy counts, kill tracking, and enemy chasing. |
| src/shared/Catalog/Arenas/init.luau | core | catalog-arenas | Create the Arenas catalog with one Arena entry (id 'Arena', displayName 'Courtyard', sizeX 120, sizeZ 120, wallHeight 20, dark gray floor, lighter gray wall, enemySpawnCount 6, empty props list) and a loader/validator following the same interface as other catalog loaders. |
| src/shared/Catalog/Enemies/init.luau | core | catalog-enemies | Provides the enemy catalog loader and enemy entries (Chaser and Shooter). |
| src/shared/Catalog/Modes/init.luau | core | catalog-modes | Generated module. |
| src/shared/Catalog/Waves/init.luau | core | catalog-waves | Provides the wave catalog system for Wave Survival template with loader and three default wave entries (Wave1: 3 Chasers, Wave2: 5 Chasers with increased health/speed, Wave3: 5 Chasers and 2 Shooters with further increased health/speed). |
| src/shared/Catalog/Weapons/init.luau | core | catalog-weapons | Weapons catalog for Wave Survival template - provides loader that automatically discovers weapon entries and two entries (Sword with FrontArc variant, Whirl with Spin variant). |
| src/shared/Config/init.luau | core | config | Provides centralized gameplay configuration for the Wave Survival template, defining shared instance names, tags, attributes, state strings, wave timing values, and combat parameters that all other modules read. |
| src/shared/EnemyFactory.luau | core | enemy-factory | Implements EnemyFactory to create enemy Models from catalog data with wave modifiers, supporting both procedural default looks and custom models from ServerStorage. |
| src/shared/Variants/init.luau | core | variants-weapon | Implements the Variants registry to load behavior modules by ID and provides weapon targeting logic for FrontArc (cone) and Spin (radial) attacks. |
| src/server/tests/CombatTest.server.luau | test | weapon-combat | Implements server-side weapon combat logic, player leaderstats Kills tracking, client combat hit visual feedback (highlights and hitmarker), and the CombatTest validation suite. |
| src/server/tests/CoreTest.server.luau | test | wave-core-v2 | Reworks WaveService to run mode-driven waves in the chosen arena synchronized with MatchService's MatchState, and updates CoreTest to validate wave start, enemy counts, kill tracking, and enemy chasing. |
| src/server/tests/EnemyFactoryTest.server.luau | test | enemy-factory | Implements EnemyFactory to create enemy Models from catalog data with wave modifiers, supporting both procedural default looks and custom models from ServerStorage. |
| src/server/tests/FullRunTest.server.luau | test | full-run | Implements the full-run integration test script verifying wave victory, match restart into the next round, and player wipe loss. |
| src/server/tests/MatchTest.server.luau | test | match-service | Implements the server-side match flow (Lobby, Starting countdown, Round, Results) with remote voting/ready handlers and a playtest suite for match startup and mode/arena catalog validation. |
| src/server/tests/PlayerDataTest.server.luau | test | player-data | Implements player profile management with DataStore persistence, attribute mirroring, and safe retry logic. |
| src/server/tests/RemotesTest.server.luau | test | remotes | Implements the Remotes module for server-side communication handling, including initialization, validation, rate-limiting, and dispatching. |
| src/server/tests/TemplateTest.server.luau | test | template-test | Template test script that validates catalog entries and variant targeting logic, printing PIPELINE_PASS for each test and PIPELINE_DONE at the end. |
| src/server/tests/VariantEnemyTest.server.luau | test | variants-enemy | Implements Chase and Shoot enemy AI variants and a test script to verify movement and combat logic. |
| src/server/tests/WorldTest.server.luau | test | world-build-v2 | Builds the lobby, per-entry arena models, weapon Tools, and wave HUD in Studio Edit mode and verifies the built world against Config and Catalog modules in playtest. |
| src/shared/Config/Combat.luau | values | config | Provides centralized gameplay configuration for the Wave Survival template, defining shared instance names, tags, attributes, state strings, wave timing values, and combat parameters that all other modules read. |
| src/shared/Config/Match.luau | values | config-large | Provides three foundational Config modules (Match, Remotes, Progress) with exact shared names, attribute strings, and rate values required by the config-large slice, enabling match flow, client-server remotes, and player progression saving for the Wave Survival template. |
| src/shared/Config/Progress.luau | values | config-large | Provides three foundational Config modules (Match, Remotes, Progress) with exact shared names, attribute strings, and rate values required by the config-large slice, enabling match flow, client-server remotes, and player progression saving for the Wave Survival template. |
| src/shared/Config/Remotes.luau | values | config-large | Provides three foundational Config modules (Match, Remotes, Progress) with exact shared names, attribute strings, and rate values required by the config-large slice, enabling match flow, client-server remotes, and player progression saving for the Wave Survival template. |
| src/shared/Config/Shared.luau | values | config | Provides centralized gameplay configuration for the Wave Survival template, defining shared instance names, tags, attributes, state strings, wave timing values, and combat parameters that all other modules read. |
| src/shared/Config/Wave.luau | values | config | Provides centralized gameplay configuration for the Wave Survival template, defining shared instance names, tags, attributes, state strings, wave timing values, and combat parameters that all other modules read. |
| src/shared/Variants/Chase.luau | variant | variants-enemy | Implements Chase and Shoot enemy AI variants and a test script to verify movement and combat logic. |
| src/shared/Variants/FrontArc.luau | variant | variants-weapon | Implements the Variants registry to load behavior modules by ID and provides weapon targeting logic for FrontArc (cone) and Spin (radial) attacks. |
| src/shared/Variants/Shoot.luau | variant | variants-enemy | Implements Chase and Shoot enemy AI variants and a test script to verify movement and combat logic. |
| src/shared/Variants/Spin.luau | variant | variants-weapon | Implements the Variants registry to load behavior modules by ID and provides weapon targeting logic for FrontArc (cone) and Spin (radial) attacks. |

## Config Names

- ARENAS_FOLDER_NAME (src/shared/Config/Match.luau): src/server/MatchService.server.luau, src/server/WaveService.server.luau, src/server/tests/WorldTest.server.luau
- ARENA_NAME (src/shared/Config/Shared.luau): src/server/WaveService.server.luau
- ARENA_SPACING (src/shared/Config/Match.luau): src/server/tests/WorldTest.server.luau
- ATTR_ARENA_ID (src/shared/Config/Match.luau): src/server/MatchService.server.luau, src/server/WaveService.server.luau, src/server/tests/MatchTest.server.luau
- ATTR_COINS (src/shared/Config/Progress.luau): src/server/Modules/PlayerData.luau, src/server/tests/PlayerDataTest.server.luau
- ATTR_DAMAGE_BUFF (src/shared/Config/Progress.luau): none
- ATTR_DAMAGE_MULT (src/shared/Config/Progress.luau): none
- ATTR_ENEMIES_LEFT (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/WaveService.server.luau, src/server/tests/CoreTest.server.luau, src/server/tests/FullRunTest.server.luau
- ATTR_ENEMY_ID (src/shared/Config/Shared.luau): src/server/WaveService.server.luau, src/server/tests/EnemyFactoryTest.server.luau, src/shared/EnemyFactory.luau
- ATTR_LAST_HIT_BY (src/shared/Config/Progress.luau): none
- ATTR_LEVEL (src/shared/Config/Progress.luau): src/server/Modules/PlayerData.luau, src/server/tests/PlayerDataTest.server.luau
- ATTR_MATCH_STATE (src/shared/Config/Match.luau): src/client/LobbyUi.client.luau, src/server/MatchService.server.luau, src/server/WaveService.server.luau, src/server/tests/MatchTest.server.luau
- ATTR_MODE_ID (src/shared/Config/Match.luau): src/server/MatchService.server.luau, src/server/WaveService.server.luau, src/server/tests/CoreTest.server.luau, src/server/tests/MatchTest.server.luau
- ATTR_READY (src/shared/Config/Match.luau): src/client/LobbyUi.client.luau, src/server/MatchService.server.luau
- ATTR_STATE (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/MatchService.server.luau, src/server/WaveService.server.luau, src/server/tests/CoreTest.server.luau, src/server/tests/FullRunTest.server.luau
- ATTR_VOTE_ARENA (src/shared/Config/Match.luau): src/client/LobbyUi.client.luau, src/server/MatchService.server.luau
- ATTR_VOTE_MODE (src/shared/Config/Match.luau): src/client/LobbyUi.client.luau, src/server/MatchService.server.luau
- ATTR_WAVE (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/WaveService.server.luau, src/server/tests/CoreTest.server.luau, src/server/tests/FullRunTest.server.luau
- ATTR_WAVE_TOTAL (src/shared/Config/Match.luau): src/client/WaveHud.client.luau, src/server/WaveService.server.luau
- ATTR_XP (src/shared/Config/Progress.luau): src/server/Modules/PlayerData.luau, src/server/tests/PlayerDataTest.server.luau
- AUTOSAVE_SECONDS (src/shared/Config/Progress.luau): src/server/Modules/PlayerData.luau
- DATASTORE_NAME (src/shared/Config/Progress.luau): src/server/Modules/PlayerData.luau
- DEFAULT_ARENA (src/shared/Config/Match.luau): src/server/MatchService.server.luau, src/server/WaveService.server.luau, src/server/tests/MatchTest.server.luau
- DEFAULT_MODE (src/shared/Config/Match.luau): src/server/MatchService.server.luau, src/server/WaveService.server.luau, src/server/tests/CoreTest.server.luau, src/server/tests/MatchTest.server.luau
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
- LOBBY_AUTOSTART_SECONDS (src/shared/Config/Match.luau): src/server/MatchService.server.luau
- LOBBY_NAME (src/shared/Config/Match.luau): src/server/MatchService.server.luau, src/server/tests/WorldTest.server.luau
- LOBBY_SIZE_X (src/shared/Config/Match.luau): src/server/tests/WorldTest.server.luau
- LOBBY_SIZE_Z (src/shared/Config/Match.luau): src/server/tests/WorldTest.server.luau
- LOBBY_SPAWN_NAME (src/shared/Config/Match.luau): src/server/MatchService.server.luau, src/server/tests/WorldTest.server.luau
- MATCH_LOBBY (src/shared/Config/Match.luau): src/client/LobbyUi.client.luau, src/server/MatchService.server.luau, src/server/WaveService.server.luau
- MATCH_RESULTS (src/shared/Config/Match.luau): src/server/MatchService.server.luau
- MATCH_ROUND (src/shared/Config/Match.luau): src/server/MatchService.server.luau, src/server/WaveService.server.luau, src/server/tests/MatchTest.server.luau
- MATCH_STARTING (src/shared/Config/Match.luau): src/client/LobbyUi.client.luau, src/server/MatchService.server.luau
- PANEL_SLIDE_SECONDS (src/shared/Config/Match.luau): src/client/LobbyUi.client.luau
- PLAYER_SPAWN_NAME (src/shared/Config/Shared.luau): src/server/MatchService.server.luau, src/server/tests/WorldTest.server.luau
- REMOTES_FOLDER_NAME (src/shared/Config/Remotes.luau): src/client/LobbyUi.client.luau, src/server/Modules/Remotes.luau, src/server/tests/RemotesTest.server.luau
- REMOTE_BUY_UPGRADE (src/shared/Config/Remotes.luau): src/server/Modules/Remotes.luau, src/server/tests/RemotesTest.server.luau
- REMOTE_MIN_INTERVAL (src/shared/Config/Remotes.luau): src/server/Modules/Remotes.luau, src/server/tests/RemotesTest.server.luau
- REMOTE_NOTIFY (src/shared/Config/Remotes.luau): src/client/LobbyUi.client.luau, src/server/Modules/Remotes.luau, src/server/tests/RemotesTest.server.luau
- REMOTE_READY (src/shared/Config/Remotes.luau): src/client/LobbyUi.client.luau, src/server/MatchService.server.luau, src/server/Modules/Remotes.luau, src/server/tests/RemotesTest.server.luau
- REMOTE_SELECT_ARENA (src/shared/Config/Remotes.luau): src/client/LobbyUi.client.luau, src/server/MatchService.server.luau, src/server/Modules/Remotes.luau, src/server/tests/RemotesTest.server.luau
- REMOTE_SELECT_MODE (src/shared/Config/Remotes.luau): src/client/LobbyUi.client.luau, src/server/MatchService.server.luau, src/server/Modules/Remotes.luau, src/server/tests/RemotesTest.server.luau
- RESTART_SECONDS (src/shared/Config/Wave.luau): src/server/tests/FullRunTest.server.luau
- RESULTS_SECONDS (src/shared/Config/Match.luau): src/server/MatchService.server.luau, src/server/tests/FullRunTest.server.luau
- SAVE_ENABLED (src/shared/Config/Progress.luau): src/server/Modules/PlayerData.luau
- STARTING_WEAPONS (src/shared/Config/Combat.luau): src/server/CombatService.server.luau, src/server/tests/CombatTest.server.luau
- START_COINS (src/shared/Config/Progress.luau): src/server/Modules/PlayerData.luau, src/server/tests/PlayerDataTest.server.luau
- START_COUNTDOWN_SECONDS (src/shared/Config/Match.luau): src/client/LobbyUi.client.luau, src/server/MatchService.server.luau
- STATE_INTERMISSION (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/WaveService.server.luau, src/server/tests/FullRunTest.server.luau
- STATE_IN_WAVE (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/WaveService.server.luau, src/server/tests/CoreTest.server.luau, src/server/tests/FullRunTest.server.luau
- STATE_LOST (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/MatchService.server.luau, src/server/WaveService.server.luau, src/server/tests/FullRunTest.server.luau
- STATE_WAITING (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/WaveService.server.luau, src/server/tests/FullRunTest.server.luau
- STATE_WON (src/shared/Config/Shared.luau): src/client/WaveHud.client.luau, src/server/MatchService.server.luau, src/server/WaveService.server.luau, src/server/tests/FullRunTest.server.luau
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

- Arenas (src/shared/Catalog/Arenas): 1 entries
- Enemies (src/shared/Catalog/Enemies): 2 entries
- Modes (src/shared/Catalog/Modes): 1 entries
- Waves (src/shared/Catalog/Waves): 3 entries
- Weapons (src/shared/Catalog/Weapons): 2 entries

## Variants

- Chase.luau: Implements Chase and Shoot enemy AI variants and a test script to verify movement and combat logic.
- FrontArc.luau: Implements the Variants registry to load behavior modules by ID and provides weapon targeting logic for FrontArc (cone) and Spin (radial) attacks.
- Shoot.luau: Implements Chase and Shoot enemy AI variants and a test script to verify movement and combat logic.
- Spin.luau: Implements the Variants registry to load behavior modules by ID and provides weapon targeting logic for FrontArc (cone) and Spin (radial) attacks.

## Tests

- CombatTest.server.luau: Implements server-side weapon combat logic, player leaderstats Kills tracking, client combat hit visual feedback (highlights and hitmarker), and the CombatTest validation suite.
- CoreTest.server.luau: Reworks WaveService to run mode-driven waves in the chosen arena synchronized with MatchService's MatchState, and updates CoreTest to validate wave start, enemy counts, kill tracking, and enemy chasing.
- EnemyFactoryTest.server.luau: Implements EnemyFactory to create enemy Models from catalog data with wave modifiers, supporting both procedural default looks and custom models from ServerStorage.
- FullRunTest.server.luau: Implements the full-run integration test script verifying wave victory, match restart into the next round, and player wipe loss.
- MatchTest.server.luau: Implements the server-side match flow (Lobby, Starting countdown, Round, Results) with remote voting/ready handlers and a playtest suite for match startup and mode/arena catalog validation.
- PlayerDataTest.server.luau: Implements player profile management with DataStore persistence, attribute mirroring, and safe retry logic.
- RemotesTest.server.luau: Implements the Remotes module for server-side communication handling, including initialization, validation, rate-limiting, and dispatching.
- TemplateTest.server.luau: Template test script that validates catalog entries and variant targeting logic, printing PIPELINE_PASS for each test and PIPELINE_DONE at the end.
- VariantEnemyTest.server.luau: Implements Chase and Shoot enemy AI variants and a test script to verify movement and combat logic.
- WorldTest.server.luau: Builds the lobby, per-entry arena models, weapon Tools, and wave HUD in Studio Edit mode and verifies the built world against Config and Catalog modules in playtest.

## Files without a valid header

- studio/build/TestRequireArenas.luau
