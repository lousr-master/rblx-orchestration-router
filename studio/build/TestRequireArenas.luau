-- Test script to verify whether Edit mode can require Rojo-synced modules in ReplicatedStorage.Shared
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Shared = ReplicatedStorage:WaitForChild("Shared", 5)
if not Shared then
	error("ReplicatedStorage.Shared not found in Edit mode")
end
local Catalog = Shared:WaitForChild("Catalog", 5)
if not Catalog then
	error("ReplicatedStorage.Shared.Catalog not found in Edit mode")
end
local ArenasMod = Catalog:WaitForChild("Arenas", 5)
if not ArenasMod then
	error("ReplicatedStorage.Shared.Catalog.Arenas not found in Edit mode")
end
local Arenas = require(ArenasMod)
print("ARENAS_COUNT=" .. tostring(Arenas.count and Arenas.count() or #Arenas.all()))
print("BUILD_OK")
