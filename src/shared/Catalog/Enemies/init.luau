--!strict
--[[
FILE: src/shared/Catalog/Enemies/init.luau
OWNER TASK: catalog-enemies
KIND: core
PURPOSE: Provides the enemy catalog loader and enemy entries (Chaser and Shooter).
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the -- EDIT: marked values in Chaser.luau or Shooter.luau.
HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Enemies/ with valid entry fields.
]]
local function loadEntries()
	local entries = {}

	for _, child in ipairs(script:GetChildren()) do
		if child:IsA("ModuleScript") and child.Name ~= "init" then
			local ok, entry = pcall(require, child)
			if not ok then
				warn(string.format("Enemy catalog: failed to load %s", child.Name))
				continue
			end

			if not entry.id or type(entry.id) ~= "string" then
				warn(string.format("%s: missing or invalid 'id' field", child.Name))
				continue
			end

			if not entry.variant or type(entry.variant) ~= "string" then
				warn(string.format("%s: missing or invalid 'variant' field", child.Name))
				continue
			end

			if not entry.health or type(entry.health) ~= "number" or entry.health <= 0 then
				warn(string.format("%s: 'health' must be a number above 0", child.Name))
				continue
			end

			if not entry.speed or type(entry.speed) ~= "number" or entry.speed < 0 then
				warn(string.format("%s: 'speed' must be a number >= 0", child.Name))
				continue
			end

			if not entry.style or type(entry.style) ~= "table" then
				warn(string.format("%s: 'style' must be a table", child.Name))
				continue
			end

			if not entry.params or type(entry.params) ~= "table" then
				warn(string.format("%s: 'params' must be a table", child.Name))
				continue
			end

			entries[entry.id] = entry
		end
	end

	local ordered = {}
	for _, entry in pairs(entries) do
		table.insert(ordered, entry)
	end
	table.sort(ordered, function(a, b)
		return (a.id or "") < (b.id or "")
	end)

	return {
		get = function(id: string)
			return entries[id]
		end,
		all = function()
			return ordered
		end,
	}
end

return loadEntries()
