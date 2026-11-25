--!strict
--[[
FILE: src/shared/Catalog/Waves/init.luau
OWNER TASK: catalog-waves
KIND: core
PURPOSE: Provides the wave catalog loader and three wave entries with default values for the Wave Survival template. The loader validates entries against the enemy catalog and sorts by order field. The three wave entries define the default wave progression: Wave 1 (3 Chasers), Wave 2 (5 Chasers with increased health/speed), and Wave 3 (5 Chasers and 2 Shooters with further increased health/speed).
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the -- EDIT: marked values in any wave entry file, or add new ModuleScript files in src/shared/Catalog/Waves/ following the entry field format. The loader automatically picks up new entries.
HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Waves/ with the required fields (id, order, groups, healthMultiplier, speedMultiplier); the loader will automatically validate and include it. Each groups entry must reference a valid enemy id from the EnemyCatalog.
]]
local function loadEntries()
	local entries = {}
	local success, enemyCatalog = pcall(
		require,
		game:GetService("ReplicatedStorage")
			:WaitForChild("Shared")
			:WaitForChild("Catalog")
			:WaitForChild("Enemies")
	)
	if not success then
		warn("Wave catalog: could not load EnemyCatalog; enemy id validation disabled")
		enemyCatalog = {
			get = function()
				return nil
			end,
		}
	end

	for _, child in ipairs(script:GetChildren()) do
		if child:IsA("ModuleScript") and child.Name ~= "init" then
			local ok, entry = pcall(require, child)
			if not ok then
				warn(string.format("Wave catalog: failed to load %s", child.Name))
				continue
			end

			-- Validate id
			if not entry.id or type(entry.id) ~= "string" then
				warn(string.format("%s: missing or invalid 'id' field", child.Name))
				continue
			end

			-- Validate order (must be a number)
			if not entry.order or type(entry.order) ~= "number" then
				warn(string.format("%s: missing or invalid 'order' field", child.Name))
				continue
			end

			-- Validate groups (must be a table)
			if not entry.groups or type(entry.groups) ~= "table" then
				warn(string.format("%s: missing or invalid 'groups' field", child.Name))
				continue
			end

			-- Validate each group entry
			local groupsValid = true
			for _, group in ipairs(entry.groups) do
				if not group.id or type(group.id) ~= "string" then
					warn(string.format("%s: groups missing or invalid 'id' field", child.Name))
					groupsValid = false
					break
				end
				if not group.count or type(group.count) ~= "number" or group.count <= 0 then
					warn(
						string.format(
							"%s: groups['%s'] 'count' must be a number above 0",
							child.Name,
							group.id
						)
					)
					groupsValid = false
					break
				end
				-- Validate enemy id exists in enemy catalog
				local enemy = enemyCatalog.get(group.id)
				if not enemy then
					warn(
						string.format(
							"%s: groups['%s'] enemy id not found in enemy catalog",
							child.Name,
							group.id
						)
					)
					groupsValid = false
					break
				end
			end

			if not groupsValid then
				continue
			end

			-- Validate healthMultiplier (must be number above 0)
			if
				not entry.healthMultiplier
				or type(entry.healthMultiplier) ~= "number"
				or entry.healthMultiplier <= 0
			then
				warn(string.format("%s: 'healthMultiplier' must be a number above 0", child.Name))
				continue
			end

			-- Validate speedMultiplier (must be number above 0)
			if
				not entry.speedMultiplier
				or type(entry.speedMultiplier) ~= "number"
				or entry.speedMultiplier <= 0
			then
				warn(string.format("%s: 'speedMultiplier' must be a number above 0", child.Name))
				continue
			end

			entries[entry.id] = entry
		end
	end

	-- Return in fixed order (sorted by order)
	local ordered = {}
	for _, entry in pairs(entries) do
		table.insert(ordered, entry)
	end
	table.sort(ordered, function(a, b)
		return (a.order or 0) < (b.order or 0)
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
