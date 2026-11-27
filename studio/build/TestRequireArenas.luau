-- Edit-mode check: a build script may require a Rojo-synced module read-only.
-- Run with execute_luau, datamodel_type "Edit". The tool returns this chunk's return value, not print
-- output, so the verdict is returned as text. Waves exists today and proves the require path; Arenas
-- is checked too once the catalog-arenas task has created src/shared/Catalog/Arenas.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local out = { "TEST_VERSION=2" }

local function childOf(parent, name)
	return parent:WaitForChild(name, 5)
end

local function done()
	local text = table.concat(out, "\n")
	print(text)
	return text
end

local shared = childOf(ReplicatedStorage, "Shared")
if not shared then
	table.insert(out, "ERROR: ReplicatedStorage.Shared not found in Edit mode. Is Rojo synced?")
	return done()
end

local catalog = childOf(shared, "Catalog")
if not catalog then
	table.insert(
		out,
		"ERROR: ReplicatedStorage.Shared.Catalog not found in Edit mode. Is Rojo synced?"
	)
	return done()
end

local waves = childOf(catalog, "Waves")
if not waves then
	table.insert(out, "ERROR: ReplicatedStorage.Shared.Catalog.Waves not found in Edit mode.")
	return done()
end

local okWaves, wavesCatalog = pcall(require, waves)
if not okWaves then
	table.insert(
		out,
		"ERROR: require of ReplicatedStorage.Shared.Catalog.Waves failed: "
			.. tostring(wavesCatalog)
	)
	return done()
end
table.insert(out, "WAVES_COUNT=" .. tostring(wavesCatalog.count()))

local arenas = catalog:FindFirstChild("Arenas")
if not arenas then
	table.insert(out, "ARENAS_PENDING: not created yet (catalog-arenas has not run)")
else
	local okArenas, arenasCatalog = pcall(require, arenas)
	if not okArenas then
		table.insert(
			out,
			"ERROR: require of ReplicatedStorage.Shared.Catalog.Arenas failed: "
				.. tostring(arenasCatalog)
		)
		return done()
	end
	table.insert(out, "ARENAS_COUNT=" .. tostring(arenasCatalog.count()))
	table.insert(out, "ARENAS_HAS_DEFAULT=" .. tostring(arenasCatalog.get("Arena") ~= nil))
end

table.insert(out, "REQUIRE_OK")
return done()
