# Brief: phases in the pipeline (overview, no code)

Goal: orchestrate.py runs a plan with several phases in one run, can be stopped and resumed, and gives one report. The game for the larger plan must be built cleanly in one command, even if it takes a long time.

## Requirements
1. Plan format. tasks.json may have a top-level "phases" list. Each phase has: id, name, result, contract (a file path), manual_checks (a list of strings). Each task may have "phase" (an integer). A plan without phases works as it does now (one implicit phase).
2. Command line.
   - Default: run all phases in order. Tasks that are already ok in the state file are skipped, unless --force.
   - --phase N runs only phase N. --through N runs phases 1 to N. --from-phase N starts at N.
   - --list shows the tasks grouped by phase. --dry-run checks all phases, and checks the module table of each contract slice.
3. Order and blocking.
   - Phases run in order. Inside a phase, tasks run in dependency order and in parallel, as now.
   - Phase N+1 starts when every task of phase N has finished (ok, failed, needs_review or skipped).
   - A task is skipped only when a task that it depends on did not finish ok (the current rule). A task of a later phase that does not depend on a failed task still runs.
   - At the end of each phase, print one line: phase N: x ok, y failed, z needs_review, w skipped.
4. Contract per phase. The prompt for a task has the base contract and the slices of the phases up to the task's own phase. If no slice files exist, behave as now.
5. Name checks. The Config name check and the foundation-gap check read names from the base contract and the slices up to the task's phase.
6. Between phases. Regenerate docs/MAP.md and docs/CHANGE_GUIDE.md. Optional flag --checkpoint: make a local git commit named "phase N" (never push).
7. Context for later phases. A task gets, from earlier phases, the digest of its dependency files (the generated header: PURPOSE, USES, and the exported names) and not the full file, unless the task lists the file in context_files. If no digest exists, behave as now. Report the context size per task.
8. Report. reports/<timestamp>/report.md has one section per phase (results, retry rounds, models used). At the end it lists "Manual checks" (for the phases that ran) and "Tasks without a test".
9. Limits and stops.
   - If a pool has no usable entry because all entries are cooling down: wait when the wait is shorter than a value in the config; otherwise stop cleanly, save the state, and print "resume with the same command".
   - If Studio is not reachable for a playtest, stop cleanly after the current task, with the same resume message. Do not mark a phase as done.
10. Pipeline tests: phase order, resume, the skip rule, contract slice assembly, report sections, and a stop with a saved state.

## Questions to answer before you write code (answer in your plan)
- Does Config/init.luau merge new Config files without an edit? If not, say what must change.
- How is the context for a task built today, and what is the size limit? Where does the digest fit?
- What does the router do now when every entry of a pool is cooling down?
- Which part of orchestrate.py must change for the phase loop? Name the functions. Is run_all the right place?
- Which existing checks read the contract, and how do they read it?
- Does WorldBuild (studio_exec) run in Edit mode with Rojo-synced modules available to require? Answer from the code or from a test, and say which.

## Acceptance
- --dry-run on the large plan lists all phases and passes.
- A mock run with one failing task in phase 1 shows: its dependents are skipped, tasks that do not depend on it still run, and the report names the failed task.
- A second run with the same command skips tasks that are ok.
- A stop for limits or for Studio saves the state, and the next run continues.
