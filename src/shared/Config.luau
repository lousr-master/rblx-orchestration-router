--!strict

local Config = {
	-- =========================================================================
	-- (a) GAMEPLAY & WAVE SCALING
	-- =========================================================================
	TOTAL_WAVES = 3,
	FIRST_WAVE_DELAY = 2,
	INTERMISSION_SECONDS = 3,
	RESTART_SECONDS = 4,
	BASE_ENEMIES = 3,
	ENEMIES_PER_WAVE = 2,

	-- Workspace Attribute & State Identifiers (shared contract)
	ATTR_WAVE = "Wave",
	ATTR_ENEMIES_LEFT = "EnemiesLeft",
	ATTR_STATE = "State",
	STATE_WAITING = "Waiting",
	STATE_IN_WAVE = "InWave",
	STATE_INTERMISSION = "Intermission",
	STATE_WON = "Won",
	STATE_LOST = "Lost",
	KILL_STAT_NAME = "Kills",

	-- =========================================================================
	-- (b) ENEMIES
	-- =========================================================================
	ENEMY_BASE_HEALTH = 50,
	ENEMY_HEALTH_PER_WAVE = 10,
	ENEMY_SPEED = 10,
	ENEMY_SPEED_PER_WAVE = 1,
	ENEMY_MAX_SPEED = 14,
	ENEMY_REACH = 5,
	ENEMY_DAMAGE = 10,
	ENEMY_ATTACK_COOLDOWN = 1,
	ENEMY_SPAWN_OFFSET = 3.5,
	ENEMY_MAX_SIZE = Vector3.new(12, 14, 12),
	ENEMY_TEMPLATE_FOLDER = "Enemies",
	ENEMY_FOLDER_NAME = "Enemies",
	ENEMY_TAG = "Enemy",

	Enemy = {
		Color = Color3.fromRGB(150, 50, 50),
		HeadColor = Color3.fromRGB(190, 70, 70),
		LimbColor = Color3.fromRGB(105, 35, 35),
		EyeColor = Color3.fromRGB(255, 225, 90),
		Material = "Neon",
		EyeMaterial = "Neon",
		HitFlashDuration = 0.1,
		HitFlashColor = Color3.fromRGB(255, 255, 255),
		TorsoSize = Vector3.new(2.2, 2.6, 1.3),
		HeadSize = Vector3.new(1.4, 1.4, 1.4),
		ArmSize = Vector3.new(0.75, 2.2, 0.75),
		LegSize = Vector3.new(0.9, 2.1, 0.9),
		EyeSize = Vector3.new(0.26, 0.2, 0.14),
		SpawnOffsetSpacing = 3.5,
		HealthBarSize = UDim2.fromOffset(72, 10),
		HealthBarOffset = Vector3.new(0, 3.2, 0),
		HealthBarBgColor = Color3.fromRGB(32, 34, 40),
		HealthBarFillColor = Color3.fromRGB(220, 60, 60),
	},

	-- =========================================================================
	-- (c) WEAPONS / SWORD
	-- =========================================================================
	SWORD_DAMAGE = 25,
	SWORD_RANGE = 8,
	SWORD_COOLDOWN = 0.5,
	-- Handle is built vertically (+Y = blade tip); tilting -15 deg around X aims the blade forward in-hand
	SWORD_GRIP = CFrame.new(0, -0.5, 0) * CFrame.Angles(math.rad(-15), 0, 0),
	SWORD_GRIP_TOLERANCE = 0.5,
	WEAPONS_FOLDER_NAME = "Weapons",

	Sword = {
		HitFlashDuration = 0.05,
		HitFlashColor = Color3.fromRGB(255, 255, 255),
		SparkDuration = 0.2,
		SparkCount = 6,
		SparkSize = Vector3.new(0.25, 0.25, 0.25),
		SparkColor = Color3.fromRGB(255, 220, 80),
		SparkSpeed = 14,
		HitColor = Color3.fromRGB(255, 255, 0),
		HandleColor = Color3.fromRGB(92, 60, 38),
		GuardColor = Color3.fromRGB(212, 175, 70),
		BladeColor = Color3.fromRGB(205, 218, 232),
		EdgeColor = Color3.fromRGB(165, 225, 255),
		HandleSize = Vector3.new(0.32, 1.1, 0.32),
		GuardSize = Vector3.new(1.15, 0.22, 0.38),
		BladeSize = Vector3.new(0.18, 3.2, 0.42),
		PommelSize = Vector3.new(0.42, 0.3, 0.42),
	},

	-- Optional ServerStorage Template Names
	Templates = {
		Sword = "Sword",
		Enemy = "Enemy",
	},

	-- =========================================================================
	-- (d) ARENA & LIGHTING
	-- =========================================================================
	PLAYER_SPAWN_NAME = "PlayerSpawn",
	SPAWNS_FOLDER_NAME = "EnemySpawns",
	ENEMY_SPAWN_TAG = "EnemySpawn",

	Arena = {
		Name = "Arena",
		FloorName = "Floor",
		FloorSize = Vector3.new(120, 4, 120),
		FloorPosition = Vector3.new(0, -2, 0),
		FloorColor = Color3.fromRGB(80, 84, 94),
		FloorMaterial = Enum.Material.Cobblestone,
		WallHeight = 14,
		WallThickness = 4,
		WallColor = Color3.fromRGB(62, 66, 76),
		WallMaterial = Enum.Material.Concrete,
		PillarSize = Vector3.new(7, 20, 7),
		PillarColor = Color3.fromRGB(98, 102, 114),
		PillarCapColor = Color3.fromRGB(190, 150, 72),
		PillarMaterial = Enum.Material.Concrete,
		CenterRingRadius = 18,
		CenterRingThickness = 1.2,
		CenterRingColor = Color3.fromRGB(115, 132, 155),
		PlayerSpawnSize = Vector3.new(10, 1, 10),
		PlayerSpawnColor = Color3.fromRGB(70, 145, 205),
		EnemySpawnRadius = 42,
		EnemySpawnCount = 6,
		EnemySpawnSize = Vector3.new(6, 0.6, 6),
		EnemySpawnColor = Color3.fromRGB(185, 65, 65),
	},

	Lighting = {
		Brightness = 2.2,
		ClockTime = 14.5,
		GeographicLatitude = 35,
		Ambient = Color3.fromRGB(95, 102, 118),
		OutdoorAmbient = Color3.fromRGB(132, 140, 158),
		ColorShift_Top = Color3.fromRGB(255, 245, 225),
		FogStart = 120,
		FogEnd = 450,
		FogColor = Color3.fromRGB(165, 178, 198),
	},

	-- =========================================================================
	-- (e) HUD
	-- =========================================================================
	HUD_NAME = "WaveHud",
	HUD_WAVE_LABEL = "WaveLabel",
	HUD_ENEMIES_LABEL = "EnemiesLabel",
	HUD_STATUS_LABEL = "StatusLabel",

	Hud = {
		PanelName = "HudPanel",
		PanelSize = UDim2.fromOffset(420, 84),
		PanelPosition = UDim2.new(0.5, 0, 0, 14),
		PanelAnchorPoint = Vector2.new(0.5, 0),
		PanelColor = Color3.fromRGB(22, 26, 34),
		PanelTransparency = 0.18,
		PanelStrokeColor = Color3.fromRGB(95, 120, 160),
		PanelStrokeThickness = 2,
		PanelCornerRadius = UDim.new(0, 10),
		Font = Enum.Font.GothamBold,
		WaveTextColor = Color3.fromRGB(240, 244, 250),
		EnemiesTextColor = Color3.fromRGB(255, 145, 120),
		StatusTextColor = Color3.fromRGB(160, 215, 255),
		StatusWonColor = Color3.fromRGB(120, 245, 145),
		StatusLostColor = Color3.fromRGB(255, 105, 105),
		StatusTexts = {
			Waiting = "Get Ready...",
			InWave = "Fight!",
			Intermission = "Next Wave Soon...",
			Won = "Victory! All Waves Cleared",
			Lost = "Defeat! Restarting...",
		},
	},

	-- =========================================================================
	-- (f) ANIMATIONS & FEEL
	-- =========================================================================
	Animation = {
		SwordWindupTime = 0.06,
		SwordSlashTime = 0.12,
		SwordReturnTime = 0.16,
		SwordWindupAngle = -35,
		SwordSlashAngle = 115,
		SwordReturnAngle = 0,
		SlashArcSize = Vector3.new(5.5, 0.25, 4.5),
		SlashArcColor = Color3.fromRGB(185, 235, 255),
		SlashArcDuration = 0.18,
		EnemyWalkStrideSpeed = 8,
		EnemyWalkStrideAngle = 28,
		EnemyAttackLungeDuration = 0.18,
		EnemyAttackLungeAngle = 45,
		EnemyDeathFadeDuration = 0.45,
		EnemyCorpseLifetime = 0.6,
	},
}

export type Config = typeof(Config)

return Config
