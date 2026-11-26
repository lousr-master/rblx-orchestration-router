--!strict
--[[
FILE: src/shared/Catalog/Arenas/init.luau
OWNER TASK: catalog-arenas
KIND: core
PURPOSE: Create the Arenas catalog with one Arena entry (id 'Arena', displayName 'Courtyard', sizeX 120, sizeZ 120, wallHeight 20, dark gray floor, lighter gray wall, enemySpawnCount 6, empty props list) and a loader/validator following the same interface as other catalog loaders.
USES: none
VALUES USED: none
HOW TO CHANGE: Edit the individual fields in Arena.luau (marked with -- EDIT: comments); to add more arena entries, add new ModuleScript files in src/shared/Catalog/Arenas/ following the same entry format.
HOW TO ADD: Add a new ModuleScript in src/shared/Catalog/Arenas/ with a unique id, and the loader in init.luau will automatically include it via GetChildren; validateEntry will check its fields.
]]
-- Arenas folder in ReplicatedStorage
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Arenas =
	ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Catalog"):WaitForChild("Arenas")
-- Loader and validator for arena catalog entries
local ArenasCatalog = {}
-- get(id) returns the entry or nil
function ArenasCatalog.get(id: string)
	local entryScript = Arenas:FindFirstChild(id)
	if entryScript and entryScript:IsA("ModuleScript") then
		local ok, entry = pcall(require, entryScript)
		if ok then
			return entry
		end
	end
	return nil
end
-- all() returns a list in a fixed order (by file name order)
function ArenasCatalog.all()
	local result = {}
	local entries = Arenas:GetChildren()
	table.sort(entries, function(a, b)
		return tostring(a.Name) < tostring(b.Name)
	end)
	for _, entryScript in ipairs(entries) do
		if entryScript:IsA("ModuleScript") then
			local ok, entry = pcall(require, entryScript)
			if ok and entry then
				table.insert(result, entry)
			end
		end
	end
	return result
end
-- count() returns the number of entries
function ArenasCatalog.count()
	return #ArenasCatalog.all()
end
-- Validate an arena entry. Prints one clear message with the file name and bad field.
local function validateEntry(entry: table, fileName: string)
	if not entry then
		return
	end
	-- Check required fields and types
	if type(entry.id) ~= "string" then
		warn(string.format("Arenas: %s - field 'id' must be a string", fileName))
		return
	end
	if type(entry.displayName) ~= "string" then
		warn(string.format("Arenas: %s - field 'displayName' must be a string", fileName))
		return
	end
	if type(entry.sizeX) ~= "number" then
		warn(string.format("Arenas: %s - field 'sizeX' must be a number", fileName))
		return
	end
	if type(entry.sizeZ) ~= "number" then
		warn(string.format("Arenas: %s - field 'sizeZ' must be a number", fileName))
		return
	end
	if type(entry.wallHeight) ~= "number" then
		warn(string.format("Arenas: %s - field 'wallHeight' must be a number", fileName))
		return
	end
	if typeof(entry.floorColor) ~= "Color3" then
		warn(string.format("Arenas: %s - field 'floorColor' must be a Color3", fileName))
		return
	end
	if typeof(entry.wallColor) ~= "Color3" then
		warn(string.format("Arenas: %s - field 'wallColor' must be a Color3", fileName))
		return
	end
	if type(entry.enemySpawnCount) ~= "number" then
		warn(string.format("Arenas: %s - field 'enemySpawnCount' must be a number", fileName))
		return
	end
	-- Check enemySpawnCount is a whole number from 1 to 12
	if math.floor(entry.enemySpawnCount) ~= entry.enemySpawnCount then
		warn(string.format("Arenas: %s - field 'enemySpawnCount' must be a whole number", fileName))
		return
	end
	if entry.enemySpawnCount < 1 or entry.enemySpawnCount > 12 then
		warn(
			string.format("Arenas: %s - field 'enemySpawnCount' must be between 1 and 12", fileName)
		)
		return
	end
	if type(entry.props) ~= "table" then
		warn(string.format("Arenas: %s - field 'props' must be a table", fileName))
		return
	end
end
-- Load and validate all entries
for _, entryScript in ipairs(Arenas:GetChildren()) do
	if entryScript:IsA("ModuleScript") then
		local ok, entry = pcall(require, entryScript)
		if ok and entry then
			validateEntry(entry, entryScript.Name)
		end
	end
end
return ArenasCatalog
