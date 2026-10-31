# CONTRACT

Every cross-file interface lives here. Workers may only use what is listed. If this file has
TODO markers the orchestrator warns you, because workers will guess and the pieces will not fit.

## Folder layout (matches default.project.json)
- src/shared/*.luau          -> ReplicatedStorage.Shared (ModuleScripts)
- src/server/*.server.luau   -> ServerScriptService.Server (Scripts)
- src/client/*.client.luau   -> StarterPlayerScripts.Client (LocalScripts)

## Modules
| Module | Path | Public API (name, params, returns) | Used by |
|---|---|---|---|
| Config | src/shared/Config.luau | Config.GAME_NAME: string | all |
| TODO | TODO | TODO | TODO |

## Remote events / functions
Created by the server at startup inside ReplicatedStorage.Remotes. Names are exact.
| Name | Type | Direction | Payload | Validation the server must do |
|---|---|---|---|---|
| TODO | RemoteEvent | client -> server | TODO | TODO |

## Data shapes
TODO: Luau type definitions shared by modules, e.g. `export type PlayerState = { ... }`.

## Attributes / tags / folders in Workspace that scripts rely on
TODO: names exactly as they exist in Studio (these are created by studio_steps, not by scripts).

## Naming and style
- PascalCase modules and services, camelCase locals and functions, UPPER_SNAKE constants.
- No globals. No wait()/spawn()/delay(). Services via game:GetService.
