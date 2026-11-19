--!strict

local Shared = script.Parent
local Config = require(Shared:WaitForChild("Config"))

local WaveMath = {}

function WaveMath.enemyCount(wave: number): number
	local w = math.max(1, wave)
	return Config.BASE_ENEMIES + math.floor((w - 1) * Config.ENEMIES_PER_WAVE)
end

function WaveMath.enemyHealth(wave: number): number
	local w = math.max(1, wave)
	return Config.ENEMY_BASE_HEALTH + (w - 1) * Config.ENEMY_HEALTH_PER_WAVE
end

function WaveMath.enemySpeed(wave: number): number
	local w = math.max(1, wave)
	return math.min(
		Config.ENEMY_SPEED + (w - 1) * Config.ENEMY_SPEED_PER_WAVE,
		Config.ENEMY_MAX_SPEED
	)
end

return WaveMath
