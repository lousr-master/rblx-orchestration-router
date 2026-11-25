--!strict
--[[
FILE: src/shared/Catalog/Weapons/init.luau
OWNER TASK: catalog-weapons
KIND: core
PURPOSE: Loads and validates weapon entries from ModuleScripts in this folder.
USES: none
VALUES USED: none
HOW TO CHANGE: Add or remove weapon entry ModuleScripts in this folder.
HOW TO ADD: Create a new ModuleScript in src/shared/Catalog/Weapons/ with the entry data.
]]
local Weapons = {}

local function validateEntry(entry: table, scriptName: string): boolean
	local valid: boolean = true

	if not entry.id then
		warn(string.format("Weapon entry in %s: missing required field 'id'", scriptName))
		valid = false
	end

	if not entry.toolName then
		warn(string.format("Weapon entry in %s: missing required field 'toolName'", scriptName))
		valid = false
	end

	if not entry.variant then
		warn(string.format("Weapon entry in %s: missing required field 'variant'", scriptName))
		valid = false
	end

	if not entry.damage or entry.damage <= 0 then
		warn(string.format("Weapon entry %s: damage must be above 0", entry.id or "unknown"))
		valid = false
	end

	if not entry.range or entry.range <= 0 then
		warn(string.format("Weapon entry %s: range must be above 0", entry.id or "unknown"))
		valid = false
	end

	if not entry.cooldown or entry.cooldown <= 0 then
		warn(string.format("Weapon entry %s: cooldown must be above 0", entry.id or "unknown"))
		valid = false
	end

	if entry.toolName and type(entry.toolName) ~= "string" then
		warn(string.format("Weapon entry %s: toolName must be a string", entry.id or "unknown"))
		valid = false
	end

	return valid
end

local function loadEntries()
	local children: { Instance } = script:GetChildren()

	for _, child: Instance in ipairs(children) do
		if child:IsA("ModuleScript") and child.Name ~= "init" then
			local success, entry = pcall(require, child)
			if success and type(entry) == "table" then
				if validateEntry(entry, child.Name) then
					Weapons[entry.id] = entry
				end
			else
				warn(string.format("Weapon entry in %s: could not load or not a table", child.Name))
			end
		end
	end
end

loadEntries()

function Weapons.get(id: string)
	return Weapons[id]
end

function Weapons.all()
	local result: { table } = {}
	for _, entry in pairs(Weapons) do
		table.insert(result, entry)
	end
	table.sort(result, function(a: table, b: table): boolean
		return (a.id or "") < (b.id or "")
	end)
	return result
end

return Weapons
