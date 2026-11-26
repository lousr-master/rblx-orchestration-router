--!strict
--[[
FILE: src/shared/Catalog/Modes/init.luau
OWNER TASK: catalog-modes
KIND: core
PURPOSE: Provides a mode catalog with a loader/validator and a single Normal mode entry that references the existing wave entries.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the Normal.luau entry fields or add new mode ModuleScripts in src/shared/Catalog/Modes/ following the same format; the loader will validate ids and field types.
HOW TO ADD: Create a new ModuleScript under src/shared/Catalog/Modes/ with the required entry fields (id, displayName, healthMultiplier, speedMultiplier, damageMultiplier, coinMultiplier, waveIds, endless, endlessGrowth); the loader will automatically include it.
]]
local function loadEntries()
	local entries = {}
	local success, waveCatalog = pcall(
		require,
		game:GetService("ReplicatedStorage")
			:WaitForChild("Shared")
			:WaitForChild("Catalog")
			:WaitForChild("Waves")
	)
	if not success then
		warn("Mode catalog: could not load WaveCatalog; wave id validation disabled")
		waveCatalog = {
			get = function()
				return nil
			end,
		}
	end

	for _, child in ipairs(script:GetChildren()) do
		if child:IsA("ModuleScript") and child.Name ~= "init" then
			local ok, entry = pcall(require, child)
			if not ok then
				warn(string.format("Mode catalog: failed to load %s", child.Name))
				continue
			end

			-- Validate id
			if not entry.id or type(entry.id) ~= "string" then
				warn(string.format("%s: missing or invalid 'id' field", child.Name))
				continue
			end

			-- Validate waveIds (must be a table of strings)
			if not entry.waveIds or type(entry.waveIds) ~= "table" then
				warn(string.format("%s: missing or invalid 'waveIds' field", child.Name))
				continue
			end

			-- Validate each wave id exists in wave catalog
			local waveIdsValid = true
			for _, waveId in ipairs(entry.waveIds) do
				local wave = waveCatalog.get(waveId)
				if not wave then
					warn(
						string.format(
							"%s: waveIds['%s'] wave id not found in wave catalog",
							child.Name,
							waveId
						)
					)
					waveIdsValid = false
					break
				end
			end

			if not waveIdsValid then
				continue
			end

			-- Validate endlessGrowth (must be number >= 0)
			if
				not entry.endlessGrowth
				or type(entry.endlessGrowth) ~= "number"
				or entry.endlessGrowth < 0
			then
				warn(string.format("%s: 'endlessGrowth' must be a number >= 0", child.Name))
				continue
			end

			entries[entry.id] = entry
		end
	end

	-- Return in fixed order (sorted by id for consistency)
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
		count = function()
			return #ordered
		end,
	}
end

return loadEntries()
