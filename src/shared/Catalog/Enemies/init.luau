--!strict
--[[
FILE: src/shared/Catalog/Enemies/init.luau
OWNER TASK: catalog-enemies
KIND: core
PURPOSE: Provides the enemy catalog loader and two enemy entries (Chaser and Shooter) for the Wave Survival template, with validation and data-driven entries.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the -- EDIT: marked values in each entry file or add new enemy ModuleScripts in the Enemies folder following the entry field format.
HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Enemies/ with the required fields (id, variant, health, speed, style, params); the loader will automatically validate and include it.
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

			-- Validate id
			if not entry.id or type(entry.id) ~= "string" then
				warn(string.format("%s: missing or invalid 'id' field", child.Name))
				continue
			end

			-- Validate variant
			if not entry.variant or type(entry.variant) ~= "string" then
				warn(string.format("%s: missing or invalid 'variant' field", child.Name))
				continue
			end

			-- Validate health (must be number above 0)
			if not entry.health or type(entry.health) ~= "number" or entry.health <= 0 then
				warn(string.format("%s: 'health' must be a number above 0", child.Name))
				continue
			end

			-- Validate speed (must be number >= 0; 0 means stands still)
			if not entry.speed or type(entry.speed) ~= "number" or entry.speed < 0 then
				warn(string.format("%s: 'speed' must be a number >= 0", child.Name))
				continue
			end

			-- Validate style (must be table)
			if not entry.style or type(entry.style) ~= "table" then
				warn(string.format("%s: 'style' must be a table", child.Name))
				continue
			end

			-- Validate params (must be table)
			if not entry.params or type(entry.params) ~= "table" then
				warn(string.format("%s: 'params' must be a table", child.Name))
				continue
			end

			entries[entry.id] = entry
		end
	end

	-- Return in fixed order (sorted by id)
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
