--!strict

local Config = {
	GAME_NAME = "WaveSurvival",
	ARENA_NAME = "Arena",
	PLAYER_SPAWN_NAME = "PlayerSpawn",
	SPAWNS_FOLDER_NAME = "EnemySpawns",
	ENEMY_SPAWN_TAG = "EnemySpawn",
	ENEMY_TAG = "Enemy",
	ENEMY_FOLDER_NAME = "Enemies",
	WEAPONS_FOLDER_NAME = "Weapons",
	SWORD_NAME = "Sword",
	HUD_NAME = "WaveHud",
	HUD_WAVE_LABEL = "WaveLabel",
	HUD_ENEMIES_LABEL = "EnemiesLabel",
	HUD_STATUS_LABEL = "StatusLabel",
	KILL_STAT_NAME = "Kills",

	ATTR_WAVE = "Wave",
	ATTR_ENEMIES_LEFT = "EnemiesLeft",
	ATTR_STATE = "State",
	STATE_WAITING = "Waiting",
	STATE_IN_WAVE = "InWave",
	STATE_INTERMISSION = "Intermission",
	STATE_WON = "Won",
	STATE_LOST = "Lost",

	TOTAL_WAVES = 3,
	FIRST_WAVE_DELAY = 2,
	INTERMISSION_SECONDS = 3,
	RESTART_SECONDS = 4,
	BASE_ENEMIES = 3,
	ENEMIES_PER_WAVE = 2,
	ENEMY_BASE_HEALTH = 50,
	ENEMY_HEALTH_PER_WAVE = 10,
	ENEMY_SPEED = 10,
	ENEMY_SPEED_PER_WAVE = 1,
	ENEMY_MAX_SPEED = 14,
	ENEMY_REACH = 5,
	ENEMY_DAMAGE = 10,
	ENEMY_ATTACK_COOLDOWN = 1,
	SWORD_DAMAGE = 25,
	SWORD_RANGE = 8,
	SWORD_COOLDOWN = 0.5,
}

export type Config = typeof(Config)

return Config
