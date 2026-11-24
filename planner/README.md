# planner/

A premade kit that turns an idea into the three files the pipeline needs (spec/SPEC.md, spec/CONTRACT.md, spec/tasks.json). It works with any model.

Files
- PLANNER.md: the prompt. It contains the pipeline rules, the task format, the default architecture, known traps, a self-check and the output format.
- BRIEF_TEMPLATE.md: an optional one-page form for your idea.
- GAME_STATE.md: what the game contains now. Update it after each feature.

Steps
1. Give PLANNER.md and GAME_STATE.md to a model. Add your idea (or BRIEF_TEMPLATE.md).
2. Answer its questions.
3. Copy its SPEC.md, CONTRACT.md and tasks.json into spec/. Follow its RUN NOTES.
4. Run: python orchestrate.py --list, then python orchestrate.py --dry-run. The dry run checks the task order and output conflicts. A check for contract modules without an owning task (check_contract_modules) is planned but not yet in orchestrate.py.
5. Run the pipeline. Paste the model's GAME_STATE UPDATE into GAME_STATE.md.

Notes
- The pipeline does not plan. It only runs the files in spec/.
- Pool names in PLANNER.md (coder-light, coder-strong) must match pipeline.config.json.
- Task fields in PLANNER.md match orchestrate.py at commit ff45867. If orchestrate.py changes, update PLANNER.md section 7.
- Keep SPEC.md and CONTRACT.md short. Every task prompt includes both.
