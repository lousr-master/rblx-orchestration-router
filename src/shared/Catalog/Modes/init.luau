--!strict
--[[
FILE: src/shared/Catalog/Modes/init.luau
OWNER TASK: catalog-modes
KIND: core
PURPOSE: Generated module.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit this file or its Config values.
HOW TO ADD: none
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
			all = function()
				return {}
			end,
			count = function()
				return 0
			end,
		}
	end

	-- Build a set of valid wave ids from the wave catalog for validation
	local validWaveIds = {}
	if success then
		for _, wave in ipairs(waveCatalog.all()) do
			if wave and wave.id then
				validWaveIds[wave.id] = true
			end
		end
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

			-- Validate waveIds (must be a table)
			if not entry.waveIds or type(entry.waveIds) ~= "table" then
				warn(string.format("%s: missing or invalid 'waveIds' field", child.Name))
				continue
			end

			-- Resolve waveIds: if empty, use all from wave catalog sorted by order; if non-empty, validate each exists
			local resolvedWaveIds = {}
			if #entry.waveIds == 0 then
				-- Empty list: replace with all wave ids from wave catalog sorted by 'order'
				if success then
					local allWaves = waveCatalog.all()
					table.sort(allWaves, function(a, b)
						return (a.order or 0) < (b.order or 0)
					end)
					for _, wave in ipairs(allWaves) do
						table.insert(resolvedWaveIds, wave.id)
					end
				end
			else
				-- Non-empty: validate each id exists in wave catalog
				local waveIdsValid = true
				for _, waveId in ipairs(entry.waveIds) do
					if not validWaveIds[waveId] then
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
				resolvedWaveIds = entry.waveIds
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

			-- Validate endless (must be boolean)
			if type(entry.endless) ~= "boolean" then
				warn(string.format("%s: 'endless' must be a boolean", child.Name))
				continue
			end

			-- Merge resolved waveIds into entry
			entry.waveIds = resolvedWaveIds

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
