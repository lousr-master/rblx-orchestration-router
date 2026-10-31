# Roblox multi-model pipeline

Planner (Claude, in chat) writes spec/SPEC.md, spec/CONTRACT.md and spec/tasks.json with you.
`orchestrate.py` sends each task to the model assigned to it, writes the returned files into
`src/`, checks them, retries failures with the error text, and writes a report.
Rojo syncs `src/` into Studio. A local model using the Studio MCP does the non-file work.

## One-time setup (Windows/macOS/Linux)
1. Install Python 3.9+, git, and Rojo (`rokit` or `aftman` are the usual installers; the Rojo
   Studio plugin is installed from the Rojo docs).
2. Install checkers: `stylua` and `selene` (also via rokit/aftman). Without them nothing is
   verified and the report says so.
3. Run `selene generate-roblox-std` once in this folder (creates `roblox.yml`, git-ignored).
4. Optional type checking: install `luau-analyze` and put Roblox's `globalTypes.d.luau` in this
   folder. Skipped if absent.
5. Copy `.env.example` to `.env` and add your API keys.
6. Edit `pipeline.config.json`: replace every `EDIT-ME` model name. For the local model install
   Ollama or LM Studio and pull a model that fits 8GB VRAM (7B-8B class at 4-bit).
7. `git init`, commit, and back up your .rbxl before the first sync.
8. In this folder run `rojo serve`, then press Connect in the Rojo plugin inside Studio.

## Each round
1. Work with the planner on SPEC.md / CONTRACT.md / tasks.json. Resolve every TODO.
2. `python orchestrate.py --list` then `--dry-run` to see order and prompt sizes.
3. `python orchestrate.py` (add `--task ID` to redo one task, `--force` to redo all).
4. Open `reports/latest.md`. Rojo has already synced the files.
5. Give `reports/<run>/studio_handoff.md` to the local model that has the Studio MCP enabled
   (Studio > Assistant > ... > Manage MCP Servers > Enable Studio as MCP server).
6. Playtest, fill in the "Playtest notes" section of the report, and send it to the planner.

## Limits to remember
- Passing selene/stylua means "parses and lints", not "works". Logic and replication bugs are
  found by playtesting.
- Workers can still use wrong Roblox APIs that the linter does not catch.
- Free API tiers have rate limits and may retain or train on prompts; check each provider.
- Keys live only in `.env`. `reports/` is git-ignored but contains raw model output.
- The MCP can run arbitrary Luau in your open place: use a copy and git.
- Rojo cannot represent everything (terrain, hand-built parts and UI); those go in
  `studio_steps` for the local model or are done by hand.
- Stronger-model review of the report is the real quality gate; do not skip it.
